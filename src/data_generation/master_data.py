"""Generate reproducible ERP master data for IM Apparel Manufacturing."""

import numpy as np
import pandas as pd
from faker import Faker

from src.config.settings import (
    RANDOM_SEED,
    RAW_DATA_DIR,
    FACTORIES,
    NUM_SUPPLIERS,
    NUM_CUSTOMERS,
    NUM_PRODUCTS,
    NUM_MATERIALS,
    PRODUCT_CATEGORIES,
    MATERIAL_CATEGORIES,
    CUSTOMER_MARKETS,
)


def generate_master_data():
    """Generate interconnected enterprise master data."""

    rng = np.random.default_rng(RANDOM_SEED)

    fake = Faker("en_US")
    fake.seed_instance(RANDOM_SEED)

    # --------------------------------------------------
    # 1. Factories
    # --------------------------------------------------

    factories = pd.DataFrame(
        FACTORIES,
        columns=[
            "factory_id",
            "factory_name",
            "location",
            "number_of_lines",
        ],
    )

    factories["country"] = "Sri Lanka"
    factories["operating_status"] = "Active"

    # --------------------------------------------------
    # 2. Warehouses
    # --------------------------------------------------

    warehouse_records = []

    for factory in factories.itertuples(index=False):

        for warehouse_type in ["Raw Materials", "Finished Goods"]:

            warehouse_records.append({
                "warehouse_id": f"WH{len(warehouse_records) + 1:03d}",
                "factory_id": factory.factory_id,
                "warehouse_name": (
                    f"{factory.location} {warehouse_type}"
                ),
                "warehouse_type": warehouse_type,
                "storage_capacity_m3": int(
                    rng.integers(1500, 5001)
                ),
                "operating_status": "Active",
            })

    warehouses = pd.DataFrame(warehouse_records)

    # --------------------------------------------------
    # 3. Production lines
    # --------------------------------------------------

    line_records = []

    for factory in factories.itertuples(index=False):

        for line_number in range(1, factory.number_of_lines + 1):

            line_records.append({
                "line_id": f"LINE{len(line_records) + 1:03d}",
                "factory_id": factory.factory_id,
                "line_name": f"{factory.location} Line {line_number:02d}",
                "workers_per_shift": int(rng.integers(20, 41)),
                "shifts_per_day": 2,
                "shift_duration_minutes": 480,
                "target_efficiency": round(
                    float(rng.uniform(0.80, 0.95)), 4
                ),
                "baseline_downtime_rate": round(
                    float(rng.uniform(0.03, 0.15)), 4
                ),
                "operating_status": "Active",
            })

    production_lines = pd.DataFrame(line_records)

    # --------------------------------------------------
    # 4. Suppliers
    # --------------------------------------------------

    supplier_countries = [
        "Sri Lanka",
        "India",
        "China",
        "Bangladesh",
        "Vietnam",
        "Pakistan",
    ]

    supplier_records = []

    for i in range(1, NUM_SUPPLIERS + 1):

        country = str(
            rng.choice(
                supplier_countries,
                p=[0.35, 0.20, 0.20, 0.10, 0.10, 0.05],
            )
        )

        is_local = country == "Sri Lanka"

        reliability = round(
            float(rng.uniform(0.70, 0.99)), 4
        )

        if reliability >= 0.92:
            supplier_rating = "A"
        elif reliability >= 0.82:
            supplier_rating = "B"
        else:
            supplier_rating = "C"

        supplier_records.append({
            "supplier_id": f"SUP{i:03d}",
            "supplier_name": f"{fake.company()} Materials",
            "country": country,
            "supplier_type": (
                "Domestic" if is_local else "International"
            ),
            "currency": "LKR" if is_local else "USD",
            "standard_lead_time_days": int(
                rng.integers(3, 11)
                if is_local
                else rng.integers(15, 46)
            ),
            "payment_terms_days": int(
                rng.choice([15, 30, 45, 60])
            ),
            "delivery_reliability": reliability,
            "baseline_rejection_rate": round(
                float(rng.uniform(0.005, 0.06)), 4
            ),
            "supplier_rating": supplier_rating,
            "supplier_status": "Active",
        })

    suppliers = pd.DataFrame(supplier_records)

    # --------------------------------------------------
    # 5. Customers
    # --------------------------------------------------

    countries = list(CUSTOMER_MARKETS)

    customer_records = []

    for i in range(1, NUM_CUSTOMERS + 1):

        country = str(
            rng.choice(
                countries,
                p=[
                    0.15,  # Sri Lanka
                    0.25,  # United States
                    0.20,  # United Kingdom
                    0.10,  # Germany
                    0.08,  # France
                    0.07,  # Canada
                    0.08,  # Australia
                    0.07,  # Netherlands
                ],
            )
        )

        segment = str(
            rng.choice(
                [
                    "Retail Chain",
                    "Wholesale Distributor",
                    "Fashion Brand",
                    "Corporate Buyer",
                ],
                p=[0.30, 0.30, 0.25, 0.15],
            )
        )

        customer_records.append({
            "customer_id": f"CUS{i:03d}",
            "customer_name": f"{fake.company()} Apparel",
            "country": country,
            "market_type": (
                "Domestic"
                if country == "Sri Lanka"
                else "Export"
            ),
            "customer_segment": segment,
            "currency": CUSTOMER_MARKETS[country],
            "payment_terms_days": int(
                rng.choice([15, 30, 45, 60])
            ),
            "demand_weight": round(
                float(rng.lognormal(mean=0, sigma=0.6)), 4
            ),
            "customer_status": "Active",
        })

    customers = pd.DataFrame(customer_records)

    # --------------------------------------------------
    # 6. Finished products
    # --------------------------------------------------

    # Category-specific price, production cost and cycle-time ranges.
    product_profiles = {
        "T-Shirts": (1800, 3200, 700, 1400, 0.7, 1.2),
        "Polo Shirts": (2500, 4500, 1000, 2000, 1.0, 1.8),
        "Sportswear": (2800, 5500, 1200, 2500, 1.2, 2.2),
        "Activewear": (3000, 6500, 1400, 3000, 1.3, 2.5),
        "Casualwear": (2200, 5000, 900, 2200, 1.0, 2.0),
        "Workwear": (3500, 7500, 1600, 3500, 1.5, 3.0),
    }

    product_records = []

    for i in range(1, NUM_PRODUCTS + 1):

        category = PRODUCT_CATEGORIES[
            (i - 1) % len(PRODUCT_CATEGORIES)
        ]

        (
            price_min,
            price_max,
            cost_min,
            cost_max,
            cycle_min,
            cycle_max,
        ) = product_profiles[category]

        selling_price = round(
            float(rng.uniform(price_min, price_max)), 2
        )

        standard_cost = round(
            float(
                rng.uniform(
                    cost_min,
                    min(cost_max, selling_price * 0.85),
                )
            ),
            2,
        )

        product_records.append({
            "product_id": f"PRD{i:03d}",
            "sku": f"IM-FG-{i:04d}",
            "product_name": f"{category} Style {i:03d}",
            "product_category": category,
            "unit_of_measure": "PCS",
            "standard_selling_price_lkr": selling_price,
            "standard_unit_cost_lkr": standard_cost,
            "ideal_cycle_time_minutes": round(
                float(rng.uniform(cycle_min, cycle_max)), 3
            ),
            "demand_weight": round(
                float(rng.lognormal(mean=0, sigma=0.5)), 4
            ),
            "product_status": "Active",
        })

    products = pd.DataFrame(product_records)

    # --------------------------------------------------
    # 7. Raw materials
    # --------------------------------------------------

    # Category-specific unit cost and minimum order quantities.
    material_profiles = {
        "Fabric": (350, 1200, 100, 500),
        "Thread": (0.5, 3, 1000, 5000),
        "Buttons": (5, 25, 500, 2000),
        "Zippers": (40, 180, 100, 500),
        "Labels": (3, 15, 500, 2000),
        "Elastic": (25, 120, 100, 500),
        "Packaging": (10, 80, 200, 1000),
        "Accessories": (5, 100, 100, 500),
    }

    material_records = []
    material_categories = list(MATERIAL_CATEGORIES)

    for i in range(1, NUM_MATERIALS + 1):

        category = material_categories[
            (i - 1) % len(material_categories)
        ]

        cost_min, cost_max, moq_min, moq_max = (
            material_profiles[category]
        )

        material_records.append({
            "material_id": f"MAT{i:03d}",
            "material_code": f"IM-RM-{i:04d}",
            "material_name": f"{category} Type {i:03d}",
            "material_category": category,
            "unit_of_measure": MATERIAL_CATEGORIES[category],
            "standard_unit_cost_lkr": round(
                float(rng.uniform(cost_min, cost_max)), 2
            ),
            "minimum_order_quantity": int(
                rng.integers(moq_min, moq_max + 1)
            ),
            "standard_lead_time_days": int(
                rng.integers(5, 31)
            ),
            "material_status": "Active",
        })

    materials = pd.DataFrame(material_records)

    return {
        "factories": factories,
        "warehouses": warehouses,
        "production_lines": production_lines,
        "suppliers": suppliers,
        "customers": customers,
        "products": products,
        "materials": materials,
    }


def main():
    """Generate and export master data as CSV source files."""

    master_data = generate_master_data()

    output_dir = RAW_DATA_DIR / "master"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("\nIM Apparel Manufacturing - Master Data Generation")
    print("-" * 60)

    for table_name, dataframe in master_data.items():

        output_path = output_dir / f"{table_name}.csv"

        dataframe.to_csv(
            output_path,
            index=False,
            encoding="utf-8",
        )

        print(
            f"{table_name:<25} "
            f"{len(dataframe):>5} records | "
            f"{len(dataframe.columns):>2} columns"
        )

    total_records = sum(
        len(dataframe)
        for dataframe in master_data.values()
    )

    print("-" * 60)
    print(f"Total master records: {total_records}")
    print(f"Output directory: {output_dir}")


if __name__ == "__main__":
    main()
