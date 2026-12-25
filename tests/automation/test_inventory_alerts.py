import pytest

from src.automation.inventory_alerts import (
    classify_alert,
    build_alerts,
)


@pytest.mark.parametrize(
    "status,stock,expected",
    [
        ("Missing Snapshot", None, "Data Quality"),
        ("Stale Snapshot", 500, "Data Quality"),
        ("Reorder", 0, "Critical"),
        ("Reorder", 150, "High"),
        ("Sufficient", 0, "Warning"),
        ("Sufficient", 500, "Normal"),
    ],
)
def test_alert_classification(
    status,
    stock,
    expected,
):

    row = {
        "ReplenishmentStatus": status,
        "StockQuantity": stock,
    }

    priority, action = classify_alert(row)

    assert priority == expected
    assert action


def test_unknown_status():

    with pytest.raises(ValueError):

        classify_alert({
            "ReplenishmentStatus": "Invalid",
            "StockQuantity": 100,
        })


def test_empty_inventory():

    with pytest.raises(ValueError):
        build_alerts([])


def test_duplicate_policy():

    row = {
        "PolicyID": "POL001",
    }

    with pytest.raises(ValueError):
        build_alerts([row, row])


def test_alert_reconciliation():

    rows = [
        {
            "PolicyID": "POL001",
            "WarehouseID": "WH001",
            "MaterialID": "MAT001",
            "ReplenishmentStatus": "Reorder",
            "StockQuantity": 0,
        },
        {
            "PolicyID": "POL002",
            "WarehouseID": "WH001",
            "MaterialID": "MAT002",
            "ReplenishmentStatus": "Sufficient",
            "StockQuantity": 500,
        },
    ]

    alerts, counts = build_alerts(rows)

    assert len(alerts) == 1
    assert counts["Critical"] == 1
    assert counts["Normal"] == 1
    assert sum(counts.values()) == len(rows)