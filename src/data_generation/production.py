"""Simulate production planning, manufacturing and costing."""

from datetime import date
from math import ceil, floor

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED

from src.data_generation.inventory import InventoryLedger
from src.data_generation.quality import QualityEngine

from src.data_generation.product_costing import (
    LABOUR_COST_PER_MINUTE,
    OVERHEAD_COST_PER_MINUTE,
)


class ProductionEngine:
    """Coordinate production, material consumption and quality."""

    def __init__(
        self,
        products: pd.DataFrame,
        materials: pd.DataFrame,
        bill_of_materials: pd.DataFrame,
        production_lines: pd.DataFrame,
        warehouses: pd.DataFrame,
        inventory: InventoryLedger,
        quality: QualityEngine,
    ):

        self.rng = np.random.default_rng(RANDOM_SEED + 6)

        self.inventory = inventory
        self.quality = quality

        self.products = (
            products.set_index("product_id")
            .to_dict("index")
        )

        self.materials = (
            materials.set_index("material_id")
            .to_dict("index")
        )

        self.lines = (
            production_lines.set_index("line_id")
            .to_dict("index")
        )

        self.boms = {
            product_id: group.to_dict("records")
            for product_id, group
            in bill_of_materials.groupby("product_id")
        }

        self.warehouses = {
            (row.factory_id, row.warehouse_type):
            row.warehouse_id

            for row in warehouses.itertuples(index=False)
        }

        self.plans = []
        self.orders = []
        self.consumption = []
        self.operations = []

        self.used_line_dates = set()

    def calculate_material_requirements(
        self,
        product_id: str,
        production_quantity: int,
    ) -> dict[str, float]:
        """Calculate gross BOM requirements."""

        if (
            production_quantity < 0
            or not float(production_quantity).is_integer()
        ):
            raise ValueError(
                "Production quantity must be a non-negative integer."
            )

        requirements = {}

        for component in self.boms[product_id]:

            quantity = (
                production_quantity
                * component["gross_quantity_per_unit"]
            )

            if component["unit_of_measure"] == "PCS":
                quantity = ceil(quantity)
            else:
                quantity = round(quantity, 3)

            requirements[component["material_id"]] = quantity

        return requirements

    def get_material_limited_capacity(
        self,
        warehouse_id: str,
        product_id: str,
    ) -> int:
        """Calculate output supported by available materials."""

        capacities = []

        for component in self.boms[product_id]:

            available = self.inventory.get_quantity(
                warehouse_id,
                "MATERIAL",
                component["material_id"],
            )

            if component["unit_of_measure"] == "PCS":
                available = floor(available)

            capacity = floor(
                available
                / component["gross_quantity_per_unit"]
            )

            capacities.append(capacity)

        return max(0, min(capacities))

    def execute_production(
        self,
        production_date: date,
        line_id: str,
        product_id: str,
        planned_quantity: int,
    ) -> dict:
        """Plan and execute one daily production order."""

        if (
            planned_quantity <= 0
            or not float(planned_quantity).is_integer()
        ):
            raise ValueError(
                "Planned quantity must be a positive integer."
            )

        planned_quantity = int(planned_quantity)

        line_key = (production_date, line_id)

        if line_key in self.used_line_dates:
            raise ValueError(
                "Production line already allocated for this date."
            )

        line = self.lines[line_id]
        product = self.products[product_id]

        factory_id = line["factory_id"]

        raw_warehouse = self.warehouses[
            (factory_id, "Raw Materials")
        ]

        finished_warehouse = self.warehouses[
            (factory_id, "Finished Goods")
        ]

        plan_id = f"PLN{len(self.plans) + 1:07d}"

        order_id = f"PRO{len(self.orders) + 1:07d}"

        planned_minutes = (
            line["shifts_per_day"]
            * line["shift_duration_minutes"]
        )

        ideal_cycle_time = product[
            "ideal_cycle_time_minutes"
        ]

        downtime_rate = float(
            np.clip(
                line["baseline_downtime_rate"]
                * self.rng.uniform(0.5, 1.8),
                0,
                0.40,
            )
        )

        downtime_minutes = round(
            planned_minutes * downtime_rate,
            2,
        )

        available_minutes = round(
            planned_minutes - downtime_minutes,
            2,
        )

        efficiency = float(
            np.clip(
                line["target_efficiency"]
                * self.rng.uniform(0.85, 1.05),
                0.50,
                0.99,
            )
        )

        line_capacity = floor(
            available_minutes
            * efficiency
            / ideal_cycle_time
        )

        material_capacity = (
            self.get_material_limited_capacity(
                raw_warehouse,
                product_id,
            )
        )

        produced_quantity = max(
            0,
            min(
                planned_quantity,
                line_capacity,
                material_capacity,
            ),
        )

        self.plans.append({
            "plan_id": plan_id,
            "plan_date": production_date,
            "factory_id": factory_id,
            "line_id": line_id,
            "product_id": product_id,
            "planned_quantity": planned_quantity,
            "planned_minutes": planned_minutes,
            "plan_status": (
                "Executed"
                if produced_quantity > 0
                else "Material Shortage"
            ),
        })

        self.used_line_dates.add(line_key)

        material_cost = 0.0
        labour_cost = 0.0
        overhead_cost = 0.0

        accepted_quantity = 0
        rejected_quantity = 0

        operating_minutes = 0.0

        if produced_quantity > 0:

            requirements = (
                self.calculate_material_requirements(
                    product_id,
                    produced_quantity,
                )
            )

            # Consume actual raw materials.
            for material_id, quantity in requirements.items():

                consumption_id = (
                    f"CON{len(self.consumption) + 1:08d}"
                )

                movement = self.inventory.record_movement(
                    movement_date=production_date,
                    warehouse_id=raw_warehouse,
                    item_type="MATERIAL",
                    item_id=material_id,
                    movement_type="PRODUCTION_ISSUE",
                    quantity=quantity,
                    reference_type="MATERIAL_CONSUMPTION",
                    reference_id=consumption_id,
                )

                material_cost += movement[
                    "movement_value_lkr"
                ]

                self.consumption.append({
                    "consumption_id": consumption_id,
                    "production_order_id": order_id,
                    "consumption_date": production_date,
                    "warehouse_id": raw_warehouse,
                    "material_id": material_id,
                    "consumed_quantity": quantity,
                    "unit_of_measure": self.materials[
                        material_id
                    ]["unit_of_measure"],
                    "unit_cost_lkr": movement[
                        "unit_cost_lkr"
                    ],
                    "consumption_cost_lkr": movement[
                        "movement_value_lkr"
                    ],
                })

            operating_minutes = round(
                produced_quantity
                * ideal_cycle_time
                / efficiency,
                2,
            )

            operating_minutes = min(
                operating_minutes,
                available_minutes,
            )

            rejection_probability = float(
                self.rng.uniform(0.01, 0.06)
            )

            inspection = self.quality.inspect_production(
                inspection_date=production_date,
                production_order_id=order_id,
                factory_id=factory_id,
                product_id=product_id,
                produced_quantity=produced_quantity,
                rejection_probability=rejection_probability,
            )

            accepted_quantity = int(
                inspection["accepted_quantity"]
            )

            rejected_quantity = int(
                inspection["rejected_quantity"]
            )

            labour_cost = round(
                operating_minutes * LABOUR_COST_PER_MINUTE,
                2,
            )

            overhead_cost = round(
                operating_minutes * OVERHEAD_COST_PER_MINUTE,
                2,
            )

        material_cost = round(material_cost, 2)

        total_cost = round(
            material_cost + labour_cost + overhead_cost,
            2,
        )

        # Allocate manufacturing cost to accepted output.
        unit_cost = (
            total_cost / accepted_quantity
            if accepted_quantity > 0
            else 0.0
        )

        if accepted_quantity > 0:

            self.inventory.record_movement(
                movement_date=production_date,
                warehouse_id=finished_warehouse,
                item_type="PRODUCT",
                item_id=product_id,
                movement_type="PRODUCTION_RECEIPT",
                quantity=accepted_quantity,
                reference_type="PRODUCTION_ORDER",
                reference_id=order_id,
                unit_cost_lkr=unit_cost,
            )

        idle_minutes = round(
            planned_minutes
            - downtime_minutes
            - operating_minutes,
            2,
        )

        availability = (
            operating_minutes / planned_minutes
        )

        performance = (
            produced_quantity
            * ideal_cycle_time
            / operating_minutes
            if operating_minutes > 0
            else 0.0
        )

        performance = min(1.0, performance)

        quality_rate = (
            accepted_quantity / produced_quantity
            if produced_quantity > 0
            else 0.0
        )

        oee = availability * performance * quality_rate

        if produced_quantity == 0:
            status = "Not Started"
        elif produced_quantity < planned_quantity:
            status = "Partially Completed"
        else:
            status = "Completed"

        order = {
            "production_order_id": order_id,
            "plan_id": plan_id,
            "production_date": production_date,
            "factory_id": factory_id,
            "line_id": line_id,
            "product_id": product_id,
            "planned_quantity": planned_quantity,
            "produced_quantity": produced_quantity,
            "accepted_quantity": accepted_quantity,
            "rejected_quantity": rejected_quantity,
            "material_cost_lkr": material_cost,
            "labour_cost_lkr": labour_cost,
            "overhead_cost_lkr": overhead_cost,
            "total_production_cost_lkr": total_cost,
            "actual_unit_cost_lkr": round(unit_cost, 6),
            "production_loss_lkr": (
                total_cost if accepted_quantity == 0 else 0.0
            ),
            "production_status": status,
        }

        self.orders.append(order)

        self.operations.append({
            "operation_id": (
                f"OPR{len(self.operations) + 1:07d}"
            ),
            "production_order_id": order_id,
            "operation_date": production_date,
            "line_id": line_id,
            "operation_name": "Garment Manufacturing",
            "planned_minutes": planned_minutes,
            "downtime_minutes": downtime_minutes,
            "idle_minutes": idle_minutes,
            "operating_minutes": operating_minutes,
            "ideal_cycle_time_minutes": ideal_cycle_time,
            "produced_quantity": produced_quantity,
            "accepted_quantity": accepted_quantity,
            "availability": round(availability, 6),
            "performance": round(performance, 6),
            "quality_rate": round(quality_rate, 6),
            "oee": round(oee, 6),
        })

        return order.copy()

    def to_dataframes(self) -> dict[str, pd.DataFrame]:

        return {
            "production_plans": pd.DataFrame(self.plans),
            "production_orders": pd.DataFrame(self.orders),
            "material_consumption": pd.DataFrame(
                self.consumption
            ),
            "production_operations": pd.DataFrame(
                self.operations
            ),
        }
