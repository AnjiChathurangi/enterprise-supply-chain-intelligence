"""Simulate procurement and inbound material receipts."""

from collections import defaultdict
from datetime import date, timedelta
from math import ceil

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED, START_DATE

from src.data_generation.inventory import InventoryLedger


class ProcurementEngine:
    """Manage purchasing requests, orders and material receipts."""

    def __init__(
        self,
        suppliers: pd.DataFrame,
        materials: pd.DataFrame,
        supplier_materials: pd.DataFrame,
        exchange_rate_lookup: dict,
        inventory: InventoryLedger,
    ):

        self.rng = np.random.default_rng(RANDOM_SEED + 4)

        self.inventory = inventory
        self.exchange_rates = exchange_rate_lookup

        self.suppliers = (
            suppliers.set_index("supplier_id")
            .to_dict("index")
        )

        self.materials = (
            materials.set_index("material_id")
            .to_dict("index")
        )

        self.sourcing = {
            material_id: group.to_dict("records")
            for material_id, group
            in supplier_materials.groupby("material_id")
        }

        self.requisitions = []
        self.purchase_orders = []
        self.purchase_order_items = []
        self.inbound_deliveries = []
        self.goods_receipts = []
        self.goods_receipt_items = []

        self.pending_deliveries = defaultdict(list)

        self.open_quantities = defaultdict(float)

    def _round_quantity(
        self,
        material_id: str,
        quantity: float,
    ) -> float:
        """Apply material-specific quantity precision."""

        unit = self.materials[material_id]["unit_of_measure"]

        if unit == "PCS":
            return int(ceil(quantity))

        return round(float(quantity), 3)

    def _select_supplier(
        self,
        material_id: str,
    ) -> dict:
        """Prefer the approved supplier while allowing alternatives."""

        candidates = self.sourcing[material_id]

        preferred = [
            item for item in candidates
            if item["is_preferred_supplier"]
        ]

        alternatives = [
            item for item in candidates
            if not item["is_preferred_supplier"]
        ]

        if self.rng.random() < 0.80 or not alternatives:
            return preferred[0]

        return alternatives[
            int(self.rng.integers(len(alternatives)))
        ]

    def get_open_quantity(
        self,
        warehouse_id: str,
        material_id: str,
    ) -> float:
        """Return ordered quantities that have not yet arrived."""

        return self.open_quantities[
            (warehouse_id, material_id)
        ]

    def create_purchase_order(
        self,
        order_date: date,
        warehouse_id: str,
        material_id: str,
        required_quantity: float,
    ) -> str:
        """Create a requisition, purchase order and delivery schedule."""

        if (
            not np.isfinite(required_quantity)
            or required_quantity <= 0
        ):
            raise ValueError(
                "Required quantity must be positive and finite."
            )

        sourcing = self._select_supplier(material_id)

        supplier_id = sourcing["supplier_id"]
        supplier = self.suppliers[supplier_id]

        requested_quantity = self._round_quantity(
            material_id,
            required_quantity,
        )

        order_quantity = self._round_quantity(
            material_id,
            max(
                requested_quantity,
                sourcing["minimum_order_quantity"],
            ),
        )

        pr_id = f"PR{len(self.requisitions) + 1:07d}"
        po_id = f"PO{len(self.purchase_orders) + 1:07d}"
        po_item_id = (
            f"POI{len(self.purchase_order_items) + 1:07d}"
        )

        currency = sourcing["currency"]

        exchange_rate = self.exchange_rates[
            (order_date, currency)
        ]

        years_elapsed = (
            order_date - START_DATE
        ).days / 365.25

        inflation_factor = 1.06 ** years_elapsed

        unit_price = round(
            sourcing["unit_price"]
            * inflation_factor
            * float(self.rng.uniform(0.97, 1.05)),
            6,
        )

        unit_price_lkr = round(
            unit_price * exchange_rate,
            6,
        )

        order_amount = round(
            order_quantity * unit_price,
            2,
        )

        order_amount_lkr = round(
            order_amount * exchange_rate,
            2,
        )

        expected_delivery_date = (
            order_date
            + timedelta(days=int(sourcing["lead_time_days"]))
        )

        self.requisitions.append({
            "pr_id": pr_id,
            "request_date": order_date,
            "warehouse_id": warehouse_id,
            "material_id": material_id,
            "requested_quantity": requested_quantity,
            "required_date": expected_delivery_date,
            "request_reason": "Material Replenishment",
            "pr_status": "Converted to PO",
        })

        purchase_order = {
            "po_id": po_id,
            "supplier_id": supplier_id,
            "warehouse_id": warehouse_id,
            "order_date": order_date,
            "expected_delivery_date": expected_delivery_date,
            "currency": currency,
            "exchange_rate": exchange_rate,
            "order_amount": order_amount,
            "order_amount_lkr": order_amount_lkr,
            "payment_terms_days": supplier[
                "payment_terms_days"
            ],
            "po_status": "Open",
        }

        self.purchase_orders.append(purchase_order)

        purchase_item = {
            "po_item_id": po_item_id,
            "po_id": po_id,
            "pr_id": pr_id,
            "material_id": material_id,
            "ordered_quantity": order_quantity,
            "received_quantity": 0.0,
            "accepted_quantity": 0.0,
            "rejected_quantity": 0.0,
            "outstanding_quantity": order_quantity,
            "unit_of_measure": self.materials[
                material_id
            ]["unit_of_measure"],
            "unit_price": unit_price,
            "unit_price_lkr": unit_price_lkr,
            "line_amount": order_amount,
            "line_amount_lkr": order_amount_lkr,
            "item_status": "Open",
        }

        self.purchase_order_items.append(purchase_item)

        stock_key = (warehouse_id, material_id)

        self.open_quantities[stock_key] = round(
            self.open_quantities[stock_key] + order_quantity,
            3,
        )

        # Simulate supplier delivery reliability.
        is_on_time = (
            self.rng.random()
            < supplier["delivery_reliability"]
        )

        if is_on_time:
            delay_days = int(self.rng.integers(-2, 1))
        else:
            delay_days = int(self.rng.integers(1, 16))

        actual_receipt_date = max(
            order_date + timedelta(days=1),
            expected_delivery_date
            + timedelta(days=delay_days),
        )

        # Approximately 20% of eligible orders are split.
        if order_quantity >= 10 and self.rng.random() < 0.20:

            first_quantity = self._round_quantity(
                material_id,
                order_quantity
                * float(self.rng.uniform(0.40, 0.75)),
            )

            remaining_quantity = round(
                order_quantity - first_quantity,
                3,
            )

            delivery_schedule = [
                (actual_receipt_date, first_quantity),
                (
                    actual_receipt_date
                    + timedelta(
                        days=int(self.rng.integers(3, 11))
                    ),
                    remaining_quantity,
                ),
            ]

        else:

            delivery_schedule = [
                (actual_receipt_date, order_quantity)
            ]

        for receipt_date, quantity in delivery_schedule:

            if quantity <= 0:
                continue

            self.pending_deliveries[receipt_date].append({
                "purchase_order": purchase_order,
                "purchase_item": purchase_item,
                "quantity": quantity,
            })

        return po_id

    def process_receipts(
        self,
        receipt_date: date,
    ) -> int:
        """Process deliveries scheduled for the current date."""

        deliveries = self.pending_deliveries.pop(
            receipt_date,
            [],
        )

        for delivery in deliveries:

            order = delivery["purchase_order"]
            item = delivery["purchase_item"]

            material_id = item["material_id"]
            warehouse_id = order["warehouse_id"]

            supplier = self.suppliers[
                order["supplier_id"]
            ]

            received_quantity = delivery["quantity"]

            rejection_rate = float(
                np.clip(
                    supplier["baseline_rejection_rate"]
                    * self.rng.uniform(0.50, 1.50),
                    0,
                    0.20,
                )
            )

            if item["unit_of_measure"] == "PCS":

                rejected_quantity = int(
                    self.rng.binomial(
                        int(received_quantity),
                        rejection_rate,
                    )
                )

            else:

                rejected_quantity = round(
                    received_quantity * rejection_rate,
                    3,
                )

            accepted_quantity = round(
                received_quantity - rejected_quantity,
                3,
            )

            ibd_id = (
                f"IBD{len(self.inbound_deliveries) + 1:07d}"
            )

            grn_id = (
                f"GRN{len(self.goods_receipts) + 1:07d}"
            )

            grn_item_id = (
                f"GRI{len(self.goods_receipt_items) + 1:07d}"
            )

            transit_days = (
                int(self.rng.integers(1, 4))
                if supplier["supplier_type"] == "Domestic"
                else int(self.rng.integers(5, 16))
            )

            dispatch_date = max(
                order["order_date"],
                receipt_date
                - timedelta(days=transit_days),
            )

            self.inbound_deliveries.append({
                "ibd_id": ibd_id,
                "po_id": order["po_id"],
                "supplier_id": order["supplier_id"],
                "warehouse_id": warehouse_id,
                "dispatch_date": dispatch_date,
                "expected_delivery_date": order[
                    "expected_delivery_date"
                ],
                "actual_delivery_date": receipt_date,
                "delivery_status": "Delivered",
            })

            self.goods_receipts.append({
                "grn_id": grn_id,
                "ibd_id": ibd_id,
                "warehouse_id": warehouse_id,
                "receipt_date": receipt_date,
                "receipt_status": (
                    "Accepted"
                    if rejected_quantity == 0
                    else "Rejected"
                    if accepted_quantity == 0
                    else "Partially Accepted"
                ),
            })

            self.goods_receipt_items.append({
                "grn_item_id": grn_item_id,
                "grn_id": grn_id,
                "po_item_id": item["po_item_id"],
                "material_id": material_id,
                "received_quantity": received_quantity,
                "accepted_quantity": accepted_quantity,
                "rejected_quantity": rejected_quantity,
                "unit_of_measure": item["unit_of_measure"],
                "unit_cost_lkr": item["unit_price_lkr"],
                "received_value_lkr": round(
                    received_quantity * item["unit_price_lkr"],
                    2,
                ),
                "accepted_value_lkr": round(
                    accepted_quantity * item["unit_price_lkr"],
                    2,
                ),
            })

            # Only accepted materials enter usable inventory.
            if accepted_quantity > 0:

                self.inventory.record_movement(
                    movement_date=receipt_date,
                    warehouse_id=warehouse_id,
                    item_type="MATERIAL",
                    item_id=material_id,
                    movement_type="PURCHASE_RECEIPT",
                    quantity=accepted_quantity,
                    reference_type="GRN_ITEM",
                    reference_id=grn_item_id,
                    unit_cost_lkr=item["unit_price_lkr"],
                )

            # Update cumulative purchase order quantities.
            for column, quantity in [
                ("received_quantity", received_quantity),
                ("accepted_quantity", accepted_quantity),
                ("rejected_quantity", rejected_quantity),
            ]:

                item[column] = round(
                    item[column] + quantity,
                    3,
                )

            item["outstanding_quantity"] = max(
                0,
                round(
                    item["ordered_quantity"]
                    - item["received_quantity"],
                    3,
                ),
            )

            status = (
                "Completed"
                if item["outstanding_quantity"] == 0
                else "Partially Received"
            )

            item["item_status"] = status
            order["po_status"] = status

            stock_key = (warehouse_id, material_id)

            self.open_quantities[stock_key] = max(
                0,
                round(
                    self.open_quantities[stock_key]
                    - received_quantity,
                    3,
                ),
            )

        return len(deliveries)

    def to_dataframes(self) -> dict[str, pd.DataFrame]:
        """Return all procurement transaction tables."""

        return {
            "purchase_requisitions": pd.DataFrame(
                self.requisitions
            ),
            "purchase_orders": pd.DataFrame(
                self.purchase_orders
            ),
            "purchase_order_items": pd.DataFrame(
                self.purchase_order_items
            ),
            "inbound_deliveries": pd.DataFrame(
                self.inbound_deliveries
            ),
            "goods_receipts": pd.DataFrame(
                self.goods_receipts
            ),
            "goods_receipt_items": pd.DataFrame(
                self.goods_receipt_items
            ),
        }
