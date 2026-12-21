"""Generate category-specific manufacturing bills of materials."""

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED, RAW_DATA_DIR


# Material category: (minimum quantity, maximum quantity)
BOM_TEMPLATES = {
    "T-Shirts": {
        "Fabric": (0.8, 1.3),
        "Thread": (40, 70),
        "Labels": (2, 3),
        "Packaging": (1, 1),
    },
    "Polo Shirts": {
        "Fabric": (1.0, 1.5),
        "Thread": (60, 90),
        "Buttons": (2, 4),
        "Labels": (2, 3),
        "Packaging": (1, 1),
    },
    "Sportswear": {
        "Fabric": (1.1, 1.7),
        "Thread": (70, 110),
        "Zippers": (1, 1),
        "Elastic": (0.4, 0.8),
        "Labels": (2, 3),
        "Packaging": (1, 1),
    },
    "Activewear": {
        "Fabric": (0.9, 1.5),
        "Thread": (60, 100),
        "Elastic": (0.4, 0.9),
        "Labels": (2, 3),
        "Packaging": (1, 1),
    },
    "Casualwear": {
        "Fabric": (1.2, 1.8),
        "Thread": (70, 110),
        "Buttons": (3, 6),
        "Labels": (2, 3),
        "Packaging": (1, 1),
        "Accessories": (1, 2),
    },
    "Workwear": {
        "Fabric": (1.5, 2.3),
        "Thread": (90, 140),
        "Buttons": (4, 7),
        "Zippers": (1, 2),
        "Labels": (2, 3),
        "Packaging": (1, 1),
        "Accessories": (1, 3),
    },
}


WASTAGE_RANGES = {
    "Fabric": (0.03, 0.08),
    "Thread": (0.02, 0.05),
    "Elastic": (0.02, 0.05),
    "Buttons": (0.005, 0.02),
    "Zippers": (0.005, 0.02),
    "Labels": (0.005, 0.02),
    "Packaging": (0.005, 0.02),
    "Accessories": (0.005, 0.02),
}


def generate_bill_of_materials(
    products: pd.DataFrame,
    materials: pd.DataFrame,
) -> pd.DataFrame:
    """Generate material requirements for every finished product."""

    rng = np.random.default_rng(RANDOM_SEED + 2)

    records = []

    material_groups = {
        category: group.reset_index(drop=True)
        for category, group in materials.groupby(
            "material_category"
        )
    }

    for product in products.itertuples(index=False):

        template = BOM_TEMPLATES[
            product.product_category
        ]

        for category, quantity_range in template.items():

            available_materials = material_groups[category]

            material = available_materials.iloc[
                int(rng.integers(len(available_materials)))
            ]

            minimum, maximum = quantity_range

            if material["unit_of_measure"] == "PCS":

                quantity = int(
                    rng.integers(
                        int(minimum),
                        int(maximum) + 1,
                    )
                )

            else:

                quantity = round(
                    float(rng.uniform(minimum, maximum)),
                    3,
                )

            wastage_rate = round(
                float(rng.uniform(*WASTAGE_RANGES[category])),
                4,
            )

            gross_quantity = round(
                quantity * (1 + wastage_rate),
                6,
            )

            material_cost = round(
                gross_quantity
                * material["standard_unit_cost_lkr"],
                2,
            )

            records.append({
                "bom_id": f"BOM{len(records) + 1:05d}",
                "product_id": product.product_id,
                "material_id": material["material_id"],
                "quantity_per_unit": quantity,
                "unit_of_measure": (
                    material["unit_of_measure"]
                ),
                "wastage_rate": wastage_rate,
                "gross_quantity_per_unit": gross_quantity,
                "standard_material_cost_lkr": material_cost,
                "bom_version": "1.0",
                "bom_status": "Active",
            })

    return pd.DataFrame(records)


def main():
    """Generate and export product bills of materials."""

    master_dir = RAW_DATA_DIR / "master"

    products = pd.read_csv(
        master_dir / "products.csv"
    )

    materials = pd.read_csv(
        master_dir / "materials.csv"
    )

    bill_of_materials = generate_bill_of_materials(
        products,
        materials,
    )

    bill_of_materials.to_csv(
        master_dir / "bill_of_materials.csv",
        index=False,
        encoding="utf-8",
    )

    print("Bill of Materials generation completed.")
    print(f"BOM components: {len(bill_of_materials)}")
    print(
        "Products covered: "
        f"{bill_of_materials['product_id'].nunique()}"
    )
    print(
        "Unique materials used: "
        f"{bill_of_materials['material_id'].nunique()}"
    )


if __name__ == "__main__":
    main()
