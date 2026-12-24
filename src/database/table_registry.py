"""Operational ERP table registry."""

SCHEMA_TABLES = {
    "master": (
        "factories",
        "warehouses",
        "production_lines",
        "suppliers",
        "customers",
        "products",
        "materials",
        "supplier_materials",
        "bill_of_materials",
    ),
    "procurement": (
        "purchase_requisitions",
        "purchase_orders",
        "purchase_order_items",
        "inbound_deliveries",
        "goods_receipts",
        "goods_receipt_items",
    ),
    "inventory": (
        "inventory_movements",
        "inventory_snapshots",
        "inventory_policies",
    ),
    "production": (
        "production_plans",
        "production_orders",
        "material_consumption",
        "production_operations",
    ),
    "quality": (
        "quality_inspections",
        "quality_defects",
    ),
    "sales": (
        "sales_orders",
        "sales_order_items",
        "sales_invoices",
    ),
    "logistics": (
        "outbound_deliveries",
        "outbound_delivery_items",
        "shipments",
    ),
    "finance": (
        "exchange_rates",
        "department_budgets",
        "operating_expenses",
    ),
}

TABLE_SCHEMAS = {
    table: schema
    for schema, tables in SCHEMA_TABLES.items()
    for table in tables
}