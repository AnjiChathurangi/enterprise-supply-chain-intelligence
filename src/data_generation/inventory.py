"""Central inventory ledger for the ERP transaction simulation."""

from dataclasses import dataclass
from datetime import date
from math import isfinite

import pandas as pd


MOVEMENT_DIRECTIONS = {
    "OPENING_BALANCE": "IN",
    "PURCHASE_RECEIPT": "IN",
    "PRODUCTION_ISSUE": "OUT",
    "PRODUCTION_RECEIPT": "IN",
    "SALES_ISSUE": "OUT",
    "ADJUSTMENT_IN": "IN",
    "ADJUSTMENT_OUT": "OUT",
}


@dataclass
class StockBalance:
    """Current quantity and value of an inventory item."""

    quantity: float = 0.0
    value_lkr: float = 0.0

    @property
    def average_unit_cost(self) -> float:

        if self.quantity <= 0:
            return 0.0

        return self.value_lkr / self.quantity


class InventoryLedger:
    """Maintain inventory balances and movement history."""

    def __init__(self):

        self._balances = {}
        self._movements = []
        self._snapshots = []
        self._last_movement_date = None
        self._last_snapshot_date = None

    def get_quantity(
        self,
        warehouse_id: str,
        item_type: str,
        item_id: str,
    ) -> float:

        key = (warehouse_id, item_type, item_id)

        balance = self._balances.get(key, StockBalance())

        return balance.quantity

    def get_average_cost(
        self,
        warehouse_id: str,
        item_type: str,
        item_id: str,
    ) -> float:

        key = (warehouse_id, item_type, item_id)

        balance = self._balances.get(key, StockBalance())

        return balance.average_unit_cost

    def record_movement(
        self,
        movement_date: date,
        warehouse_id: str,
        item_type: str,
        item_id: str,
        movement_type: str,
        quantity: float,
        reference_type: str,
        reference_id: str,
        unit_cost_lkr: float | None = None,
    ) -> dict:
        """Record a valid stock receipt or stock issue."""

        quantity = round(float(quantity), 6)

        if not isfinite(quantity) or quantity <= 0:
            raise ValueError(
                "Movement quantity must be positive and finite."
            )

        if item_type not in {"MATERIAL", "PRODUCT"}:
            raise ValueError("Invalid inventory item type.")

        if movement_type not in MOVEMENT_DIRECTIONS:
            raise ValueError("Invalid movement type.")

        if (
            self._last_movement_date is not None
            and movement_date < self._last_movement_date
        ):
            raise ValueError(
                "Inventory movements must be chronological."
            )

        if (
            self._last_snapshot_date is not None
            and movement_date <= self._last_snapshot_date
        ):
            raise ValueError(
                "Cannot post movements into a closed snapshot period."
            )

        direction = MOVEMENT_DIRECTIONS[movement_type]

        key = (warehouse_id, item_type, item_id)

        balance = self._balances.get(key, StockBalance())

        opening_quantity = balance.quantity
        opening_value = balance.value_lkr

        if direction == "IN":

            if (
                unit_cost_lkr is None
                or not isfinite(unit_cost_lkr)
                or unit_cost_lkr <= 0
            ):
                raise ValueError(
                    "Stock receipts require a positive unit cost."
                )

            movement_value = round(
                quantity * unit_cost_lkr, 2
            )

            closing_quantity = round(
                opening_quantity + quantity, 6
            )

            closing_value = round(
                opening_value + movement_value, 2
            )

        else:

            if quantity > opening_quantity:
                raise ValueError(
                    f"Insufficient stock for {item_id} "
                    f"in {warehouse_id}. "
                    f"Available: {opening_quantity}, "
                    f"Requested: {quantity}"
                )

            unit_cost_lkr = balance.average_unit_cost

            closing_quantity = round(
                opening_quantity - quantity, 6
            )

            if closing_quantity == 0:

                movement_value = opening_value
                closing_value = 0.0

            else:

                movement_value = min(
                    opening_value,
                    round(quantity * unit_cost_lkr, 2),
                )

                closing_value = round(
                    opening_value - movement_value, 2
                )

        self._balances[key] = StockBalance(
            quantity=closing_quantity,
            value_lkr=closing_value,
        )

        movement = {
            "movement_id": (
                f"MOV{len(self._movements) + 1:08d}"
            ),
            "movement_date": movement_date,
            "warehouse_id": warehouse_id,
            "item_type": item_type,
            "item_id": item_id,
            "movement_type": movement_type,
            "direction": direction,
            "quantity": quantity,
            "unit_cost_lkr": round(unit_cost_lkr, 6),
            "movement_value_lkr": movement_value,
            "opening_quantity": opening_quantity,
            "closing_quantity": closing_quantity,
            "opening_value_lkr": opening_value,
            "closing_value_lkr": closing_value,
            "reference_type": reference_type,
            "reference_id": reference_id,
        }

        self._movements.append(movement)

        self._last_movement_date = movement_date

        return movement.copy()

    def capture_snapshot(
        self,
        snapshot_date: date,
    ) -> None:
        """Capture closing inventory balances for reporting."""

        if (
            self._last_movement_date is not None
            and snapshot_date < self._last_movement_date
        ):
            raise ValueError(
                "Snapshot cannot precede the latest movement."
            )

        if (
            self._last_snapshot_date is not None
            and snapshot_date <= self._last_snapshot_date
        ):
            raise ValueError(
                "Snapshot dates must be strictly increasing."
            )

        for key, balance in sorted(self._balances.items()):

            warehouse_id, item_type, item_id = key

            self._snapshots.append({
                "snapshot_id": (
                    f"SNP{len(self._snapshots) + 1:08d}"
                ),
                "snapshot_date": snapshot_date,
                "warehouse_id": warehouse_id,
                "item_type": item_type,
                "item_id": item_id,
                "stock_quantity": balance.quantity,
                "average_unit_cost_lkr": round(
                    balance.average_unit_cost, 6
                ),
                "inventory_value_lkr": balance.value_lkr,
            })

        self._last_snapshot_date = snapshot_date

    def movements_dataframe(self) -> pd.DataFrame:
        """Return the complete inventory movement history."""

        return pd.DataFrame(self._movements)

    def snapshots_dataframe(self) -> pd.DataFrame:
        """Return historical inventory snapshots."""

        return pd.DataFrame(self._snapshots)
