"""End-to-end integration tests for the ERP simulation."""

from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from src.config.settings import START_DATE

from src.data_generation.transaction_simulator import (
    TransactionSimulator,
)


@pytest.fixture(scope="module")
def simulation():

    simulator = TransactionSimulator()

    tables = simulator.run(
        end_date=START_DATE + timedelta(days=59),
        verbose=False,
    )

    return simulator, tables


def test_simulation_table_coverage(simulation):

    simulator, tables = simulation

    assert simulator.processed_days == 60

    assert len(tables) == 33

    assert all(
        isinstance(table, pd.DataFrame)
        for table in tables.values()
    )

    for name in [
        "purchase_orders",
        "goods_receipt_items",
        "production_orders",
        "quality_inspections",
        "sales_orders",
        "sales_invoices",
        "inventory_movements",
        "inventory_snapshots",
    ]:

        assert not tables[name].empty


def test_inventory_never_negative(simulation):

    _, tables = simulation

    movements = tables["inventory_movements"]

    assert (movements["closing_quantity"] >= 0).all()

    assert (movements["closing_value_lkr"] >= 0).all()


def test_inventory_movement_reconciliation(simulation):

    _, tables = simulation

    movements = tables["inventory_movements"]

    signed_quantity = np.where(
        movements["direction"] == "IN",
        movements["quantity"],
        -movements["quantity"],
    )

    expected_quantity = (
        movements["opening_quantity"]
        + signed_quantity
    )

    np.testing.assert_allclose(
        movements["closing_quantity"],
        expected_quantity,
        rtol=0,
        atol=0.000001,
    )

    signed_value = np.where(
        movements["direction"] == "IN",
        movements["movement_value_lkr"],
        -movements["movement_value_lkr"],
    )

    np.testing.assert_allclose(
        movements["closing_value_lkr"],
        movements["opening_value_lkr"] + signed_value,
        rtol=0,
        atol=0.011,
    )


def test_incoming_quality_reconciliation(simulation):

    _, tables = simulation

    receipts = tables["goods_receipt_items"]

    inspections = tables["quality_inspections"]

    incoming = inspections.loc[
        inspections["inspection_type"]
        == "Incoming Material"
    ]

    merged = receipts.merge(
        incoming,
        left_on="grn_item_id",
        right_on="reference_id",
        how="left",
        validate="one_to_one",
        suffixes=("_grn", "_quality"),
        indicator=True,
    )

    assert merged["_merge"].eq("both").all()

    for column in [
        "accepted_quantity",
        "rejected_quantity",
    ]:

        np.testing.assert_allclose(
            merged[f"{column}_grn"],
            merged[f"{column}_quality"],
        )


def test_production_inventory_reconciliation(simulation):

    _, tables = simulation

    orders = tables["production_orders"]

    movements = tables["inventory_movements"]

    receipts = movements.loc[
        movements["movement_type"]
        == "PRODUCTION_RECEIPT"
    ]

    actual = receipts.groupby(
        "reference_id"
    )["quantity"].sum()

    expected = orders[
        "production_order_id"
    ].map(actual).fillna(0)

    np.testing.assert_allclose(
        orders["accepted_quantity"],
        expected,
    )


def test_sales_fulfillment_reconciliation(simulation):

    _, tables = simulation

    items = tables["sales_order_items"]

    assert (
        items["delivered_quantity"]
        <= items["dispatched_quantity"]
    ).all()

    assert (
        items["dispatched_quantity"]
        <= items["ordered_quantity"]
    ).all()

    assert (
        items["dispatched_quantity"]
        + items["outstanding_quantity"]
    ).eq(
        items["ordered_quantity"]
    ).all()

    dispatches = tables["outbound_delivery_items"]

    dispatched = dispatches.groupby(
        "sales_order_item_id"
    )["dispatched_quantity"].sum()

    expected = items[
        "sales_order_item_id"
    ].map(dispatched).fillna(0)

    np.testing.assert_allclose(
        items["dispatched_quantity"],
        expected,
    )


def test_invoice_and_inventory_cogs_reconcile(simulation):

    _, tables = simulation

    invoices = tables["sales_invoices"]

    outbound = tables["outbound_delivery_items"]

    movements = tables["inventory_movements"]

    sales_issues = movements.loc[
        movements["movement_type"] == "SALES_ISSUE"
    ]

    assert invoices["invoiced_quantity"].sum() == (
        outbound["dispatched_quantity"].sum()
    )

    assert invoices["cogs_lkr"].sum() == pytest.approx(
        sales_issues["movement_value_lkr"].sum()
    )

    np.testing.assert_allclose(
        invoices["gross_profit_lkr"],
        invoices["revenue_lkr"] - invoices["cogs_lkr"],
        rtol=0,
        atol=0.011,
    )


def test_final_snapshot_reconciles(simulation):

    simulator, tables = simulation

    snapshots = tables["inventory_snapshots"]

    final = snapshots.loc[
        snapshots["snapshot_date"]
        == simulator.simulation_end_date
    ]

    movements = tables["inventory_movements"]

    keys = [
        "warehouse_id",
        "item_type",
        "item_id",
    ]

    closing = movements.drop_duplicates(
        subset=keys,
        keep="last",
    )

    merged = final.merge(
        closing,
        on=keys,
        how="outer",
        validate="one_to_one",
        indicator=True,
    )

    assert merged["_merge"].eq("both").all()

    np.testing.assert_allclose(
        merged["stock_quantity"],
        merged["closing_quantity"],
    )

    np.testing.assert_allclose(
        merged["inventory_value_lkr"],
        merged["closing_value_lkr"],
    )


def test_no_future_actual_transactions(simulation):

    simulator, tables = simulation

    cutoff = simulator.simulation_end_date

    actual_date_columns = {
        "purchase_orders": "order_date",
        "goods_receipts": "receipt_date",
        "production_orders": "production_date",
        "sales_orders": "order_date",
        "shipments": "actual_arrival_date",
        "sales_invoices": "invoice_date",
        "inventory_movements": "movement_date",
        "quality_inspections": "inspection_date",
        "operating_expenses": "expense_date",
    }

    for table_name, column in actual_date_columns.items():

        dates = tables[table_name][column].dropna()

        assert (dates <= cutoff).all()
