"""Generate inventory exception alerts from the warehouse."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from src.reporting.excel_report import connect


QUERY = """
SELECT
    PolicyID,
    AsOfDateKey,
    LatestSnapshotDateKey,
    WarehouseID,
    WarehouseName,
    MaterialID,
    MaterialName,
    UnitOfMeasure,
    PreferredSupplierName,
    StockQuantity,
    OpenPurchaseQuantity,
    InventoryPositionQuantity,
    ReorderPoint,
    TargetStock,
    RecommendedOrderQuantity,
    ReplenishmentStatus
FROM reporting.vw_InventoryReplenishment
ORDER BY WarehouseID, MaterialID;
"""


def load_inventory():

    connection = connect(
        "localhost",
        "IM_DW",
        "ODBC Driver 17 for SQL Server",
    )

    try:

        connection.timeout = 600

        cursor = connection.cursor()

        try:

            cursor.execute(QUERY)

            columns = [
                column[0]
                for column in cursor.description
            ]

            return [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]

        finally:
            cursor.close()

    finally:
        connection.close()


def classify_alert(row):

    status = row["ReplenishmentStatus"]
    stock = row["StockQuantity"]

    if status in {
        "Missing Snapshot",
        "Stale Snapshot",
    }:

        return "Data Quality", "Investigate inventory snapshot"

    if status not in {"Reorder", "Sufficient"}:
        raise ValueError(
            f"Unexpected replenishment status: {status}"
        )

    if stock is None or stock < 0:
        raise ValueError("Invalid inventory stock quantity")

    if status == "Reorder" and stock == 0:

        return "Critical", "Urgent procurement review"

    if status == "Reorder":

        return "High", "Review recommended purchase quantity"

    if stock == 0:

        return "Warning", "Monitor inbound deliveries"

    return "Normal", "No action required"


def build_alerts(rows):

    if not rows:
        raise ValueError("No inventory policies found")

    policy_ids = [row["PolicyID"] for row in rows]

    if (
        None in policy_ids
        or len(policy_ids) != len(set(policy_ids))
    ):
        raise ValueError("Missing or duplicate inventory policy")

    alerts = []

    counts = Counter()

    for row in rows:

        priority, action = classify_alert(row)

        counts[priority] += 1

        if priority == "Normal":
            continue

        alerts.append({
            **row,
            "AlertPriority": priority,
            "RequiredAction": action,
        })

    priority_order = {
        "Data Quality": 0,
        "Critical": 1,
        "High": 2,
        "Warning": 3,
    }

    alerts.sort(
        key=lambda row: (
            priority_order[row["AlertPriority"]],
            row["WarehouseID"],
            row["MaterialID"],
        )
    )

    assert sum(counts.values()) == len(rows)

    assert len(alerts) + counts["Normal"] == len(rows)

    return alerts, counts


def export_alerts(rows, alerts, output):

    output = Path(output)

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fields = list(rows[0].keys()) + [
        "AlertPriority",
        "RequiredAction",
    ]

    with output.open(
        "x",
        newline="",
        encoding="utf-8-sig",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields,
        )

        writer.writeheader()
        writer.writerows(alerts)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--output",
        default=(
            "reports/automation/"
            "IM_Inventory_Alerts.csv"
        ),
    )

    args = parser.parse_args()

    rows = load_inventory()

    alerts, counts = build_alerts(rows)

    export_alerts(rows, alerts, args.output)

    print("\nIM APPAREL MANUFACTURING")
    print("INVENTORY EXCEPTION ALERTS")
    print("-" * 50)

    print(f"Policies evaluated: {len(rows):,}")
    print(f"Exceptions:         {len(alerts):,}")

    print("\nPriority distribution")

    for priority in [
        "Data Quality",
        "Critical",
        "High",
        "Warning",
        "Normal",
    ]:

        print(f"{priority:<15}: {counts[priority]:,}")

    print("\nINVENTORY ALERT VALIDATION: PASS")
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()