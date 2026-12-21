"""Simulate incoming and finished product quality inspections."""

from datetime import date

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED


INCOMING_DEFECTS = {
    "Material Damage": 0.30,
    "Specification Mismatch": 0.25,
    "Colour Variation": 0.20,
    "Component Defect": 0.15,
    "Packaging Damage": 0.10,
}


PRODUCTION_DEFECTS = {
    "Stitching Defect": 0.35,
    "Measurement Error": 0.20,
    "Fabric Defect": 0.15,
    "Appearance Defect": 0.15,
    "Component Defect": 0.10,
    "Packaging Defect": 0.05,
}


class QualityEngine:
    """Manage quality inspections and defect classifications."""

    def __init__(self):

        self.rng = np.random.default_rng(RANDOM_SEED + 5)

        self.inspections = []
        self.defects = []

    def record_inspection(
        self,
        inspection_date: date,
        inspection_type: str,
        reference_id: str,
        factory_id: str,
        item_id: str,
        inspected_quantity: float,
        rejected_quantity: float,
        unit_of_measure: str,
    ) -> dict:
        """Record inspection results and classify rejected quantities."""

        if inspection_type not in {
            "Incoming Material",
            "Finished Product",
        }:
            raise ValueError("Invalid inspection type.")

        if (
            not np.isfinite(inspected_quantity)
            or not np.isfinite(rejected_quantity)
            or inspected_quantity <= 0
            or rejected_quantity < 0
            or rejected_quantity > inspected_quantity
        ):
            raise ValueError("Invalid inspection quantities.")

        if unit_of_measure == "PCS":

            if (
                not float(inspected_quantity).is_integer()
                or not float(rejected_quantity).is_integer()
            ):
                raise ValueError(
                    "Piece quantities must be whole numbers."
                )

        inspection_id = (
            f"QI{len(self.inspections) + 1:07d}"
        )

        accepted_quantity = round(
            inspected_quantity - rejected_quantity,
            3,
        )

        inspection = {
            "inspection_id": inspection_id,
            "inspection_date": inspection_date,
            "inspection_type": inspection_type,
            "reference_id": reference_id,
            "factory_id": factory_id,
            "item_type": (
                "MATERIAL"
                if inspection_type == "Incoming Material"
                else "PRODUCT"
            ),
            "item_id": item_id,
            "inspected_quantity": inspected_quantity,
            "accepted_quantity": accepted_quantity,
            "rejected_quantity": rejected_quantity,
            "unit_of_measure": unit_of_measure,
            "rejection_rate": round(
                rejected_quantity / inspected_quantity,
                6,
            ),
            "inspection_status": (
                "Passed"
                if rejected_quantity == 0
                else "Failed"
                if accepted_quantity == 0
                else "Partially Passed"
            ),
        }

        self.inspections.append(inspection)

        if rejected_quantity > 0:

            defect_profile = (
                INCOMING_DEFECTS
                if inspection_type == "Incoming Material"
                else PRODUCTION_DEFECTS
            )

            # Allocate rejected quantities across defect categories.
            scale = 1 if unit_of_measure == "PCS" else 1000

            allocations = self.rng.multinomial(
                int(round(rejected_quantity * scale)),
                list(defect_profile.values()),
            )

            for category, allocation in zip(
                defect_profile,
                allocations,
            ):

                if allocation == 0:
                    continue

                self.defects.append({
                    "defect_id": (
                        f"DEF{len(self.defects) + 1:08d}"
                    ),
                    "inspection_id": inspection_id,
                    "defect_category": category,
                    "defect_quantity": allocation / scale,
                    "unit_of_measure": unit_of_measure,
                })

        return inspection.copy()

    def inspect_production(
        self,
        inspection_date: date,
        production_order_id: str,
        factory_id: str,
        product_id: str,
        produced_quantity: int,
        rejection_probability: float,
    ) -> dict:
        """Simulate quality outcomes for manufactured garments."""

        if not 0 <= rejection_probability <= 1:
            raise ValueError("Invalid rejection probability.")

        rejected_quantity = int(
            self.rng.binomial(
                produced_quantity,
                rejection_probability,
            )
        )

        return self.record_inspection(
            inspection_date=inspection_date,
            inspection_type="Finished Product",
            reference_id=production_order_id,
            factory_id=factory_id,
            item_id=product_id,
            inspected_quantity=produced_quantity,
            rejected_quantity=rejected_quantity,
            unit_of_measure="PCS",
        )

    def to_dataframes(self) -> dict[str, pd.DataFrame]:

        return {
            "quality_inspections": pd.DataFrame(
                self.inspections
            ),
            "quality_defects": pd.DataFrame(
                self.defects
            ),
        }
