"""Generate supplier-material sourcing relationships."""

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED, RAW_DATA_DIR


# Synthetic reference exchange rate, not a live market rate.
REFERENCE_USD_LKR = 320.0


def generate_supplier_materials(
    suppliers: pd.DataFrame,
    materials: pd.DataFrame,
) -> pd.DataFrame:
    """Assign valid sourcing options to every raw material."""

    rng = np.random.default_rng(RANDOM_SEED + 1)

    records = []

    for material in materials.itertuples(index=False):

        supplier_count = int(rng.integers(2, 5))

        selected_indices = rng.choice(
            len(suppliers),
            size=supplier_count,
            replace=False,
        )

        candidates = []

        for supplier in suppliers.iloc[
            selected_indices
        ].itertuples(index=False):

            reference_price_lkr = round(
                material.standard_unit_cost_lkr
                * float(rng.uniform(0.85, 1.20)),
                2,
            )

            exchange_rate = (
                1.0
                if supplier.currency == "LKR"
                else REFERENCE_USD_LKR
            )

            unit_price = round(
                reference_price_lkr / exchange_rate,
                6,
            )

            unit_price_lkr = round(
                unit_price * exchange_rate,
                2,
            )

            lead_time = max(
                1,
                supplier.standard_lead_time_days
                + int(rng.integers(-2, 6)),
            )

            minimum_order_quantity = max(
                material.minimum_order_quantity,
                int(
                    np.ceil(
                        material.minimum_order_quantity
                        * rng.uniform(1.0, 1.5)
                    )
                ),
            )

            candidates.append({
                "supplier_id": supplier.supplier_id,
                "material_id": material.material_id,
                "unit_price": unit_price,
                "currency": supplier.currency,
                "unit_price_lkr": unit_price_lkr,
                "lead_time_days": lead_time,
                "minimum_order_quantity": (
                    minimum_order_quantity
                ),
                "delivery_reliability": (
                    supplier.delivery_reliability
                ),
            })

        # Compare suppliers using cost, lead time and reliability.
        lowest_price = min(
            item["unit_price_lkr"]
            for item in candidates
        )

        shortest_lead_time = min(
            item["lead_time_days"]
            for item in candidates
        )

        scores = [
            0.45 * lowest_price / item["unit_price_lkr"]
            + 0.25 * shortest_lead_time / item["lead_time_days"]
            + 0.30 * item["delivery_reliability"]
            for item in candidates
        ]

        preferred_index = int(np.argmax(scores))

        for index, candidate in enumerate(candidates):

            candidate.pop("delivery_reliability")

            records.append({
                "supplier_material_id": (
                    f"SM{len(records) + 1:05d}"
                ),
                **candidate,
                "is_preferred_supplier": (
                    index == preferred_index
                ),
                "supplier_material_status": "Active",
            })

    return pd.DataFrame(records)


def main():
    """Load master data and export sourcing relationships."""

    master_dir = RAW_DATA_DIR / "master"

    suppliers = pd.read_csv(
        master_dir / "suppliers.csv"
    )

    materials = pd.read_csv(
        master_dir / "materials.csv"
    )

    supplier_materials = generate_supplier_materials(
        suppliers,
        materials,
    )

    supplier_materials.to_csv(
        master_dir / "supplier_materials.csv",
        index=False,
        encoding="utf-8",
    )

    print("Supplier-material generation completed.")
    print(f"Relationships: {len(supplier_materials)}")
    print(
        "Materials covered: "
        f"{supplier_materials['material_id'].nunique()}"
    )
    print(
        "Preferred supplier relationships: "
        f"{supplier_materials['is_preferred_supplier'].sum()}"
    )


if __name__ == "__main__":
    main()
