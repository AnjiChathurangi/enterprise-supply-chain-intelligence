"""Business rule tests for the inventory ledger."""

from datetime import date

import pytest

from src.data_generation.inventory import InventoryLedger


def receive(ledger, quantity, cost):

    return ledger.record_movement(
        movement_date=date(2023, 1, 1),
        warehouse_id="WH001",
        item_type="MATERIAL",
        item_id="MAT001",
        movement_type="PURCHASE_RECEIPT",
        quantity=quantity,
        reference_type="GRN",
        reference_id="GRN001",
        unit_cost_lkr=cost,
    )


def issue(ledger, quantity):

    return ledger.record_movement(
        movement_date=date(2023, 1, 2),
        warehouse_id="WH001",
        item_type="MATERIAL",
        item_id="MAT001",
        movement_type="PRODUCTION_ISSUE",
        quantity=quantity,
        reference_type="PRODUCTION_ORDER",
        reference_id="PRO001",
    )


def test_weighted_average_cost():

    ledger = InventoryLedger()

    receive(ledger, 1000, 500)
    receive(ledger, 500, 650)

    assert ledger.get_quantity(
        "WH001", "MATERIAL", "MAT001"
    ) == 1500

    assert ledger.get_average_cost(
        "WH001", "MATERIAL", "MAT001"
    ) == pytest.approx(550)


def test_stock_issue_and_valuation():

    ledger = InventoryLedger()

    receive(ledger, 1000, 500)

    movement = issue(ledger, 200)

    assert movement["movement_value_lkr"] == 100000

    assert movement["closing_quantity"] == 800

    assert movement["closing_value_lkr"] == 400000


def test_insufficient_stock_rejected():

    ledger = InventoryLedger()

    receive(ledger, 100, 500)

    with pytest.raises(
        ValueError,
        match="Insufficient stock",
    ):
        issue(ledger, 150)

    assert ledger.get_quantity(
        "WH001", "MATERIAL", "MAT001"
    ) == 100


def test_complete_stock_depletion():

    ledger = InventoryLedger()

    receive(ledger, 3, 100.333333)

    movement = issue(ledger, 3)

    assert movement["closing_quantity"] == 0
    assert movement["closing_value_lkr"] == 0


def test_invalid_quantity_rejected():

    ledger = InventoryLedger()

    with pytest.raises(ValueError):
        receive(ledger, -100, 500)


def test_warehouse_balances_are_independent():

    ledger = InventoryLedger()

    receive(ledger, 100, 500)

    assert ledger.get_quantity(
        "WH003", "MATERIAL", "MAT001"
    ) == 0


def test_inventory_snapshot():

    ledger = InventoryLedger()

    receive(ledger, 1000, 500)
    issue(ledger, 200)

    ledger.capture_snapshot(date(2023, 1, 31))

    snapshot = ledger.snapshots_dataframe().iloc[0]

    assert snapshot["stock_quantity"] == 800

    assert snapshot["inventory_value_lkr"] == 400000

    assert snapshot["average_unit_cost_lkr"] == 500


def test_backdated_movement_rejected():

    ledger = InventoryLedger()

    receive(ledger, 1000, 500)
    issue(ledger, 200)

    with pytest.raises(
        ValueError,
        match="chronological",
    ):
        receive(ledger, 100, 600)


def test_closed_snapshot_period_rejected():

    ledger = InventoryLedger()

    receive(ledger, 1000, 500)

    ledger.capture_snapshot(date(2023, 1, 31))

    with pytest.raises(
        ValueError,
        match="closed snapshot period",
    ):
        issue(ledger, 100)
