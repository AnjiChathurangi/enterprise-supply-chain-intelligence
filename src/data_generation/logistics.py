"""Manage outbound deliveries, shipments and sales invoices."""

from collections import defaultdict
from datetime import date, timedelta
from math import floor

import numpy as np
import pandas as pd

from src.config.settings import RANDOM_SEED

from src.data_generation.inventory import InventoryLedger
from src.data_generation.sales import SalesEngine


TRANSPORT_PROFILES = {
    "Road": (1, 3, 15, 35),
    "Air": (3, 7, 150, 300),
    "Sea": (10, 25, 35, 80),
}


class LogisticsEngine:
    """Coordinate finished goods dispatch and customer delivery."""

    def __init__(
        self,
        sales: SalesEngine,
        inventory: InventoryLedger,
        warehouses: pd.DataFrame,
    ):

        self.rng = np.random.default_rng(RANDOM_SEED + 8)

        self.sales = sales
        self.inventory = inventory

        self.finished_warehouses = sorted(
            warehouses.loc[
                warehouses["warehouse_type"]
                == "Finished Goods",
                "warehouse_id",
            ].tolist()
        )

        self.outbound_deliveries = []
        self.outbound_delivery_items = []
        self.shipments = []
        self.invoices = []

        self.pending_shipments = defaultdict(list)

    def _select_transport_mode(
        self,
        customer: dict,
    ) -> str:

        if customer["market_type"] == "Domestic":
            return "Road"

        return str(
            self.rng.choice(
                ["Air", "Sea"],
                p=[0.25, 0.75],
            )
        )

    def dispatch_order(
        self,
        dispatch_date: date,
        item_id: str,
        warehouse_id: str,
        quantity: int,
    ) -> str:
        """Dispatch available finished goods and create an invoice."""

        item = self.sales.items_by_id[item_id]

        order = self.sales.orders_by_id[
            item["so_id"]
        ]

        customer = self.sales.customers[
            order["customer_id"]
        ]

        if warehouse_id not in self.finished_warehouses:
            raise ValueError("Invalid finished goods warehouse.")

        if dispatch_date < order["order_date"]:
            raise ValueError("Dispatch cannot precede order date.")

        if (
            quantity <= 0
            or not float(quantity).is_integer()
            or quantity > item["outstanding_quantity"]
        ):
            raise ValueError("Invalid dispatch quantity.")

        quantity = int(quantity)

        available = self.inventory.get_quantity(
            warehouse_id,
            "PRODUCT",
            item["product_id"],
        )

        if quantity > available:
            raise ValueError("Insufficient finished goods stock.")

        obd_id = (
            f"OBD{len(self.outbound_deliveries) + 1:07d}"
        )

        obd_item_id = (
            f"OBI{len(self.outbound_delivery_items) + 1:07d}"
        )

        shipment_id = (
            f"SHP{len(self.shipments) + 1:07d}"
        )

        invoice_id = (
            f"INV{len(self.invoices) + 1:07d}"
        )

        exchange_rate = self.sales.exchange_rates[
            (dispatch_date, order["currency"])
        ]

        movement = self.inventory.record_movement(
            movement_date=dispatch_date,
            warehouse_id=warehouse_id,
            item_type="PRODUCT",
            item_id=item["product_id"],
            movement_type="SALES_ISSUE",
            quantity=quantity,
            reference_type="OUTBOUND_DELIVERY_ITEM",
            reference_id=obd_item_id,
        )

        cogs_lkr = movement["movement_value_lkr"]

        transport_mode = self._select_transport_mode(
            customer
        )

        min_days, max_days, min_cost, max_cost = (
            TRANSPORT_PROFILES[transport_mode]
        )

        transit_days = int(
            self.rng.integers(min_days, max_days + 1)
        )

        expected_arrival_date = (
            dispatch_date
            + timedelta(days=transit_days)
        )

        delay_days = (
            int(self.rng.integers(1, 11))
            if self.rng.random() < 0.18
            else 0
        )

        actual_arrival_date = (
            expected_arrival_date
            + timedelta(days=delay_days)
        )

        freight_cost_lkr = round(
            quantity * self.rng.uniform(
                min_cost,
                max_cost,
            ),
            2,
        )

        invoice_amount = round(
            quantity * item["net_unit_price"],
            2,
        )

        revenue_lkr = round(
            invoice_amount * exchange_rate,
            2,
        )

        gross_profit_lkr = round(
            revenue_lkr - cogs_lkr,
            2,
        )

        outbound_delivery = {
            "obd_id": obd_id,
            "so_id": order["so_id"],
            "customer_id": order["customer_id"],
            "warehouse_id": warehouse_id,
            "dispatch_date": dispatch_date,
            "requested_delivery_date": order[
                "requested_delivery_date"
            ],
            "delivery_status": "In Transit",
        }

        self.outbound_deliveries.append(
            outbound_delivery
        )

        self.outbound_delivery_items.append({
            "obd_item_id": obd_item_id,
            "obd_id": obd_id,
            "sales_order_item_id": item_id,
            "product_id": item["product_id"],
            "dispatched_quantity": quantity,
            "unit_of_measure": "PCS",
            "unit_cost_lkr": movement["unit_cost_lkr"],
            "cogs_lkr": cogs_lkr,
        })

        shipment = {
            "shipment_id": shipment_id,
            "obd_id": obd_id,
            "transport_mode": transport_mode,
            "destination_country": customer["country"],
            "shipment_date": dispatch_date,
            "expected_arrival_date": expected_arrival_date,
            "actual_arrival_date": None,
            "freight_cost_lkr": freight_cost_lkr,
            "shipment_status": "In Transit",
        }

        self.shipments.append(shipment)

        self.invoices.append({
            "invoice_id": invoice_id,
            "obd_id": obd_id,
            "so_id": order["so_id"],
            "customer_id": order["customer_id"],
            "invoice_date": dispatch_date,
            "payment_due_date": (
                dispatch_date
                + timedelta(
                    days=int(order["payment_terms_days"])
                )
            ),
            "currency": order["currency"],
            "exchange_rate": exchange_rate,
            "invoiced_quantity": quantity,
            "invoice_amount": invoice_amount,
            "revenue_lkr": revenue_lkr,
            "cogs_lkr": cogs_lkr,
            "gross_profit_lkr": gross_profit_lkr,
            "invoice_status": "Issued",
        })

        self.pending_shipments[
            actual_arrival_date
        ].append({
            "shipment": shipment,
            "outbound_delivery": outbound_delivery,
            "item_id": item_id,
            "quantity": quantity,
        })

        self.sales.record_dispatch(
            item_id,
            quantity,
        )

        return obd_id

    def fulfill_open_orders(
        self,
        dispatch_date: date,
    ) -> int:
        """Fulfill available demand in requested-date priority."""

        open_items = sorted(
            self.sales.open_items.values(),
            key=lambda item: (
                self.sales.orders_by_id[
                    item["so_id"]
                ]["requested_delivery_date"],
                self.sales.orders_by_id[
                    item["so_id"]
                ]["order_date"],
                item["sales_order_item_id"],
            ),
        )

        dispatch_count = 0

        for item in open_items:

            order = self.sales.orders_by_id[
                item["so_id"]
            ]

            if order["order_date"] > dispatch_date:
                continue

            for warehouse_id in self.finished_warehouses:

                outstanding = item["outstanding_quantity"]

                if outstanding == 0:
                    break

                available = floor(
                    self.inventory.get_quantity(
                        warehouse_id,
                        "PRODUCT",
                        item["product_id"],
                    )
                )

                quantity = min(
                    available,
                    outstanding,
                )

                if quantity <= 0:
                    continue

                self.dispatch_order(
                    dispatch_date,
                    item["sales_order_item_id"],
                    warehouse_id,
                    quantity,
                )

                dispatch_count += 1

        return dispatch_count

    def process_deliveries(
        self,
        delivery_date: date,
    ) -> int:
        """Complete shipments arriving on the current date."""

        deliveries = self.pending_shipments.pop(
            delivery_date,
            [],
        )

        for delivery in deliveries:

            shipment = delivery["shipment"]

            shipment["actual_arrival_date"] = delivery_date

            shipment["shipment_status"] = "Delivered"

            delivery["outbound_delivery"][
                "delivery_status"
            ] = "Delivered"

            self.sales.record_delivery(
                delivery["item_id"],
                delivery["quantity"],
            )

        return len(deliveries)

    def to_dataframes(self) -> dict[str, pd.DataFrame]:

        return {
            "outbound_deliveries": pd.DataFrame(
                self.outbound_deliveries
            ),
            "outbound_delivery_items": pd.DataFrame(
                self.outbound_delivery_items
            ),
            "shipments": pd.DataFrame(self.shipments),
            "sales_invoices": pd.DataFrame(self.invoices),
        }
