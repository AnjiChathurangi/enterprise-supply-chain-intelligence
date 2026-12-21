"""Business integrity tests for procurement simulation."""

from datetime import timedelta

import pandas as pd
import pytest

from src.config.settings import RAW_DATA_DIR, START_DATE

from src.data_generation.exchange_rates import (
    generate_exchange_rates,
    build_exchange_rate_lookup,
)

from src.data_generation.inventory import InventoryLedger

from src.data_generation.procurement import ProcurementEngine


@pytest.fixture
def engine():

    master_dir = RAW_DATA_DIR / "master"

    suppliers = pd.read_csv(
        master_dir / "suppliers.csv"
    )

    materials = pd.read_csv(
        master_dir / "materials.csv"
    )

    supplier_materials = pd.read_csv(
        master_dir / "supplier_materials.csv"
    )

    rates = build_exchange_rate_lookup(
        generate_exchange_rates()
    )

    return ProcurementEngine(
        suppliers=suppliers,
        materials=materials,
        supplier_materials=supplier_materials,
        exchange_rate_lookup=rates,
        inventory=InventoryLedger(),
    )


def complete_deliveries(engine):

    for day in range(1, 100):

        engine.process_receipts(
            START_DATE + timedelta(days=day)
        )


def test_purchase_order_respects_moq(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        1,
    )

    item = engine.purchase_order_items[0]
    order = engine.purchase_orders[0]

    sourcing = next(
        row for row in engine.sourcing["MAT001"]
        if row["supplier_id"] == order["supplier_id"]
    )

    assert item["ordered_quantity"] >= (
        sourcing["minimum_order_quantity"]
    )


def test_valid_supplier_material_relationship(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    order = engine.purchase_orders[0]

    valid_suppliers = {
        row["supplier_id"]
        for row in engine.sourcing["MAT001"]
    }

    assert order["supplier_id"] in valid_suppliers


def test_purchase_order_does_not_increase_stock(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    assert engine.inventory.get_quantity(
        "WH001", "MATERIAL", "MAT001"
    ) == 0

    assert engine.get_open_quantity(
        "WH001", "MAT001"
    ) == 5000


def test_receipt_quantities_reconcile(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    complete_deliveries(engine)

    item = engine.purchase_order_items[0]

    assert item["received_quantity"] == pytest.approx(
        item["ordered_quantity"]
    )

    assert item["accepted_quantity"] + (
        item["rejected_quantity"]
    ) == pytest.approx(
        item["received_quantity"]
    )

    assert item["outstanding_quantity"] == 0

    assert item["item_status"] == "Completed"


def test_only_accepted_material_enters_inventory(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    complete_deliveries(engine)

    item = engine.purchase_order_items[0]

    assert engine.inventory.get_quantity(
        "WH001", "MATERIAL", "MAT001"
    ) == pytest.approx(
        item["accepted_quantity"]
    )

    assert engine.get_open_quantity(
        "WH001", "MAT001"
    ) == 0


def test_procurement_date_consistency(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    complete_deliveries(engine)

    order = engine.purchase_orders[0]

    for delivery in engine.inbound_deliveries:

        assert (
            order["order_date"]
            <= delivery["dispatch_date"]
            <= delivery["actual_delivery_date"]
        )


def test_piece_based_quantities_are_whole_numbers(engine):

    material_id = next(
        key for key, value in engine.materials.items()
        if value["unit_of_measure"] == "PCS"
    )

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        material_id,
        5000,
    )

    complete_deliveries(engine)

    for receipt in engine.goods_receipt_items:

        for column in [
            "received_quantity",
            "accepted_quantity",
            "rejected_quantity",
        ]:

            assert float(receipt[column]).is_integer()


def test_invalid_purchase_quantity_rejected(engine):

    with pytest.raises(ValueError):

        engine.create_purchase_order(
            START_DATE,
            "WH001",
            "MAT001",
            -100,
        )


def test_procurement_currency_conversion(engine):

    engine.create_purchase_order(
        START_DATE,
        "WH001",
        "MAT001",
        5000,
    )

    order = engine.purchase_orders[0]

    expected = round(
        order["order_amount"]
        * order["exchange_rate"],
        2,
    )

    assert order["order_amount_lkr"] == pytest.approx(
        expected
    )


def test_multiple_orders_reconcile_open_quantities(engine):

    for _ in range(3):

        engine.create_purchase_order(
            START_DATE,
            "WH001",
            "MAT001",
            5000,
        )

    assert engine.get_open_quantity(
        "WH001", "MAT001"
    ) == 15000

    complete_deliveries(engine)

    assert engine.get_open_quantity(
        "WH001", "MAT001"
    ) == 0

    accepted_quantity = sum(
        item["accepted_quantity"]
        for item in engine.purchase_order_items
    )

    assert engine.inventory.get_quantity(
        "WH001", "MATERIAL", "MAT001"
    ) == pytest.approx(accepted_quantity)
