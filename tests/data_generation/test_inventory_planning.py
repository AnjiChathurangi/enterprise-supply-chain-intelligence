"""Business rule tests for inventory planning."""

import pandas as pd
import pytest

from src.config.settings import RAW_DATA_DIR

from src.data_generation.inventory_planning import (
    generate_inventory_policies,
    calculate_replenishment_quantity,
)


@pytest.fixture(scope="module")
def policies():

    master = RAW_DATA_DIR / "master"

    tables = {
        name: pd.read_csv(master / f"{name}.csv")
        for name in [
            "factories",
            "warehouses",
            "products",
            "materials",
            "bill_of_materials",
            "supplier_materials",
        ]
    }

    return generate_inventory_policies(**tables)


@pytest.fixture
def sample_policy():

    return {
        "policy_status": "Active",
        "reorder_point": 1000,
        "target_stock": 2500,
        "minimum_order_quantity": 500,
        "unit_of_measure": "PCS",
    }


def test_inventory_policy_coverage(policies):

    assert len(policies) == 240

    assert policies["policy_id"].is_unique

    assert not policies.duplicated(
        ["warehouse_id", "material_id"]
    ).any()


def test_inventory_policy_thresholds(policies):

    active = policies.loc[
        policies["policy_status"] == "Active"
    ]

    assert (active["safety_stock"] >= 0).all()

    assert (
        active["reorder_point"]
        >= active["safety_stock"]
    ).all()

    assert (
        active["target_stock"]
        >= active["reorder_point"]
        + active["minimum_order_quantity"]
    ).all()


def test_unused_materials_have_inactive_policies(policies):

    inactive = policies.loc[
        policies["policy_status"] == "Inactive"
    ]

    assert len(inactive) == 15

    assert inactive[
        "average_daily_demand"
    ].eq(0).all()

    assert inactive["target_stock"].eq(0).all()


def test_replenishment_below_reorder_point(sample_policy):

    quantity = calculate_replenishment_quantity(
        sample_policy,
        on_hand_quantity=700,
        open_purchase_quantity=100,
    )

    assert quantity == 1700


def test_open_purchase_orders_prevent_duplicate_orders(
    sample_policy,
):

    quantity = calculate_replenishment_quantity(
        sample_policy,
        on_hand_quantity=500,
        open_purchase_quantity=1000,
    )

    assert quantity == 0


def test_minimum_order_quantity_enforced(sample_policy):

    sample_policy["target_stock"] = 1100

    quantity = calculate_replenishment_quantity(
        sample_policy,
        on_hand_quantity=950,
        open_purchase_quantity=0,
    )

    assert quantity == 500


def test_inactive_policy_prevents_purchasing(sample_policy):

    sample_policy["policy_status"] = "Inactive"

    assert calculate_replenishment_quantity(
        sample_policy,
        on_hand_quantity=0,
        open_purchase_quantity=0,
    ) == 0


def test_piece_quantities_are_rounded_up(sample_policy):

    quantity = calculate_replenishment_quantity(
        sample_policy,
        on_hand_quantity=700.5,
        open_purchase_quantity=0,
    )

    assert quantity == 1800


def test_negative_inventory_position_rejected(sample_policy):

    with pytest.raises(ValueError):

        calculate_replenishment_quantity(
            sample_policy,
            on_hand_quantity=-100,
            open_purchase_quantity=0,
        )
