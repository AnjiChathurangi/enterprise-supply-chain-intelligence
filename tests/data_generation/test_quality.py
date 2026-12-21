"""Business rule tests for quality management."""

import pytest

from src.config.settings import START_DATE
from src.data_generation.quality import QualityEngine


def inspect(engine, inspected=1000, rejected=50):

    return engine.record_inspection(
        inspection_date=START_DATE,
        inspection_type="Finished Product",
        reference_id="PRO001",
        factory_id="FAC001",
        item_id="PRD001",
        inspected_quantity=inspected,
        rejected_quantity=rejected,
        unit_of_measure="PCS",
    )


def test_inspection_quantities_reconcile():

    engine = QualityEngine()

    result = inspect(engine)

    assert result["accepted_quantity"] == 950

    assert (
        result["accepted_quantity"]
        + result["rejected_quantity"]
    ) == result["inspected_quantity"]


def test_defect_quantities_reconcile():

    engine = QualityEngine()

    inspect(engine)

    assert sum(
        row["defect_quantity"]
        for row in engine.defects
    ) == 50


def test_zero_rejections():

    engine = QualityEngine()

    result = inspect(engine, rejected=0)

    assert result["inspection_status"] == "Passed"
    assert not engine.defects


def test_complete_rejection():

    engine = QualityEngine()

    result = inspect(engine, rejected=1000)

    assert result["accepted_quantity"] == 0
    assert result["inspection_status"] == "Failed"


@pytest.mark.parametrize(
    "inspected,rejected",
    [
        (100, 150),
        (100, -1),
        (0, 0),
        (100, 2.5),
    ],
)
def test_invalid_inspection_quantities(inspected, rejected):

    engine = QualityEngine()

    with pytest.raises(ValueError):

        inspect(engine, inspected, rejected)


def test_incoming_material_defects_reconcile():

    engine = QualityEngine()

    engine.record_inspection(
        inspection_date=START_DATE,
        inspection_type="Incoming Material",
        reference_id="GRI001",
        factory_id="FAC001",
        item_id="MAT001",
        inspected_quantity=500.125,
        rejected_quantity=12.345,
        unit_of_measure="M",
    )

    assert sum(
        row["defect_quantity"]
        for row in engine.defects
    ) == pytest.approx(12.345)
