"""Business integrity tests for outbound logistics."""

from datetime import timedelta

import pandas as pd
import pytest

from src.config.settings import RAW_DATA_DIR, START_DATE

from src.data_generation.exchange_rates import (
    generate_exchange_rates,
    build_exchange_rate_lookup,
)

from src.data_generation.inventory import InventoryLedger
from src.data_generation.sales import SalesEngine
from src.data_generation.logistics import LogisticsEngine


@pytest.fixture
def engine():

    master = RAW_DATA_DIR / "master"

    sales = SalesEngine(
        customers=pd.read_csv(master / "customers.csv"),
        products=pd.read_csv(master / "products.csv"),
        exchange_rate_lookup=build_exchange_rate_lookup(
            generate_exchange_rates()
        ),
    )

    return LogisticsEngine(
        sales=sales,
        inventory=InventoryLedger(),
        warehouses=pd.read_csv(master / "warehouses.csv"),
    )


def seed_stock(engine, quantity=500, warehouse="WH002"):

    engine.inventory.record_movement(
        movement_date=START_DATE,
        warehouse_id=warehouse,
        item_type="PRODUCT",
        item_id="PRD001",
        movement_type="OPENING_BALANCE",
        quantity=quantity,
        reference_type="OPENING_BALANCE",
        reference_id="OPEN001",
        unit_cost_lkr=1500,
    )


def create_order(engine, quantity=500):

    engine.sales.create_sales_order(
        START_DATE,
        "CUS001",
        "PRD001",
        quantity,
    )

    return engine.sales.order_items[0]


def test_dispatch_reduces_inventory(engine):

    seed_stock(engine)
    create_order(engine, 300)

    engine.fulfill_open_orders(START_DATE)

    assert engine.inventory.get_quantity(
        "WH002", "PRODUCT", "PRD001"
    ) == 200


def test_partial_fulfillment(engine):

    seed_stock(engine, 200)

    item = create_order(engine, 500)

    engine.fulfill_open_orders(START_DATE)

    assert item["dispatched_quantity"] == 200
    assert item["outstanding_quantity"] == 300


def test_no_stock_no_dispatch(engine):

    create_order(engine)

    assert engine.fulfill_open_orders(START_DATE) == 0

    assert not engine.shipments
    assert not engine.invoices


def test_multiwarehouse_fulfillment(engine):

    seed_stock(engine, 200, "WH002")
    seed_stock(engine, 300, "WH004")

    item = create_order(engine, 500)

    engine.fulfill_open_orders(START_DATE)

    assert item["outstanding_quantity"] == 0
    assert len(engine.outbound_deliveries) == 2


def test_cogs_reconciliation(engine):

    seed_stock(engine)

    create_order(engine, 300)

    engine.fulfill_open_orders(START_DATE)

    invoice = engine.invoices[0]

    assert invoice["cogs_lkr"] == 450000

    assert invoice["gross_profit_lkr"] == pytest.approx(
        invoice["revenue_lkr"] - invoice["cogs_lkr"]
    )


def test_shipment_remains_in_transit(engine):

    seed_stock(engine)
    create_order(engine)

    engine.fulfill_open_orders(START_DATE)

    shipment = engine.shipments[0]

    assert shipment["shipment_status"] == "In Transit"
    assert shipment["actual_arrival_date"] is None


def test_delivery_completion(engine):

    seed_stock(engine)

    item = create_order(engine)

    engine.fulfill_open_orders(START_DATE)

    for day in range(1, 50):

        engine.process_deliveries(
            START_DATE + timedelta(days=day)
        )

    assert item["delivered_quantity"] == 500

    assert item["item_status"] == "Delivered"

    assert engine.shipments[0][
        "shipment_status"
    ] == "Delivered"


def test_excess_stock_dispatch_rejected(engine):

    seed_stock(engine, 100)

    item = create_order(engine, 500)

    with pytest.raises(
        ValueError,
        match="Insufficient finished goods",
    ):

        engine.dispatch_order(
            START_DATE,
            item["sales_order_item_id"],
            "WH002",
            500,
        )


def test_invoice_quantity_and_currency(engine):

    seed_stock(engine)

    create_order(engine, 300)

    engine.fulfill_open_orders(START_DATE)

    invoice = engine.invoices[0]

    assert invoice["invoiced_quantity"] == 300

    assert invoice["revenue_lkr"] == pytest.approx(
        round(
            invoice["invoice_amount"]
            * invoice["exchange_rate"],
            2,
        )
    )


def test_logistics_document_relationships(engine):

    seed_stock(engine)

    create_order(engine)

    engine.fulfill_open_orders(START_DATE)

    obd_id = engine.outbound_deliveries[0]["obd_id"]

    assert engine.shipments[0]["obd_id"] == obd_id

    assert engine.invoices[0]["obd_id"] == obd_id

    assert engine.outbound_delivery_items[0][
        "obd_id"
    ] == obd_id
