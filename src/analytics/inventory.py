"""Inventory performance and ABC classification analytics."""

import numpy as np
import pandas as pd


def build_inventory_position(tables):
    """Calculate inventory position at the latest snapshot date."""

    snapshots = tables["inventory_snapshots"]

    latest_date = snapshots["snapshot_date"].max()

    current = snapshots.loc[
        snapshots["snapshot_date"] == latest_date
    ].copy()

    raw_materials = current.loc[
        current["item_type"] == "MATERIAL"
    ].rename(
        columns={"item_id": "material_id"}
    )

    open_orders = (
        tables["purchase_order_items"]
        .merge(
            tables["purchase_orders"][
                ["po_id", "warehouse_id"]
            ],
            on="po_id",
            validate="many_to_one",
        )
        .groupby(
            ["warehouse_id", "material_id"],
            as_index=False,
        )
        .agg(
            open_purchase_quantity=(
                "outstanding_quantity",
                "sum",
            )
        )
    )

    policies = tables["inventory_policies"].loc[
        tables["inventory_policies"]["policy_status"]
        == "Active"
    ].copy()

    position = policies.merge(
        raw_materials[
            [
                "warehouse_id",
                "material_id",
                "stock_quantity",
                "average_unit_cost_lkr",
                "inventory_value_lkr",
            ]
        ],
        on=["warehouse_id", "material_id"],
        how="left",
        validate="one_to_one",
    ).merge(
        open_orders,
        on=["warehouse_id", "material_id"],
        how="left",
        validate="one_to_one",
    ).merge(
        tables["materials"][
            [
                "material_id",
                "material_name",
                "material_category",
                "standard_unit_cost_lkr",
            ]
        ],
        on="material_id",
        validate="many_to_one",
    ).merge(
        tables["warehouses"][
            ["warehouse_id", "warehouse_name"]
        ],
        on="warehouse_id",
        validate="many_to_one",
    )

    fill_columns = [
        "stock_quantity",
        "average_unit_cost_lkr",
        "inventory_value_lkr",
        "open_purchase_quantity",
    ]

    position[fill_columns] = (
        position[fill_columns].fillna(0)
    )

    position["inventory_position"] = (
        position["stock_quantity"]
        + position["open_purchase_quantity"]
    )

    position["days_of_supply"] = (
        position["stock_quantity"]
        / position["average_daily_demand"].replace(
            0, np.nan
        )
    )

    position["stock_status"] = np.select(
        [
            position["stock_quantity"] <= 0,

            position["stock_quantity"]
            < position["safety_stock"],

            position["stock_quantity"]
            > position["target_stock"],
        ],
        [
            "Stockout",
            "Below Safety Stock",
            "Excess Stock",
        ],
        default="Normal",
    )

    position["replenishment_required"] = (
        position["inventory_position"]
        <= position["reorder_point"]
    )

    position["recommended_order_quantity"] = np.where(
        position["replenishment_required"],
        np.maximum(
            position["minimum_order_quantity"],
            position["target_stock"]
            - position["inventory_position"],
        ),
        0,
    )

    position["excess_quantity"] = (
        position["stock_quantity"]
        - position["target_stock"]
    ).clip(lower=0)

    position["excess_value_lkr"] = (
        position["excess_quantity"]
        * position["average_unit_cost_lkr"]
    ).round(2)

    position["recommended_order_value_lkr"] = (
        position["recommended_order_quantity"]
        * position["standard_unit_cost_lkr"]
    ).round(2)

    position["as_of_date"] = latest_date

    return current, position


def calculate_abc_classification(
    consumption,
    materials,
    year=2025,
):
    """Classify materials using annual consumption value."""

    annual = consumption.loc[
        consumption["consumption_date"].dt.year == year
    ]

    usage = annual.groupby(
        "material_id",
        as_index=False,
    ).agg(
        annual_consumption_quantity=(
            "consumed_quantity",
            "sum",
        ),
        annual_consumption_value_lkr=(
            "consumption_cost_lkr",
            "sum",
        ),
    )

    result = materials[
        [
            "material_id",
            "material_name",
            "material_category",
            "unit_of_measure",
        ]
    ].merge(
        usage,
        on="material_id",
        how="left",
        validate="one_to_one",
    )

    value_column = "annual_consumption_value_lkr"

    result[
        [
            "annual_consumption_quantity",
            value_column,
        ]
    ] = result[
        [
            "annual_consumption_quantity",
            value_column,
        ]
    ].fillna(0)

    result = result.sort_values(
        [value_column, "material_id"],
        ascending=[False, True],
    ).reset_index(drop=True)

    total = result[value_column].sum()

    if total <= 0:
        raise ValueError(
            "Annual consumption value must be positive."
        )

    result["value_share_pct"] = (
        result[value_column] / total * 100
    )

    result["cumulative_value_pct"] = (
        result["value_share_pct"].cumsum()
    )

    previous_share = (
        result["cumulative_value_pct"]
        - result["value_share_pct"]
    )

    result["abc_class"] = np.select(
        [
            result[value_column] == 0,
            previous_share < 80,
            previous_share < 95,
        ],
        [
            "Non-moving",
            "A",
            "B",
        ],
        default="C",
    )

    result["material_rank"] = np.arange(
        1, len(result) + 1
    )

    result["analysis_year"] = year

    return result


def calculate_inventory_kpis(current, position):
    """Calculate latest inventory performance indicators."""

    return {
        "total_inventory_value_lkr": (
            current["inventory_value_lkr"].sum()
        ),

        "raw_material_inventory_value_lkr": (
            current.loc[
                current["item_type"] == "MATERIAL",
                "inventory_value_lkr",
            ].sum()
        ),

        "finished_goods_inventory_value_lkr": (
            current.loc[
                current["item_type"] == "PRODUCT",
                "inventory_value_lkr",
            ].sum()
        ),

        "active_material_warehouse_policies": len(
            position
        ),

        "stockout_positions": (
            position["stock_status"]
            .eq("Stockout").sum()
        ),

        "below_safety_stock_positions": (
            position["stock_status"]
            .eq("Below Safety Stock").sum()
        ),

        "excess_stock_positions": (
            position["stock_status"]
            .eq("Excess Stock").sum()
        ),

        "replenishment_required_positions": (
            position["replenishment_required"].sum()
        ),

        "excess_inventory_value_lkr": (
            position["excess_value_lkr"].sum()
        ),

        "recommended_order_value_lkr": (
            position["recommended_order_value_lkr"].sum()
        ),
    }


def reconstruct_daily_inventory(
    movements,
    year=2025,
):
    """Reconstruct daily closing inventory values from the ledger."""

    start = pd.Timestamp(f"{year}-01-01")
    end = pd.Timestamp(f"{year}-12-31")

    ledger = movements.loc[
        movements["movement_date"] <= end
    ].copy()

    ledger["signed_value_lkr"] = np.where(
        ledger["direction"] == "IN",
        ledger["movement_value_lkr"],
        -ledger["movement_value_lkr"],
    )

    daily_changes = (
        ledger.groupby(
            ["movement_date", "item_type"]
        )["signed_value_lkr"]
        .sum()
        .unstack(fill_value=0)
        .sort_index()
    )

    calendar = pd.date_range(
        daily_changes.index.min(),
        end,
        freq="D",
    )

    daily_balances = (
        daily_changes
        .reindex(calendar, fill_value=0)
        .cumsum()
        .round(2)
    )

    daily_balances = daily_balances.mask(
        daily_balances.abs() <= 0.01,
        0,
    )

    return daily_balances.loc[start:end]


def calculate_inventory_turnover(
    movements,
    consumption,
    invoices,
    year=2025,
):
    """Calculate annual turnover using daily closing inventory."""

    daily_values = reconstruct_daily_inventory(
        movements,
        year,
    )

    average_rm = daily_values["MATERIAL"].mean()
    average_fg = daily_values["PRODUCT"].mean()

    annual_consumption = consumption.loc[
        consumption["consumption_date"].dt.year == year,
        "consumption_cost_lkr",
    ].sum()

    annual_cogs = invoices.loc[
        invoices["invoice_date"].dt.year == year,
        "cogs_lkr",
    ].sum()

    result = pd.DataFrame([
        {
            "inventory_type": "Raw Materials",
            "annual_outflow_value_lkr": annual_consumption,
            "average_inventory_value_lkr": average_rm,
        },
        {
            "inventory_type": "Finished Goods",
            "annual_outflow_value_lkr": annual_cogs,
            "average_inventory_value_lkr": average_fg,
        },
    ])

    result["inventory_turnover"] = (
        result["annual_outflow_value_lkr"]
        / result["average_inventory_value_lkr"].replace(
            0, np.nan
        )
    )

    result["inventory_days"] = (
        len(daily_values)
        / result["inventory_turnover"].replace(
            0, np.nan
        )
    )

    result["calculation_status"] = np.where(
        result["average_inventory_value_lkr"] > 0,
        "Calculated",
        "Undefined - Zero Average Inventory",
    )

    result["analysis_year"] = year

    return result