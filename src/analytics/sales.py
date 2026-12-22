import numpy as np
import pandas as pd

from src.config.settings import END_DATE


def safe_divide(numerator, denominator):
    """Divide without producing infinite values."""

    return numerator / denominator.replace(0, np.nan)


def build_sales_datasets(tables):
    """Integrate sales, customers, products and logistics."""

    orders = (
        tables["sales_order_items"]
        .merge(
            tables["sales_orders"],
            on="so_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["customers"][
                [
                    "customer_id",
                    "customer_name",
                    "country",
                    "market_type",
                    "customer_segment",
                ]
            ],
            on="customer_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["products"][
                [
                    "product_id",
                    "product_name",
                    "product_category",
                ]
            ],
            on="product_id",
            how="left",
            validate="many_to_one",
        )
    )

    orders["order_month"] = (
        orders["order_date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    orders["in_transit_quantity"] = (
        orders["dispatched_quantity"]
        - orders["delivered_quantity"]
    )

    orders["outstanding_value_lkr"] = (
        orders["outstanding_quantity"]
        * orders["net_unit_price"]
        * orders["exchange_rate"]
    ).round(2)

    invoices = (
        tables["sales_invoices"]
        .merge(
            tables["customers"][
                [
                    "customer_id",
                    "customer_name",
                    "country",
                    "market_type",
                    "customer_segment",
                ]
            ],
            on="customer_id",
            how="left",
            validate="many_to_one",
        )
    )

    invoices["invoice_month"] = (
        invoices["invoice_date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    shipments = (
        tables["shipments"]
        .merge(
            tables["outbound_deliveries"][
                [
                    "obd_id",
                    "so_id",
                    "customer_id",
                    "warehouse_id",
                    "requested_delivery_date",
                ]
            ],
            on="obd_id",
            how="left",
            validate="one_to_one",
        )
    )

    shipments["delivery_lead_time_days"] = (
        shipments["actual_arrival_date"]
        - shipments["shipment_date"]
    ).dt.days

    shipments["delivery_delay_days"] = (
        shipments["actual_arrival_date"]
        - shipments["expected_arrival_date"]
    ).dt.days.clip(lower=0)

    shipments["is_delivered"] = (
        shipments["actual_arrival_date"].notna()
    )

    shipments["is_on_time"] = (
        shipments["is_delivered"]
        & (
            shipments["actual_arrival_date"]
            <= shipments["expected_arrival_date"]
        )
    )

    shipments["customer_delivery_on_time"] = (
        shipments["is_delivered"]
        & (
            shipments["actual_arrival_date"]
            <= shipments["requested_delivery_date"]
        )
    )

    delivery_items = (
        tables["outbound_delivery_items"]
        .merge(
            shipments[
                [
                    "obd_id",
                    "so_id",
                    "actual_arrival_date",
                    "requested_delivery_date",
                    "transport_mode",
                    "freight_cost_lkr",
                ]
            ],
            on="obd_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["sales_invoices"][
                [
                    "obd_id",
                    "invoice_date",
                    "invoiced_quantity",
                    "revenue_lkr",
                    "gross_profit_lkr",
                ]
            ],
            on="obd_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["products"][
                [
                    "product_id",
                    "product_name",
                    "product_category",
                ]
            ],
            on="product_id",
            how="left",
            validate="many_to_one",
        )
    )

    # The simulated ERP has one product per outbound delivery.
    if delivery_items["obd_id"].duplicated().any():
        raise ValueError(
            "Product-level invoice allocation is required "
            "for multi-item outbound deliveries."
        )

    delivery_items["on_time_delivered_quantity"] = (
        np.where(
            delivery_items["actual_arrival_date"].notna()
            & (
                delivery_items["actual_arrival_date"]
                <= delivery_items["requested_delivery_date"]
            ),
            delivery_items["dispatched_quantity"],
            0,
        )
    )

    return orders, invoices, shipments, delivery_items


def calculate_order_fulfillment(
    orders,
    delivery_items,
    as_of_date=END_DATE,
):
    """Calculate order-level fulfillment and OTIF."""

    as_of_date = pd.Timestamp(as_of_date)

    fulfillment = (
        orders.groupby(
            [
                "so_id",
                "customer_id",
                "customer_name",
                "market_type",
                "order_date",
                "requested_delivery_date",
            ],
            dropna=False,
        )
        .agg(
            ordered_quantity=(
                "ordered_quantity", "sum"
            ),
            dispatched_quantity=(
                "dispatched_quantity", "sum"
            ),
            delivered_quantity=(
                "delivered_quantity", "sum"
            ),
            outstanding_quantity=(
                "outstanding_quantity", "sum"
            ),
            outstanding_value_lkr=(
                "outstanding_value_lkr", "sum"
            ),
            order_value_lkr=(
                "line_amount_lkr", "sum"
            ),
        )
        .reset_index()
    )

    on_time = (
        delivery_items.groupby("so_id")[
            "on_time_delivered_quantity"
        ]
        .sum()
        .reset_index()
    )

    fulfillment = fulfillment.merge(
        on_time,
        on="so_id",
        how="left",
        validate="one_to_one",
    )

    fulfillment["on_time_delivered_quantity"] = (
        fulfillment["on_time_delivered_quantity"]
        .fillna(0)
    )

    fulfillment["dispatch_fulfillment_pct"] = (
        safe_divide(
            fulfillment["dispatched_quantity"],
            fulfillment["ordered_quantity"],
        ) * 100
    )

    fulfillment["delivery_fulfillment_pct"] = (
        safe_divide(
            fulfillment["delivered_quantity"],
            fulfillment["ordered_quantity"],
        ) * 100
    )

    fulfillment["is_due"] = (
        fulfillment["requested_delivery_date"]
        <= as_of_date
    )

    fulfillment["is_fully_delivered"] = (
        fulfillment["delivered_quantity"]
        >= fulfillment["ordered_quantity"]
    )

    fulfillment["otif_status"] = np.select(
        [
            ~fulfillment["is_due"],
            (
                fulfillment["on_time_delivered_quantity"]
                >= fulfillment["ordered_quantity"]
            ),
        ],
        [
            "Not Yet Due",
            "Pass",
        ],
        default="Fail",
    )

    fulfillment["overdue_quantity"] = np.where(
        fulfillment["is_due"],
        (
            fulfillment["ordered_quantity"]
            - fulfillment["delivered_quantity"]
        ).clip(lower=0),
        0,
    )

    return fulfillment


def calculate_sales_kpis(
    orders,
    invoices,
    shipments,
    fulfillment,
):
    """Calculate overall sales and logistics KPIs."""

    revenue = invoices["revenue_lkr"].sum()
    cogs = invoices["cogs_lkr"].sum()
    gross_profit = invoices["gross_profit_lkr"].sum()
    freight = shipments["freight_cost_lkr"].sum()

    ordered = orders["ordered_quantity"].sum()
    dispatched = orders["dispatched_quantity"].sum()
    delivered = orders["delivered_quantity"].sum()

    completed = shipments.loc[
        shipments["is_delivered"]
    ]

    due_orders = fulfillment.loc[
        fulfillment["is_due"]
    ]

    order_count = orders["so_id"].nunique()

    return {
        "sales_orders": order_count,
        "ordering_customers": orders[
            "customer_id"
        ].nunique(),
        "invoiced_customers": invoices[
            "customer_id"
        ].nunique(),
        "sales_invoices": len(invoices),
        "order_value_lkr": orders[
            "line_amount_lkr"
        ].sum(),
        "revenue_lkr": revenue,
        "cogs_lkr": cogs,
        "gross_profit_lkr": gross_profit,
        "gross_margin_pct": (
            gross_profit / revenue * 100
            if revenue else np.nan
        ),
        "average_order_value_lkr": (
            orders["line_amount_lkr"].sum()
            / order_count
            if order_count else np.nan
        ),
        "ordered_quantity": ordered,
        "dispatched_quantity": dispatched,
        "delivered_quantity": delivered,
        "outstanding_quantity": orders[
            "outstanding_quantity"
        ].sum(),
        "outstanding_value_lkr": orders[
            "outstanding_value_lkr"
        ].sum(),
        "in_transit_quantity": dispatched - delivered,
        "dispatch_fulfillment_pct": (
            dispatched / ordered * 100
            if ordered else np.nan
        ),
        "delivery_fulfillment_pct": (
            delivered / ordered * 100
            if ordered else np.nan
        ),
        "overdue_quantity": fulfillment[
            "overdue_quantity"
        ].sum(),
        "eligible_otif_orders": len(due_orders),
        "otif_passed_orders": (
            due_orders["otif_status"] == "Pass"
        ).sum(),
        "otif_pct": (
            due_orders["otif_status"].eq("Pass").mean()
            * 100
        ),
        "total_shipments": len(shipments),
        "completed_shipments": len(completed),
        "shipment_on_time_pct": (
            completed["is_on_time"].mean() * 100
        ),
        "average_delivery_lead_time_days": (
            completed["delivery_lead_time_days"].mean()
        ),
        "freight_cost_lkr": freight,
        "freight_cost_ratio_pct": (
            freight / revenue * 100
            if revenue else np.nan
        ),
        "profit_after_freight_lkr": (
            gross_profit - freight
        ),
    }


def calculate_sales_performance(
    invoices,
    group_columns,
):
    """Aggregate revenue and profitability."""

    result = (
        invoices.groupby(
            group_columns,
            dropna=False,
        )
        .agg(
            invoice_count=("invoice_id", "count"),
            customer_count=("customer_id", "nunique"),
            invoiced_quantity=(
                "invoiced_quantity", "sum"
            ),
            revenue_lkr=("revenue_lkr", "sum"),
            cogs_lkr=("cogs_lkr", "sum"),
            gross_profit_lkr=(
                "gross_profit_lkr", "sum"
            ),
        )
        .reset_index()
    )

    result["gross_margin_pct"] = (
        safe_divide(
            result["gross_profit_lkr"],
            result["revenue_lkr"],
        ) * 100
    )

    return result


def calculate_product_performance(
    orders,
    delivery_items,
):
    """Compare product demand and realized sales."""

    demand = (
        orders.groupby(
            [
                "product_id",
                "product_name",
                "product_category",
            ],
            dropna=False,
        )
        .agg(
            ordered_quantity=(
                "ordered_quantity", "sum"
            ),
            dispatched_quantity=(
                "dispatched_quantity", "sum"
            ),
            delivered_quantity=(
                "delivered_quantity", "sum"
            ),
            outstanding_quantity=(
                "outstanding_quantity", "sum"
            ),
            outstanding_value_lkr=(
                "outstanding_value_lkr", "sum"
            ),
        )
        .reset_index()
    )

    financials = (
        delivery_items.groupby("product_id")
        .agg(
            revenue_lkr=("revenue_lkr", "sum"),
            cogs_lkr=("cogs_lkr", "sum"),
            gross_profit_lkr=(
                "gross_profit_lkr", "sum"
            ),
            freight_cost_lkr=(
                "freight_cost_lkr", "sum"
            ),
        )
        .reset_index()
    )

    result = demand.merge(
        financials,
        on="product_id",
        how="left",
        validate="one_to_one",
    )

    financial_columns = [
        "revenue_lkr",
        "cogs_lkr",
        "gross_profit_lkr",
        "freight_cost_lkr",
    ]

    result[financial_columns] = (
        result[financial_columns].fillna(0)
    )

    result["dispatch_fulfillment_pct"] = (
        safe_divide(
            result["dispatched_quantity"],
            result["ordered_quantity"],
        ) * 100
    )

    result["gross_margin_pct"] = (
        safe_divide(
            result["gross_profit_lkr"],
            result["revenue_lkr"],
        ) * 100
    )

    result["profit_after_freight_lkr"] = (
        result["gross_profit_lkr"]
        - result["freight_cost_lkr"]
    )

    return result.sort_values(
        "revenue_lkr",
        ascending=False,
    ).reset_index(drop=True)


def calculate_customer_performance(
    invoices,
    shipments,
):
    """Calculate customer profitability after freight."""

    result = calculate_sales_performance(
        invoices,
        [
            "customer_id",
            "customer_name",
            "country",
            "market_type",
            "customer_segment",
        ],
    )

    freight = (
        shipments.groupby("customer_id")[
            "freight_cost_lkr"
        ]
        .sum()
        .reset_index()
    )

    result = result.merge(
        freight,
        on="customer_id",
        how="left",
        validate="one_to_one",
    )

    result["freight_cost_lkr"] = (
        result["freight_cost_lkr"].fillna(0)
    )

    result["profit_after_freight_lkr"] = (
        result["gross_profit_lkr"]
        - result["freight_cost_lkr"]
    )

    result["profit_after_freight_margin_pct"] = (
        safe_divide(
            result["profit_after_freight_lkr"],
            result["revenue_lkr"],
        ) * 100
    )

    return result.sort_values(
        "revenue_lkr",
        ascending=False,
    ).reset_index(drop=True)


def calculate_rfm(
    invoices,
    customers,
    as_of_date=END_DATE,
):
    """Segment customers using trailing 12-month RFM."""

    as_of_date = pd.Timestamp(as_of_date)

    start_date = (
        as_of_date
        - pd.DateOffset(years=1)
        + pd.Timedelta(days=1)
    )

    recent = invoices.loc[
        invoices["invoice_date"].between(
            start_date,
            as_of_date,
        )
    ]

    rfm = (
        recent.groupby("customer_id")
        .agg(
            last_purchase_date=(
                "invoice_date", "max"
            ),
            frequency=("so_id", "nunique"),
            monetary_lkr=("revenue_lkr", "sum"),
        )
        .reset_index()
    )

    rfm["recency_days"] = (
        as_of_date - rfm["last_purchase_date"]
    ).dt.days

    for column, score, ascending in [
        ("recency_days", "r_score", False),
        ("frequency", "f_score", True),
        ("monetary_lkr", "m_score", True),
    ]:

        percentile = rfm[column].rank(
            method="average",
            ascending=ascending,
            pct=True,
        )

        rfm[score] = (
            np.ceil(percentile * 5)
            .clip(1, 5)
            .astype(int)
        )

    rfm["rfm_score"] = (
        rfm["r_score"].astype(str)
        + rfm["f_score"].astype(str)
        + rfm["m_score"].astype(str)
    )

    rfm["rfm_segment"] = np.select(
        [
            (
                (rfm["r_score"] >= 4)
                & (rfm["f_score"] >= 4)
                & (rfm["m_score"] >= 4)
            ),
            (
                (rfm["r_score"] <= 2)
                & (
                    (rfm["f_score"] >= 4)
                    | (rfm["m_score"] >= 4)
                )
            ),
            (
                (rfm["r_score"] >= 4)
                & (rfm["f_score"] <= 2)
            ),
            (
                (rfm["f_score"] >= 4)
                & (rfm["r_score"] >= 3)
            ),
            rfm["r_score"] <= 2,
        ],
        [
            "Champions",
            "At Risk",
            "Promising",
            "Loyal",
            "Low Engagement",
        ],
        default="Regular",
    )

    result = customers[
        [
            "customer_id",
            "customer_name",
            "country",
            "market_type",
        ]
    ].merge(
        rfm,
        on="customer_id",
        how="left",
        validate="one_to_one",
    )

    result["rfm_segment"] = (
        result["rfm_segment"]
        .fillna("No Recent Purchases")
    )

    result["frequency"] = (
        result["frequency"].fillna(0).astype(int)
    )

    result["monetary_lkr"] = (
        result["monetary_lkr"].fillna(0)
    )

    result["analysis_date"] = as_of_date

    return result


def calculate_logistics_performance(
    shipments,
    group_columns,
):
    """Analyze delivery performance and freight."""

    result = (
        shipments.groupby(
            group_columns,
            dropna=False,
        )
        .agg(
            total_shipments=(
                "shipment_id", "count"
            ),
            completed_shipments=(
                "is_delivered", "sum"
            ),
            on_time_shipments=(
                "is_on_time", "sum"
            ),
            average_lead_time_days=(
                "delivery_lead_time_days", "mean"
            ),
            average_delay_days=(
                "delivery_delay_days", "mean"
            ),
            freight_cost_lkr=(
                "freight_cost_lkr", "sum"
            ),
        )
        .reset_index()
    )

    result["shipment_on_time_pct"] = (
        safe_divide(
            result["on_time_shipments"],
            result["completed_shipments"],
        ) * 100
    )

    result["average_freight_per_shipment_lkr"] = (
        safe_divide(
            result["freight_cost_lkr"],
            result["total_shipments"],
        )
    )

    return result