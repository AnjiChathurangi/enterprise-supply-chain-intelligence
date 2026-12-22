"""Procurement and supplier performance analytics."""

import numpy as np
import pandas as pd


def build_procurement_datasets(tables):
    """Build analytical datasets at appropriate business grains."""

    orders = tables["purchase_orders"].merge(
        tables["suppliers"][
            [
                "supplier_id",
                "supplier_name",
                "supplier_type",
                "country",
            ]
        ],
        on="supplier_id",
        how="left",
        validate="many_to_one",
    )

    items = tables["purchase_order_items"].merge(
        orders[
            [
                "po_id",
                "supplier_id",
                "supplier_name",
                "order_date",
                "expected_delivery_date",
                "warehouse_id",
            ]
        ],
        on="po_id",
        how="left",
        validate="many_to_one",
    ).merge(
        tables["materials"][
            [
                "material_id",
                "material_name",
                "material_category",
            ]
        ],
        on="material_id",
        how="left",
        validate="many_to_one",
    )

    items["outstanding_value_lkr"] = (
        items["outstanding_quantity"]
        * items["unit_price_lkr"]
    ).round(2)

    items["fully_received"] = (
        items["outstanding_quantity"] <= 0.000001
    )

    deliveries = tables["inbound_deliveries"].merge(
        orders[
            [
                "po_id",
                "order_date",
                "supplier_name",
            ]
        ],
        on="po_id",
        how="left",
        validate="many_to_one",
    )

    deliveries["actual_lead_time_days"] = (
        deliveries["actual_delivery_date"]
        - deliveries["order_date"]
    ).dt.days

    deliveries["delay_days"] = (
        deliveries["actual_delivery_date"]
        - deliveries["expected_delivery_date"]
    ).dt.days.clip(lower=0)

    deliveries["on_time"] = (
        deliveries["actual_delivery_date"]
        <= deliveries["expected_delivery_date"]
    )

    receipts = tables["goods_receipt_items"].merge(
        tables["goods_receipts"][
            [
                "grn_id",
                "receipt_date",
            ]
        ],
        on="grn_id",
        how="left",
        validate="many_to_one",
    ).merge(
        items[
            [
                "po_item_id",
                "supplier_id",
                "supplier_name",
                "material_category",
            ]
        ],
        on="po_item_id",
        how="left",
        validate="many_to_one",
    )

    receipts["rejected_value_lkr"] = (
        receipts["received_value_lkr"]
        - receipts["accepted_value_lkr"]
    ).round(2)

    return {
        "orders": orders,
        "items": items,
        "deliveries": deliveries,
        "receipts": receipts,
    }


def calculate_procurement_kpis(datasets):

    orders = datasets["orders"]

    items = datasets["items"]

    deliveries = datasets["deliveries"]

    receipts = datasets["receipts"]

    late = deliveries.loc[
        deliveries["delay_days"] > 0
    ]

    received_value = receipts[
        "received_value_lkr"
    ].sum()

    rejected_value = receipts[
        "rejected_value_lkr"
    ].sum()

    return {
        "purchase_orders": orders["po_id"].nunique(),

        "active_suppliers": orders[
            "supplier_id"
        ].nunique(),

        "procurement_commitment_lkr": orders[
            "order_amount_lkr"
        ].sum(),

        "received_material_value_lkr": received_value,

        "accepted_material_value_lkr": receipts[
            "accepted_value_lkr"
        ].sum(),

        "rejected_material_value_lkr": rejected_value,

        "outstanding_order_value_lkr": items[
            "outstanding_value_lkr"
        ].sum(),

        "inbound_deliveries": len(deliveries),

        "on_time_delivery_pct": (
            deliveries["on_time"].mean() * 100
        ),

        "average_lead_time_days": deliveries[
            "actual_lead_time_days"
        ].mean(),

        "average_late_delay_days": (
            late["delay_days"].mean()
            if not late.empty
            else 0
        ),

        "rejection_value_pct": (
            rejected_value / received_value * 100
            if received_value > 0
            else np.nan
        ),

        "po_fulfillment_pct": (
            items["fully_received"].mean() * 100
        ),
    }


def calculate_supplier_performance(datasets):

    orders = datasets["orders"]

    items = datasets["items"]

    deliveries = datasets["deliveries"]

    receipts = datasets["receipts"]

    commitment = orders.groupby(
        ["supplier_id", "supplier_name"],
        as_index=False,
    ).agg(
        purchase_orders=("po_id", "nunique"),
        commitment_lkr=("order_amount_lkr", "sum"),
    )

    delivery_metrics = deliveries.groupby(
        "supplier_id",
        as_index=False,
    ).agg(
        inbound_deliveries=("ibd_id", "nunique"),
        on_time_delivery_rate=("on_time", "mean"),
        average_lead_time_days=(
            "actual_lead_time_days",
            "mean",
        ),
    )

    quality_metrics = receipts.groupby(
        "supplier_id",
        as_index=False,
    ).agg(
        received_value_lkr=(
            "received_value_lkr",
            "sum",
        ),
        rejected_value_lkr=(
            "rejected_value_lkr",
            "sum",
        ),
    )

    outstanding = items.groupby(
        "supplier_id",
        as_index=False,
    ).agg(
        outstanding_value_lkr=(
            "outstanding_value_lkr",
            "sum",
        ),
        fulfillment_rate=(
            "fully_received",
            "mean",
        ),
    )

    result = commitment.merge(
        delivery_metrics,
        on="supplier_id",
        how="left",
        validate="one_to_one",
    ).merge(
        quality_metrics,
        on="supplier_id",
        how="left",
        validate="one_to_one",
    ).merge(
        outstanding,
        on="supplier_id",
        how="left",
        validate="one_to_one",
    )

    result["spend_share_pct"] = (
        result["commitment_lkr"]
        / result["commitment_lkr"].sum()
        * 100
    )

    result["on_time_delivery_pct"] = (
        result.pop("on_time_delivery_rate") * 100
    )

    result["fulfillment_pct"] = (
        result.pop("fulfillment_rate") * 100
    )

    result["rejection_value_pct"] = (
        result["rejected_value_lkr"]
        / result["received_value_lkr"].replace(
            0, np.nan
        )
        * 100
    )

    return result.sort_values(
        "commitment_lkr",
        ascending=False,
    ).reset_index(drop=True)