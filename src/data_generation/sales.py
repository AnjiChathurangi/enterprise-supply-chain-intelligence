"""Generate customer demand and manage sales orders."""

from collections import defaultdict
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.config.settings import (
    RANDOM_SEED,
    START_DATE,
    MONTHLY_SEASONALITY,
)


class SalesEngine:
    """Manage customer demand, sales orders and fulfillment status."""

    def __init__(
        self,
        customers: pd.DataFrame,
        products: pd.DataFrame,
        exchange_rate_lookup: dict,
    ):

        self.rng = np.random.default_rng(RANDOM_SEED + 7)

        self.exchange_rates = exchange_rate_lookup

        self.customers = (
            customers.set_index("customer_id")
            .to_dict("index")
        )

        self.products = (
            products.set_index("product_id")
            .to_dict("index")
        )

        self.customer_ids = customers[
            "customer_id"
        ].tolist()

        self.product_ids = products[
            "product_id"
        ].tolist()

        customer_weights = customers[
            "demand_weight"
        ].to_numpy(dtype=float)

        product_weights = products[
            "demand_weight"
        ].to_numpy(dtype=float)

        self.customer_probabilities = (
            customer_weights / customer_weights.sum()
        )

        self.product_probabilities = (
            product_weights / product_weights.sum()
        )

        self.orders = []
        self.order_items = []

        self.orders_by_id = {}
        self.items_by_id = {}

        self.open_items = {}

    def create_sales_order(
        self,
        order_date: date,
        customer_id: str,
        product_id: str,
        quantity: int,
    ) -> str:
        """Create a sales order and its associated product line."""

        if (
            not np.isfinite(quantity)
            or quantity <= 0
            or not float(quantity).is_integer()
        ):
            raise ValueError(
                "Sales quantity must be a positive integer."
            )

        quantity = int(quantity)

        customer = self.customers[customer_id]
        product = self.products[product_id]

        so_id = f"SO{len(self.orders) + 1:07d}"

        item_id = (
            f"SOI{len(self.order_items) + 1:07d}"
        )

        currency = customer["currency"]

        exchange_rate = self.exchange_rates[
            (order_date, currency)
        ]

        years_elapsed = (
            order_date - START_DATE
        ).days / 365.25

        price_growth = 1.05 ** years_elapsed

        unit_price_lkr = (
            product["standard_selling_price_lkr"]
            * price_growth
        )

        unit_price = round(
            unit_price_lkr / exchange_rate,
            4,
        )

        discount_rate = round(
            float(
                self.rng.choice(
                    [0.00, 0.02, 0.05, 0.08, 0.10],
                    p=[0.35, 0.20, 0.25, 0.15, 0.05],
                )
            ),
            4,
        )

        net_unit_price = round(
            unit_price * (1 - discount_rate),
            4,
        )

        order_amount = round(
            quantity * net_unit_price,
            2,
        )

        order_amount_lkr = round(
            order_amount * exchange_rate,
            2,
        )

        if customer["market_type"] == "Domestic":

            delivery_days = int(
                self.rng.integers(7, 22)
            )

        else:

            delivery_days = int(
                self.rng.integers(21, 46)
            )

        requested_delivery_date = (
            order_date
            + timedelta(days=delivery_days)
        )

        order = {
            "so_id": so_id,
            "customer_id": customer_id,
            "order_date": order_date,
            "requested_delivery_date": (
                requested_delivery_date
            ),
            "currency": currency,
            "exchange_rate": exchange_rate,
            "order_amount": order_amount,
            "order_amount_lkr": order_amount_lkr,
            "payment_terms_days": customer[
                "payment_terms_days"
            ],
            "sales_status": "Open",
        }

        item = {
            "sales_order_item_id": item_id,
            "so_id": so_id,
            "product_id": product_id,
            "ordered_quantity": quantity,
            "dispatched_quantity": 0,
            "delivered_quantity": 0,
            "outstanding_quantity": quantity,
            "unit_of_measure": "PCS",
            "unit_price": unit_price,
            "discount_rate": discount_rate,
            "net_unit_price": net_unit_price,
            "line_amount": order_amount,
            "line_amount_lkr": order_amount_lkr,
            "item_status": "Open",
        }

        self.orders.append(order)
        self.order_items.append(item)

        self.orders_by_id[so_id] = order
        self.items_by_id[item_id] = item

        self.open_items[item_id] = item

        return so_id

    def generate_daily_demand(
        self,
        order_date: date,
        base_daily_orders: float = 18,
    ) -> int:
        """Generate seasonal customer demand."""

        if order_date.weekday() >= 5:
            return 0

        years_elapsed = (
            order_date - START_DATE
        ).days / 365.25

        expected_orders = (
            base_daily_orders
            * MONTHLY_SEASONALITY[order_date.month]
            * 1.08 ** years_elapsed
        )

        order_count = int(
            self.rng.poisson(expected_orders)
        )

        for _ in range(order_count):

            customer_id = str(
                self.rng.choice(
                    self.customer_ids,
                    p=self.customer_probabilities,
                )
            )

            product_id = str(
                self.rng.choice(
                    self.product_ids,
                    p=self.product_probabilities,
                )
            )

            quantity = int(
                np.clip(
                    round(
                        self.rng.lognormal(
                            mean=np.log(250),
                            sigma=0.55,
                        )
                    ),
                    50,
                    1500,
                )
            )

            self.create_sales_order(
                order_date,
                customer_id,
                product_id,
                quantity,
            )

        return order_count

    def get_open_demand(self) -> dict[str, int]:
        """Aggregate unfulfilled demand by product."""

        demand = defaultdict(int)

        for item in self.open_items.values():

            demand[item["product_id"]] += (
                item["outstanding_quantity"]
            )

        return dict(demand)

    def _refresh_status(self, item: dict) -> None:

        ordered = item["ordered_quantity"]
        dispatched = item["dispatched_quantity"]
        delivered = item["delivered_quantity"]

        if delivered == ordered:
            status = "Delivered"
        elif dispatched == ordered:
            status = "Dispatched"
        elif dispatched > 0:
            status = "Partially Dispatched"
        else:
            status = "Open"

        item["item_status"] = status

        self.orders_by_id[
            item["so_id"]
        ]["sales_status"] = status

    def record_dispatch(
        self,
        item_id: str,
        quantity: int,
    ) -> None:
        """Update sales fulfillment after inventory dispatch."""

        item = self.items_by_id[item_id]

        if (
            quantity <= 0
            or not float(quantity).is_integer()
            or quantity > item["outstanding_quantity"]
        ):
            raise ValueError("Invalid dispatch quantity.")

        quantity = int(quantity)

        item["dispatched_quantity"] += quantity

        item["outstanding_quantity"] -= quantity

        if item["outstanding_quantity"] == 0:

            self.open_items.pop(item_id, None)

        self._refresh_status(item)

    def record_delivery(
        self,
        item_id: str,
        quantity: int,
    ) -> None:
        """Update customer delivery completion."""

        item = self.items_by_id[item_id]

        undelivered = (
            item["dispatched_quantity"]
            - item["delivered_quantity"]
        )

        if (
            quantity <= 0
            or not float(quantity).is_integer()
            or quantity > undelivered
        ):
            raise ValueError("Invalid delivered quantity.")

        item["delivered_quantity"] += int(quantity)

        self._refresh_status(item)

    def to_dataframes(self) -> dict[str, pd.DataFrame]:

        return {
            "sales_orders": pd.DataFrame(self.orders),
            "sales_order_items": pd.DataFrame(
                self.order_items
            ),
        }
