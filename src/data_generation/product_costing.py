"""Reconcile finished product costs with manufacturing BOMs."""

import pandas as pd
import numpy as np

from src.config.settings import RAW_DATA_DIR


LABOUR_COST_PER_MINUTE = 65.0
OVERHEAD_COST_PER_MINUTE = 45.0
MINIMUM_STANDARD_MARGIN = 0.20


def calculate_standard_product_costs(
    products: pd.DataFrame,
    bill_of_materials: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate consistent standard manufacturing costs."""

    material_costs = (
        bill_of_materials
        .groupby("product_id")["standard_material_cost_lkr"]
        .sum()
    )

    result = products.copy()

    result["standard_material_cost_lkr"] = (
        result["product_id"]
        .map(material_costs)
        .round(2)
    )

    if result["standard_material_cost_lkr"].isna().any():
        raise ValueError(
            "One or more products have no valid BOM."
        )

    result["standard_labour_cost_lkr"] = (
        result["ideal_cycle_time_minutes"]
        * LABOUR_COST_PER_MINUTE
    ).round(2)

    result["standard_overhead_cost_lkr"] = (
        result["ideal_cycle_time_minutes"]
        * OVERHEAD_COST_PER_MINUTE
    ).round(2)

    cost_columns = [
        "standard_material_cost_lkr",
        "standard_labour_cost_lkr",
        "standard_overhead_cost_lkr",
    ]

    result["standard_unit_cost_lkr"] = (
        result[cost_columns]
        .sum(axis=1)
        .round(2)
    )

    minimum_price = (
        result["standard_unit_cost_lkr"]
        / (1 - MINIMUM_STANDARD_MARGIN)
    )

    result["standard_selling_price_lkr"] = (
        np.ceil(
        np.maximum(
            result["standard_selling_price_lkr"],
            minimum_price,
        ) * 100
    ) / 100
    )

    return result


def main():
    """Update product master data with reconciled costs."""

    master_dir = RAW_DATA_DIR / "master"

    products = pd.read_csv(
        master_dir / "products.csv"
    )

    bill_of_materials = pd.read_csv(
        master_dir / "bill_of_materials.csv"
    )

    updated_products = calculate_standard_product_costs(
        products,
        bill_of_materials,
    )

    updated_products.to_csv(
        master_dir / "products.csv",
        index=False,
        encoding="utf-8",
    )

    print("Product costing completed.")
    print(f"Products updated: {len(updated_products)}")
    print(
        "Product master columns: "
        f"{len(updated_products.columns)}"
    )


if __name__ == "__main__":
    main()
