"""Generate ERP table and column metadata."""

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    FOREIGN_KEYS,
    load_erp_tables,
)


TABLE_METADATA = {
    "factories": (
        "Master Data",
        "One manufacturing factory",
    ),
    "warehouses": (
        "Master Data",
        "One warehouse",
    ),
    "production_lines": (
        "Master Data",
        "One manufacturing production line",
    ),
    "suppliers": (
        "Master Data",
        "One material supplier",
    ),
    "customers": (
        "Master Data",
        "One customer",
    ),
    "products": (
        "Master Data",
        "One finished product SKU",
    ),
    "materials": (
        "Master Data",
        "One raw material SKU",
    ),
    "supplier_materials": (
        "Master Data",
        "One supplier-material sourcing relationship",
    ),
    "bill_of_materials": (
        "Master Data",
        "One material component of a finished product BOM",
    ),
    "exchange_rates": (
        "Finance",
        "One currency exchange rate per calendar day",
    ),
    "inventory_policies": (
        "Inventory",
        "One material replenishment policy per warehouse",
    ),
    "inventory_movements": (
        "Inventory",
        "One inventory movement",
    ),
    "inventory_snapshots": (
        "Inventory",
        "One warehouse-item balance per snapshot date",
    ),
    "purchase_requisitions": (
        "Procurement",
        "One material purchase requisition",
    ),
    "purchase_orders": (
        "Procurement",
        "One purchase order header",
    ),
    "purchase_order_items": (
        "Procurement",
        "One purchase order line item",
    ),
    "inbound_deliveries": (
        "Procurement",
        "One inbound material delivery",
    ),
    "goods_receipts": (
        "Procurement",
        "One goods receipt header",
    ),
    "goods_receipt_items": (
        "Procurement",
        "One received material line item",
    ),
    "quality_inspections": (
        "Quality",
        "One material or production quality inspection",
    ),
    "quality_defects": (
        "Quality",
        "One defect classification record",
    ),
    "production_plans": (
        "Production",
        "One planned production assignment",
    ),
    "production_orders": (
        "Production",
        "One manufacturing production order",
    ),
    "material_consumption": (
        "Production",
        "One material consumption record per production order",
    ),
    "production_operations": (
        "Production",
        "One production operation record",
    ),
    "sales_orders": (
        "Sales",
        "One customer sales order",
    ),
    "sales_order_items": (
        "Sales",
        "One sales order line item",
    ),
    "outbound_deliveries": (
        "Logistics",
        "One outbound delivery",
    ),
    "outbound_delivery_items": (
        "Logistics",
        "One dispatched sales order line item",
    ),
    "shipments": (
        "Logistics",
        "One customer shipment",
    ),
    "sales_invoices": (
        "Sales",
        "One sales invoice",
    ),
    "department_budgets": (
        "Finance",
        "One factory-department-category monthly budget",
    ),
    "operating_expenses": (
        "Finance",
        "One factory-department-category monthly expense",
    ),
}


COLUMN_DEFINITIONS = {
    "factory_id": "Unique factory identifier or factory reference.",
    "warehouse_id": "Unique warehouse identifier or warehouse reference.",
    "material_id": "Raw material identifier.",
    "product_id": "Finished product identifier.",
    "supplier_id": "Supplier identifier.",
    "customer_id": "Customer identifier.",
    "ordered_quantity": "Quantity requested in an order line.",
    "received_quantity": "Physical quantity received.",
    "accepted_quantity": "Quantity accepted after quality inspection.",
    "rejected_quantity": "Quantity rejected during quality inspection.",
    "outstanding_quantity": "Order quantity remaining unreceived or undispatched.",
    "dispatched_quantity": "Quantity issued for outbound delivery.",
    "delivered_quantity": "Quantity delivered to the customer.",
    "opening_quantity": "Inventory quantity before the movement.",
    "closing_quantity": "Inventory quantity after the movement.",
    "stock_quantity": "Physical stock quantity at the snapshot date.",
    "inventory_value_lkr": "Inventory carrying value in Sri Lankan rupees.",
    "movement_value_lkr": "Monetary value of an inventory movement.",
    "average_unit_cost_lkr": "Moving weighted average inventory cost per unit.",
    "exchange_rate": "LKR equivalent of one unit of transaction currency.",
    "revenue_lkr": "Recognized invoice revenue in LKR.",
    "cogs_lkr": "Cost of goods sold in LKR.",
    "gross_profit_lkr": "Invoice revenue less cost of goods sold.",
    "safety_stock": "Buffer stock held against demand uncertainty.",
    "reorder_point": "Inventory position threshold for replenishment.",
    "target_stock": "Desired inventory position after replenishment.",
    "minimum_order_quantity": "Minimum permitted purchasing quantity.",
    "budget_amount_lkr": "Approved departmental budget in LKR.",
    "expense_amount_lkr": "Actual departmental operating expense in LKR.",
    "ideal_cycle_time_minutes": "Ideal manufacturing time per finished unit.",
    "gross_quantity_per_unit": "Material requirement per unit including planned wastage.",
    "wastage_rate": "Expected material wastage expressed as a proportion.",
    "reference_id": "Identifier of the related business transaction.",
    "unit_of_measure": "Measurement unit associated with the quantity.",
}


def generate_data_dictionary(
    tables: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:

    table_records = []
    column_records = []

    foreign_key_lookup = {
        (child, column): f"{parent}.{PRIMARY_KEYS[parent]}"
        for child, column, parent in FOREIGN_KEYS
    }

    for table_name, dataframe in tables.items():

        domain, grain = TABLE_METADATA[table_name]

        table_records.append({
            "table_name": table_name,
            "business_domain": domain,
            "table_grain": grain,
            "primary_key": PRIMARY_KEYS[table_name],
            "record_count": len(dataframe),
            "column_count": len(dataframe.columns),
            "memory_mb": round(
                dataframe.memory_usage(deep=True).sum()
                / 1024**2,
                3,
            ),
        })

        for position, column in enumerate(
            dataframe.columns,
            start=1,
        ):

            series = dataframe[column]

            is_primary_key = (
                column == PRIMARY_KEYS[table_name]
            )

            foreign_reference = foreign_key_lookup.get(
                (table_name, column),
                "",
            )

            examples = (
                series.dropna()
                .astype(str)
                .drop_duplicates()
                .head(3)
                .tolist()
            )

            column_records.append({
                "table_name": table_name,
                "column_position": position,
                "column_name": column,
                "observed_pandas_dtype": str(series.dtype),
                "is_primary_key": is_primary_key,
                "is_foreign_key": bool(foreign_reference),
                "references": foreign_reference,
                "null_count": int(series.isna().sum()),
                "null_percentage": round(
                    series.isna().mean() * 100,
                    4,
                ),
                "distinct_count": int(series.nunique()),
                "observed_nullable": bool(series.isna().any()),
                "example_values": " | ".join(examples),
                "business_definition": COLUMN_DEFINITIONS.get(
                    column,
                    "",
                ),
            })

    return (
        pd.DataFrame(table_records),
        pd.DataFrame(column_records),
    )


def main():

    tables = load_erp_tables()

    table_summary, column_dictionary = (
        generate_data_dictionary(tables)
    )

    output_dir = PROCESSED_DATA_DIR / "metadata"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    table_summary.to_csv(
        output_dir / "table_catalog.csv",
        index=False,
    )

    column_dictionary.to_csv(
        output_dir / "column_dictionary.csv",
        index=False,
    )

    workbook_path = output_dir / "erp_data_dictionary.xlsx"

    with pd.ExcelWriter(
        workbook_path,
        engine="openpyxl",
    ) as writer:

        table_summary.to_excel(
            writer,
            sheet_name="Table Catalog",
            index=False,
        )

        column_dictionary.to_excel(
            writer,
            sheet_name="Column Dictionary",
            index=False,
        )

        for worksheet in writer.sheets.values():

            worksheet.freeze_panes = "A2"

            worksheet.auto_filter.ref = worksheet.dimensions

            for cells in worksheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in cells
                )

                worksheet.column_dimensions[
                    cells[0].column_letter
                ].width = min(max_length + 3, 65)

    print("\nERP DATA DICTIONARY")
    print("-" * 50)

    print(f"Tables documented: {len(table_summary)}")
    print(f"Columns documented: {len(column_dictionary)}")
    print(f"Records covered: {table_summary['record_count'].sum():,}")

    print(
        "Primary keys: "
        f"{column_dictionary['is_primary_key'].sum()}"
    )

    print(
        "Foreign keys: "
        f"{column_dictionary['is_foreign_key'].sum()}"
    )

    print(f"\nMetadata directory: {output_dir}")
    print(f"Excel workbook: {workbook_path}")


if __name__ == "__main__":
    main()