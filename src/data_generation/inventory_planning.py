"""Generate baseline inventory policies and replenishment decisions."""

from math import ceil, sqrt

import pandas as pd

from src.config.settings import START_DATE


SERVICE_LEVEL = 0.95
SERVICE_FACTOR = 1.645
DEMAND_VARIABILITY = 0.30
COVERAGE_DAYS = 14

# Initial planning assumption across all factories.
BASE_DAILY_PRODUCT_DEMAND = 6000


def generate_inventory_policies(
    factories: pd.DataFrame,
    warehouses: pd.DataFrame,
    products: pd.DataFrame,
    materials: pd.DataFrame,
    bill_of_materials: pd.DataFrame,
    supplier_materials: pd.DataFrame,
) -> pd.DataFrame:
    """Estimate material requirements and warehouse stock policies."""

    product_weights = products.set_index(
        "product_id"
    )["demand_weight"]

    product_demand = (
        product_weights
        / product_weights.sum()
        * BASE_DAILY_PRODUCT_DEMAND
    )

    bom = bill_of_materials.copy()

    bom["estimated_daily_product_demand"] = (
        bom["product_id"].map(product_demand)
    )

    bom["estimated_daily_material_demand"] = (
        bom["estimated_daily_product_demand"]
        * bom["gross_quantity_per_unit"]
    )

    material_demand = (
        bom.groupby("material_id")[
            "estimated_daily_material_demand"
        ].sum()
    )

    preferred_suppliers = (
        supplier_materials.loc[
            supplier_materials["is_preferred_supplier"]
        ]
        .set_index("material_id")
        .to_dict("index")
    )

    factory_weights = (
        factories.set_index("factory_id")[
            "number_of_lines"
        ]
        / factories["number_of_lines"].sum()
    )

    raw_warehouses = warehouses.loc[
        warehouses["warehouse_type"] == "Raw Materials"
    ]

    records = []

    for warehouse in raw_warehouses.itertuples(index=False):

        factory_share = factory_weights[
            warehouse.factory_id
        ]

        for material in materials.itertuples(index=False):

            material_id = material.material_id

            supplier = preferred_suppliers[material_id]

            daily_demand = round(
                float(
                    material_demand.get(material_id, 0)
                    * factory_share
                ),
                3,
            )

            daily_std = round(
                daily_demand * DEMAND_VARIABILITY,
                3,
            )

            lead_time = int(
                supplier["lead_time_days"]
            )

            safety_stock = ceil(
                SERVICE_FACTOR
                * daily_std
                * sqrt(lead_time)
            )

            reorder_point = ceil(
                daily_demand * lead_time
                + safety_stock
            )

            target_stock = ceil(
                reorder_point
                + daily_demand * COVERAGE_DAYS
            )

            moq = int(
                supplier["minimum_order_quantity"]
            )

            if daily_demand > 0:

                target_stock = max(
                    target_stock,
                    reorder_point + moq,
                )

            records.append({
                "policy_id": (
                    f"POL{len(records) + 1:05d}"
                ),
                "warehouse_id": warehouse.warehouse_id,
                "material_id": material_id,
                "preferred_supplier_id": supplier[
                    "supplier_id"
                ],
                "average_daily_demand": daily_demand,
                "daily_demand_std": daily_std,
                "lead_time_days": lead_time,
                "target_service_level": SERVICE_LEVEL,
                "safety_stock": safety_stock,
                "reorder_point": reorder_point,
                "target_stock": target_stock,
                "minimum_order_quantity": moq,
                "coverage_days": COVERAGE_DAYS,
                "unit_of_measure": (
                    material.unit_of_measure
                ),
                "effective_date": START_DATE,
                "policy_status": (
                    "Active"
                    if daily_demand > 0
                    else "Inactive"
                ),
            })

    return pd.DataFrame(records)


def calculate_replenishment_quantity(
    policy: dict,
    on_hand_quantity: float,
    open_purchase_quantity: float,
) -> float:
    """Return the recommended replenishment quantity."""

    if on_hand_quantity < 0 or open_purchase_quantity < 0:
        raise ValueError(
            "Inventory quantities cannot be negative."
        )

    if policy["policy_status"] != "Active":
        return 0

    inventory_position = (
        on_hand_quantity + open_purchase_quantity
    )

    if inventory_position > policy["reorder_point"]:
        return 0

    required_quantity = max(
        policy["minimum_order_quantity"],
        policy["target_stock"] - inventory_position,
    )

    if policy["unit_of_measure"] == "PCS":
        return ceil(required_quantity)

    return round(required_quantity, 3)
