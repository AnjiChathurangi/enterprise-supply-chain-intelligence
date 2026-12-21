"""Central configuration for the enterprise supply chain simulation."""

from datetime import date
from pathlib import Path


# Project directories
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_DIR = PROJECT_ROOT / "data" / "processed"
EXPORT_DATA_DIR = PROJECT_ROOT / "data" / "exports"


# Simulation settings
RANDOM_SEED = 42

START_DATE = date(2023, 1, 1)
END_DATE = date(2025, 12, 31)

COMPANY_NAME = "IM Apparel Manufacturing"
BASE_CURRENCY = "LKR"


# Master data sizes
NUM_SUPPLIERS = 40
NUM_CUSTOMERS = 100
NUM_PRODUCTS = 60
NUM_MATERIALS = 80


# Manufacturing facilities
FACTORIES = (
    ("FAC001", "IM Biyagama", "Biyagama", 6),
    ("FAC002", "IM Katunayake", "Katunayake", 5),
    ("FAC003", "IM Koggala", "Koggala", 4),
)


# Finished product categories
PRODUCT_CATEGORIES = (
    "T-Shirts",
    "Polo Shirts",
    "Sportswear",
    "Activewear",
    "Casualwear",
    "Workwear",
)


# Raw material categories and units
MATERIAL_CATEGORIES = {
    "Fabric": "M",
    "Thread": "M",
    "Buttons": "PCS",
    "Zippers": "PCS",
    "Labels": "PCS",
    "Elastic": "M",
    "Packaging": "PCS",
    "Accessories": "PCS",
}


# Customer markets and transaction currencies
CUSTOMER_MARKETS = {
    "Sri Lanka": "LKR",
    "United States": "USD",
    "United Kingdom": "GBP",
    "Germany": "EUR",
    "France": "EUR",
    "Canada": "CAD",
    "Australia": "AUD",
    "Netherlands": "EUR",
}


# Monthly demand seasonality multipliers
MONTHLY_SEASONALITY = {
    1: 0.85,
    2: 0.80,
    3: 0.95,
    4: 1.05,
    5: 0.90,
    6: 0.95,
    7: 1.00,
    8: 1.10,
    9: 1.20,
    10: 1.35,
    11: 1.45,
    12: 1.15,
}


# SQL Server local development configuration
SQL_SERVER = "localhost"
SQL_DRIVER = "ODBC Driver 17 for SQL Server"

OPERATIONAL_DATABASE = "IM_ERP"
WAREHOUSE_DATABASE = "IM_DW"
