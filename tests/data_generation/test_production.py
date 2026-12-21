"""Business integrity tests for production simulation."""

import pandas as pd
import pytest

from src.config.settings import RAW_DATA_DIR, START_DATE

from src.data_generation.inventory import InventoryLedger
from src.data_generation.quality import QualityEngine
from src.data_generation.production import ProductionEngine


@pytest.fixture
def engine():

    master_dir = RAW_DATA_DIR / "master"

    tables = {
        name: pd.read_csv(master_dir / f"{name}.csv")
        for name in [
            "products",
            "materials",
            "bill_of_materials",
            "production_lines",
            "warehouses",
        ]
    }

    return ProductionEngine(
        **tables,
        inventory=InventoryLedger(),
        quality=QualityEngine(),
    )


def seed_inventory(engine):

    for material_id, material in engine.materials.items():

        engine.inventory.record_movement(
            movement_date=START_DATE,
            warehouse_id="WH001",
            item_type="MATERIAL",
            item_id=material_id,
            movement_type="OPENING_BALANCE",
            quantity=100000,
            reference_type="OPENING_BALANCE",
            reference_id="OPEN001",
            unit_cost_lkr=material[
                "standard_unit_cost_lkr"
            ],
        )


def produce(engine, quantity=500):

    return engine.execute_production(
        production_date=START_DATE,
        line_id="LINE001",
        product_id="PRD001",
        planned_quantity=quantity,
    )


def test_bom_requirements(engine):

    requirements = (
        engine.calculate_material_requirements(
            "PRD001", 100
        )
    )

    assert requirements

    for material_id, quantity in requirements.items():

        assert quantity > 0

        if (
            engine.materials[material_id]["unit_of_measure"]
            == "PCS"
        ):
            assert float(quantity).is_integer()


def test_production_without_materials(engine):

    result = produce(engine)

    assert result["produced_quantity"] == 0

    assert result["production_status"] == "Not Started"

    assert not engine.consumption


def test_production_quantity_reconciliation(engine):

    seed_inventory(engine)

    result = produce(engine)

    assert 0 < result["produced_quantity"] <= 500

    assert (
        result["accepted_quantity"]
        + result["rejected_quantity"]
    ) == result["produced_quantity"]


def test_finished_goods_inventory_receipt(engine):

    seed_inventory(engine)

    result = produce(engine)

    assert engine.inventory.get_quantity(
        "WH002", "PRODUCT", "PRD001"
    ) == result["accepted_quantity"]


def test_material_consumption_reconciliation(engine):

    seed_inventory(engine)

    result = produce(engine)

    requirements = (
        engine.calculate_material_requirements(
            "PRD001",
            result["produced_quantity"],
        )
    )

    for material_id, quantity in requirements.items():

        assert engine.inventory.get_quantity(
            "WH001", "MATERIAL", material_id
        ) == pytest.approx(
            100000 - quantity
        )


def test_production_cost_reconciliation(engine):

    seed_inventory(engine)

    result = produce(engine)

    expected_material_cost = sum(
        row["consumption_cost_lkr"]
        for row in engine.consumption
    )

    assert result["material_cost_lkr"] == pytest.approx(
        expected_material_cost
    )

    assert result[
        "total_production_cost_lkr"
    ] == pytest.approx(
        result["material_cost_lkr"]
        + result["labour_cost_lkr"]
        + result["overhead_cost_lkr"]
    )

    if result["accepted_quantity"] > 0:

        assert engine.inventory.get_average_cost(
            "WH002", "PRODUCT", "PRD001"
        ) == pytest.approx(
            result["actual_unit_cost_lkr"]
        )


def test_oee_and_time_reconciliation(engine):

    seed_inventory(engine)

    produce(engine)

    operation = engine.operations[0]

    for column in [
        "availability",
        "performance",
        "quality_rate",
        "oee",
    ]:

        assert 0 <= operation[column] <= 1

    assert operation["planned_minutes"] == pytest.approx(
        operation["operating_minutes"]
        + operation["downtime_minutes"]
        + operation["idle_minutes"]
    )

    assert operation["oee"] == pytest.approx(
        operation["availability"]
        * operation["performance"]
        * operation["quality_rate"],
        abs=0.000002,
    )


def test_duplicate_line_allocation_rejected(engine):

    seed_inventory(engine)

    produce(engine)

    with pytest.raises(
        ValueError,
        match="already allocated",
    ):

        produce(engine)


def test_production_respects_line_capacity(engine):

    seed_inventory(engine)

    result = produce(engine, quantity=100000)

    operation = engine.operations[0]

    theoretical_capacity = (
        operation["planned_minutes"]
        / operation["ideal_cycle_time_minutes"]
    )

    assert result["produced_quantity"] <= (
        theoretical_capacity
    )


def test_production_quality_integration(engine):

    seed_inventory(engine)

    result = produce(engine)

    inspection = engine.quality.inspections[0]

    assert inspection["reference_id"] == (
        result["production_order_id"]
    )

    assert inspection["rejected_quantity"] == (
        result["rejected_quantity"]
    )
