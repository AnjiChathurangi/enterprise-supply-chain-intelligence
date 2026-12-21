"""Validate the complete exported ERP source dataset."""

import numpy as np
import pandas as pd

from src.config.settings import (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    START_DATE,
    END_DATE,
)

from src.data_generation.transaction_simulator import (
    MASTER_TABLES,
)


PRIMARY_KEYS = {
    "factories": "factory_id",
    "warehouses": "warehouse_id",
    "production_lines": "line_id",
    "suppliers": "supplier_id",
    "customers": "customer_id",
    "products": "product_id",
    "materials": "material_id",
    "supplier_materials": "supplier_material_id",
    "bill_of_materials": "bom_id",
    "exchange_rates": "exchange_rate_id",
    "inventory_policies": "policy_id",
    "inventory_movements": "movement_id",
    "inventory_snapshots": "snapshot_id",
    "purchase_requisitions": "pr_id",
    "purchase_orders": "po_id",
    "purchase_order_items": "po_item_id",
    "inbound_deliveries": "ibd_id",
    "goods_receipts": "grn_id",
    "goods_receipt_items": "grn_item_id",
    "production_plans": "plan_id",
    "production_orders": "production_order_id",
    "material_consumption": "consumption_id",
    "production_operations": "operation_id",
    "quality_inspections": "inspection_id",
    "quality_defects": "defect_id",
    "sales_orders": "so_id",
    "sales_order_items": "sales_order_item_id",
    "outbound_deliveries": "obd_id",
    "outbound_delivery_items": "obd_item_id",
    "shipments": "shipment_id",
    "sales_invoices": "invoice_id",
    "department_budgets": "budget_id",
    "operating_expenses": "expense_id",
}


# Child table, foreign key, parent table.
FOREIGN_KEYS = (
    ("warehouses", "factory_id", "factories"),
    ("production_lines", "factory_id", "factories"),
    ("supplier_materials", "supplier_id", "suppliers"),
    ("supplier_materials", "material_id", "materials"),
    ("bill_of_materials", "product_id", "products"),
    ("bill_of_materials", "material_id", "materials"),
    ("inventory_policies", "warehouse_id", "warehouses"),
    ("inventory_policies", "material_id", "materials"),
    ("inventory_policies", "preferred_supplier_id", "suppliers"),
    ("inventory_movements", "warehouse_id", "warehouses"),
    ("inventory_snapshots", "warehouse_id", "warehouses"),
    ("purchase_requisitions", "material_id", "materials"),
    ("purchase_requisitions", "warehouse_id", "warehouses"),
    ("purchase_orders", "supplier_id", "suppliers"),
    ("purchase_order_items", "po_id", "purchase_orders"),
    ("purchase_order_items", "material_id", "materials"),
    ("inbound_deliveries", "po_id", "purchase_orders"),
    ("goods_receipts", "ibd_id", "inbound_deliveries"),
    ("goods_receipts", "warehouse_id", "warehouses"),
    ("goods_receipt_items", "grn_id", "goods_receipts"),
    ("goods_receipt_items", "po_item_id", "purchase_order_items"),
    ("goods_receipt_items", "material_id", "materials"),
    ("production_plans", "product_id", "products"),
    ("production_orders", "plan_id", "production_plans"),
    ("production_orders", "product_id", "products"),
    ("production_orders", "line_id", "production_lines"),
    ("material_consumption", "production_order_id", "production_orders"),
    ("material_consumption", "material_id", "materials"),
    ("production_operations", "production_order_id", "production_orders"),
    ("quality_inspections", "factory_id", "factories"),
    ("quality_defects", "inspection_id", "quality_inspections"),
    ("sales_orders", "customer_id", "customers"),
    ("sales_order_items", "so_id", "sales_orders"),
    ("sales_order_items", "product_id", "products"),
    ("outbound_deliveries", "so_id", "sales_orders"),
    ("outbound_deliveries", "customer_id", "customers"),
    ("outbound_deliveries", "warehouse_id", "warehouses"),
    ("outbound_delivery_items", "obd_id", "outbound_deliveries"),
    ("outbound_delivery_items", "sales_order_item_id", "sales_order_items"),
    ("outbound_delivery_items", "product_id", "products"),
    ("shipments", "obd_id", "outbound_deliveries"),
    ("sales_invoices", "obd_id", "outbound_deliveries"),
    ("sales_invoices", "so_id", "sales_orders"),
    ("sales_invoices", "customer_id", "customers"),
    ("department_budgets", "factory_id", "factories"),
    ("operating_expenses", "factory_id", "factories"),
    ("operating_expenses", "budget_id", "department_budgets"),
)


def load_erp_tables() -> dict[str, pd.DataFrame]:
    """Load all expected ERP CSV files."""

    tables = {}

    for name in PRIMARY_KEYS:

        folder = (
            "master"
            if name in MASTER_TABLES
            else "transactions"
        )

        path = RAW_DATA_DIR / folder / f"{name}.csv"

        if not path.exists():
            raise FileNotFoundError(path)

        tables[name] = pd.read_csv(
            path,
            low_memory=False,
        )

    return tables


class IntegrityValidator:
    """Execute and record ERP data integrity checks."""

    def __init__(self, tables):

        self.tables = tables
        self.results = []

    def record(
        self,
        category,
        check_name,
        failed_records,
        details="",
    ):

        failed_records = int(failed_records)

        self.results.append({
            "category": category,
            "check_name": check_name,
            "status": (
                "PASS"
                if failed_records == 0
                else "FAIL"
            ),
            "failed_records": failed_records,
            "details": details,
        })

    def compare(
        self,
        category,
        check_name,
        actual,
        expected,
        tolerance=0.000001,
    ):

        matches = np.isclose(
            actual,
            expected,
            rtol=0,
            atol=tolerance,
            equal_nan=False,
        )

        self.record(
            category,
            check_name,
            (~matches).sum(),
        )

    def validate_primary_keys(self):

        for name, key in PRIMARY_KEYS.items():

            table = self.tables[name]

            invalid = (
                table[key].isna()
                | table[key].duplicated(keep=False)
            )

            self.record(
                "Primary Key",
                f"{name}.{key}",
                invalid.sum(),
            )

    def validate_foreign_keys(self):

        for child, column, parent in FOREIGN_KEYS:

            child_table = self.tables[child]

            parent_key = PRIMARY_KEYS[parent]

            if column not in child_table.columns:

                self.record(
                    "Schema",
                    f"{child}.{column}",
                    1,
                    "Expected foreign key column missing",
                )

                continue

            invalid = (
                child_table[column].isna()
                | ~child_table[column].isin(
                    self.tables[parent][parent_key]
                )
            )

            self.record(
                "Foreign Key",
                f"{child}.{column} -> {parent}",
                invalid.sum(),
            )

    def validate_inventory(self):

        movements = self.tables["inventory_movements"]

        keys = [
            "warehouse_id",
            "item_type",
            "item_id",
        ]

        self.record(
            "Inventory",
            "Non-negative closing balances",
            (
                (movements["closing_quantity"] < 0)
                | (movements["closing_value_lkr"] < 0)
            ).sum(),
        )

        self.record(
            "Inventory",
            "Valid movement directions",
            (~movements["direction"].isin(["IN", "OUT"])).sum(),
        )

        self.record(
            "Inventory",
            "Positive movement quantities",
            (movements["quantity"] <= 0).sum(),
        )

        sign = np.where(
            movements["direction"] == "IN",
            1,
            -1,
        )

        self.compare(
            "Inventory",
            "Movement quantity reconciliation",
            movements["closing_quantity"],
            movements["opening_quantity"]
            + sign * movements["quantity"],
        )

        self.compare(
            "Inventory",
            "Movement value reconciliation",
            movements["closing_value_lkr"],
            movements["opening_value_lkr"]
            + sign * movements["movement_value_lkr"],
            tolerance=0.011,
        )

        ordered = movements.sort_values(
            ["movement_date", "movement_id"]
        )

        grouped = ordered.groupby(keys)

        previous_quantity = grouped[
            "closing_quantity"
        ].shift().fillna(0)

        previous_value = grouped[
            "closing_value_lkr"
        ].shift().fillna(0)

        self.compare(
            "Inventory",
            "Continuous quantity balances",
            ordered["opening_quantity"],
            previous_quantity,
        )

        self.compare(
            "Inventory",
            "Continuous value balances",
            ordered["opening_value_lkr"],
            previous_value,
            tolerance=0.011,
        )

        for item_type, parent in [
            ("MATERIAL", "materials"),
            ("PRODUCT", "products"),
        ]:

            subset = movements.loc[
                movements["item_type"] == item_type
            ]

            self.record(
                "Inventory",
                f"Valid {item_type} references",
                (~subset["item_id"].isin(
                    self.tables[parent][PRIMARY_KEYS[parent]]
                )).sum(),
            )

        snapshots = self.tables["inventory_snapshots"]

        final = snapshots.loc[
            snapshots["snapshot_date"] == END_DATE.isoformat()
        ]

        closing = ordered.drop_duplicates(
            subset=keys,
            keep="last",
        )

        merged = final.merge(
            closing,
            on=keys,
            how="outer",
            indicator=True,
        )

        self.record(
            "Inventory",
            "Final snapshot item coverage",
            merged["_merge"].ne("both").sum(),
        )

        self.compare(
            "Inventory",
            "Final snapshot quantities",
            merged["stock_quantity"],
            merged["closing_quantity"],
        )

        self.compare(
            "Inventory",
            "Final snapshot values",
            merged["inventory_value_lkr"],
            merged["closing_value_lkr"],
            tolerance=0.011,
        )

    def validate_procurement(self):

        receipts = self.tables["goods_receipt_items"]

        items = self.tables["purchase_order_items"]

        self.compare(
            "Procurement",
            "Received equals accepted plus rejected",
            receipts["received_quantity"],
            receipts["accepted_quantity"]
            + receipts["rejected_quantity"],
        )

        received = receipts.groupby(
            "po_item_id"
        )["received_quantity"].sum()

        total_received = items[
            "po_item_id"
        ].map(received).fillna(0)

        self.record(
            "Procurement",
            "Received quantity does not exceed ordered",
            (
                total_received
                > items["ordered_quantity"] + 0.000001
            ).sum(),
        )

        inspections = self.tables["quality_inspections"]

        incoming = inspections.loc[
            inspections["inspection_type"]
            == "Incoming Material"
        ]

        merged = receipts.merge(
            incoming,
            left_on="grn_item_id",
            right_on="reference_id",
            how="outer",
            suffixes=("_grn", "_quality"),
            indicator=True,
        )

        self.record(
            "Procurement",
            "Incoming inspection coverage",
            merged["_merge"].ne("both").sum(),
        )

        for column in [
            "accepted_quantity",
            "rejected_quantity",
        ]:

            self.compare(
                "Procurement",
                f"Incoming quality {column}",
                merged[f"{column}_grn"],
                merged[f"{column}_quality"],
            )

    def validate_production(self):

        orders = self.tables["production_orders"]

        movements = self.tables["inventory_movements"]

        receipts = movements.loc[
            movements["movement_type"]
            == "PRODUCTION_RECEIPT"
        ]

        received = receipts.groupby(
            "reference_id"
        )["quantity"].sum()

        self.compare(
            "Production",
            "Accepted production equals inventory receipts",
            orders["accepted_quantity"],
            orders["production_order_id"]
            .map(received).fillna(0),
        )

    def validate_sales(self):

        items = self.tables["sales_order_items"]

        self.record(
            "Sales",
            "Valid fulfillment quantities",
            (
                (items["delivered_quantity"]
                 > items["dispatched_quantity"])
                | (items["dispatched_quantity"]
                   > items["ordered_quantity"])
                | (items["outstanding_quantity"] < 0)
            ).sum(),
        )

        self.compare(
            "Sales",
            "Outstanding quantity reconciliation",
            items["ordered_quantity"],
            items["dispatched_quantity"]
            + items["outstanding_quantity"],
        )

        dispatches = self.tables[
            "outbound_delivery_items"
        ]

        dispatched = dispatches.groupby(
            "sales_order_item_id"
        )["dispatched_quantity"].sum()

        self.compare(
            "Sales",
            "Dispatch document reconciliation",
            items["dispatched_quantity"],
            items["sales_order_item_id"]
            .map(dispatched).fillna(0),
        )

    def validate_finance(self):

        invoices = self.tables["sales_invoices"]

        self.compare(
            "Finance",
            "Invoice currency conversion",
            invoices["revenue_lkr"],
            invoices["invoice_amount"]
            * invoices["exchange_rate"],
            tolerance=0.011,
        )

        self.compare(
            "Finance",
            "Gross profit reconciliation",
            invoices["gross_profit_lkr"],
            invoices["revenue_lkr"]
            - invoices["cogs_lkr"],
            tolerance=0.011,
        )

        movements = self.tables["inventory_movements"]

        sales_issues = movements.loc[
            movements["movement_type"] == "SALES_ISSUE"
        ]

        self.compare(
            "Finance",
            "Total COGS reconciliation",
            [invoices["cogs_lkr"].sum()],
            [sales_issues["movement_value_lkr"].sum()],
            tolerance=0.011,
        )

        rates = self.tables["exchange_rates"]

        self.record(
            "Finance",
            "Unique daily currency rates",
            rates.duplicated(
                ["rate_date", "currency_code"],
                keep=False,
            ).sum(),
        )

        self.record(
            "Finance",
            "Positive exchange rates",
            (rates["exchange_rate"] <= 0).sum(),
        )

    def validate_dates(self):

        date_columns = {
            "purchase_orders": "order_date",
            "goods_receipts": "receipt_date",
            "production_orders": "production_date",
            "sales_orders": "order_date",
            "shipments": "actual_arrival_date",
            "sales_invoices": "invoice_date",
            "inventory_movements": "movement_date",
            "inventory_snapshots": "snapshot_date",
            "quality_inspections": "inspection_date",
            "operating_expenses": "expense_date",
            "exchange_rates": "rate_date",
        }

        for name, column in date_columns.items():

            original = self.tables[name][column]

            dates = pd.to_datetime(
                original,
                errors="coerce",
            )

            invalid = (
                (original.notna() & dates.isna())
                | (dates < pd.Timestamp(START_DATE))
                | (dates > pd.Timestamp(END_DATE))
            )

            if name != "shipments":
                invalid = invalid | dates.isna()

            self.record(
                "Temporal Integrity",
                f"{name}.{column}",
                invalid.sum(),
            )

    def run(self) -> pd.DataFrame:

        self.results.clear()

        self.validate_primary_keys()
        self.validate_foreign_keys()
        self.validate_inventory()
        self.validate_procurement()
        self.validate_production()
        self.validate_sales()
        self.validate_finance()
        self.validate_dates()

        return pd.DataFrame(self.results)


def main():

    tables = load_erp_tables()

    validator = IntegrityValidator(tables)

    results = validator.run()

    output_dir = PROCESSED_DATA_DIR / "validation"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    results.to_csv(
        output_dir / "integrity_report.csv",
        index=False,
    )

    print("\nERP DATA INTEGRITY VALIDATION")
    print("-" * 60)

    print(f"Tables: {len(tables)}")
    print(f"Records: {sum(map(len, tables.values())):,}")
    print(f"Checks: {len(results)}")

    print(
        results.groupby(
            ["category", "status"]
        ).size().unstack(fill_value=0)
    )

    failures = results.loc[
        results["status"] == "FAIL"
    ]

    print(f"\nPassed: {len(results) - len(failures)}")
    print(f"Failed: {len(failures)}")

    if not failures.empty:

        print("\nFAILED CHECKS")

        print(failures.to_string(index=False))

        raise SystemExit(1)

    print("\nAll configured integrity checks passed.")

    print(
        f"Report: {output_dir / 'integrity_report.csv'}"
    )


if __name__ == "__main__":
    main()