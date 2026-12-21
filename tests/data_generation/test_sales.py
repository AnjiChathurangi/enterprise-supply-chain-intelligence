"""Business rule tests for sales order management."""

from datetime import timedelta

import pandas as pd
import pytest

from src.config.settings import RAW_DATA_DIR, START_DATE

from src.data_generation.exchange_rates import (
    generate_exchange_rates,
    build_exchange_rate_lookup,
)

from src.data_generation.sales import SalesEngine


@pytest.fixture
def engine():

    master = RAW_DATA_DIR / "master"

    return SalesEngine(
        customers=pd.read_csv(master / "customers.csv"),
        products=pd.read_csv(master / "products.csv"),
        exchange_rate_lookup=build_exchange_rate_lookup(
            generate_exchange_rates()
        ),
    )


def create_order(engine, quantity=500):

    engine.create_sales_order(
        START_DATE,
        "CUS001",
        "PRD001",
        quantity,
    )

    return engine.order_items[0]


def test_sales_order_creation(engine):

    item = create_order(engine)

    assert item["ordered_quantity"] == 500
    assert item["outstanding_quantity"] == 500
    assert item["dispatched_quantity"] == 0
    assert item["item_status"] == "Open"


def test_sales_currency_conversion(engine):

    create_order(engine)

    order = engine.orders[0]

    assert order["order_amount_lkr"] == pytest.approx(
        round(
            order["order_amount"]
            * order["exchange_rate"],
            2,
        )
    )


def test_partial_and_complete_dispatch(engine):

    item = create_order(engine)

    item_id = item["sales_order_item_id"]

    engine.record_dispatch(item_id, 200)

    assert item["outstanding_quantity"] == 300
    assert item["item_status"] == "Partially Dispatched"

    engine.record_dispatch(item_id, 300)

    assert item["outstanding_quantity"] == 0
    assert item["item_status"] == "Dispatched"
    assert not engine.open_items


def test_delivery_status(engine):

    item = create_order(engine)

    item_id = item["sales_order_item_id"]

    engine.record_dispatch(item_id, 500)
    engine.record_delivery(item_id, 500)

    assert item["item_status"] == "Delivered"
    assert engine.orders[0]["sales_status"] == "Delivered"


def test_excess_dispatch_rejected(engine):

    item = create_order(engine)

    with pytest.raises(ValueError):

        engine.record_dispatch(
            item["sales_order_item_id"],
            600,
        )


def test_delivery_without_dispatch_rejected(engine):

    item = create_order(engine)

    with pytest.raises(ValueError):

        engine.record_delivery(
            item["sales_order_item_id"],
            100,
        )


def test_open_demand_aggregation(engine):

    create_order(engine, 500)
    create_order(engine, 300)

    assert engine.get_open_demand()["PRD001"] == 800


def test_daily_demand_generation(engine):

    working_day = START_DATE + timedelta(days=1)

    count = engine.generate_daily_demand(
        working_day,
        base_daily_orders=100,
    )

    assert count > 0
    assert len(engine.orders) == count
    assert len(engine.order_items) == count

    assert all(
        item["ordered_quantity"] > 0
        for item in engine.order_items
    )


def test_weekend_demand(engine):

    assert engine.generate_daily_demand(START_DATE) == 0
    assert not engine.orders


@pytest.mark.parametrize("quantity", [0, -100, 2.5])
def test_invalid_sales_quantity(engine, quantity):

    with pytest.raises(ValueError):
        create_order(engine, quantity)
