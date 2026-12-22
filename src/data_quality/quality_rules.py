"""Business rules for ERP data quality assessment."""

from src.config.settings import MATERIAL_CATEGORIES


REQUIRED_FIELDS = {
    "suppliers": (
        "country",
    ),
    "customers": (
        "customer_segment",
    ),
    "products": (
        "product_category",
    ),
}


CATEGORY_DOMAINS = {
    ("customers", "market_type"): (
        "Domestic",
        "Export",
    ),
    ("materials", "material_category"): tuple(
        MATERIAL_CATEGORIES
    ),
    ("shipments", "transport_mode"): (
        "Road",
        "Air",
        "Sea",
        "Unknown",
    ),
}


DATE_FIELDS = {
    "purchase_orders": (
        "order_date",
    ),
    "sales_orders": (
        "order_date",
    ),
}


POSITIVE_FIELDS = {
    "sales_order_items": (
        "ordered_quantity",
    ),
}


NON_NEGATIVE_FIELDS = {
    "goods_receipt_items": (
        "accepted_quantity",
    ),
}


ISSUE_SEVERITY = {
    "missing": "Medium",
    "whitespace": "Low",
    "lowercase": "Low",
    "date_format": "Low",
    "duplicate_record": "High",
    "duplicate_key": "Critical",
    "missing_key": "Critical",
    "invalid_category": "High",
    "invalid_date": "High",
    "negative": "Critical",
    "invalid_numeric": "Critical",
    "orphan_key": "Critical",
}