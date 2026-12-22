import numpy as np
import pandas as pd


def safe_divide(numerator, denominator):
    """Divide without producing infinite values."""

    return numerator / denominator.replace(0, np.nan)


def build_production_dataset(tables):
    """Integrate production, operation and master data."""

    production = (
        tables["production_orders"]
        .merge(
            tables["production_operations"][
                [
                    "production_order_id",
                    "planned_minutes",
                    "downtime_minutes",
                    "idle_minutes",
                    "operating_minutes",
                    "ideal_cycle_time_minutes",
                ]
            ],
            on="production_order_id",
            how="left",
            validate="one_to_one",
        )
        .merge(
            tables["factories"][
                ["factory_id", "factory_name"]
            ],
            on="factory_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["production_lines"][
                ["line_id", "line_name"]
            ],
            on="line_id",
            how="left",
            validate="many_to_one",
        )
        .merge(
            tables["products"][
                [
                    "product_id",
                    "product_name",
                    "product_category",
                    "standard_unit_cost_lkr",
                ]
            ],
            on="product_id",
            how="left",
            validate="many_to_one",
        )
    )

    production["ideal_production_minutes"] = (
        production["produced_quantity"]
        * production["ideal_cycle_time_minutes"]
    )

    production["ideal_good_output_minutes"] = (
        production["accepted_quantity"]
        * production["ideal_cycle_time_minutes"]
    )

    production["production_month"] = (
        production["production_date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    production["production_year"] = (
        production["production_date"].dt.year
    )

    return production


def calculate_production_performance(
    production,
    group_columns=None,
):
    """Calculate weighted manufacturing performance."""

    metrics = [
        "planned_quantity",
        "produced_quantity",
        "accepted_quantity",
        "rejected_quantity",
        "planned_minutes",
        "downtime_minutes",
        "idle_minutes",
        "operating_minutes",
        "ideal_production_minutes",
        "ideal_good_output_minutes",
        "material_cost_lkr",
        "labour_cost_lkr",
        "overhead_cost_lkr",
        "total_production_cost_lkr",
        "production_loss_lkr",
    ]

    if group_columns:

        result = (
            production.groupby(
                group_columns,
                dropna=False,
            )[metrics]
            .sum()
            .reset_index()
        )

    else:

        result = (
            production[metrics]
            .sum()
            .to_frame()
            .T
        )

    result["plan_attainment_pct"] = (
        safe_divide(
            result["produced_quantity"],
            result["planned_quantity"],
        ) * 100
    )

    result["good_output_attainment_pct"] = (
        safe_divide(
            result["accepted_quantity"],
            result["planned_quantity"],
        ) * 100
    )

    result["availability_pct"] = (
        safe_divide(
            result["operating_minutes"],
            result["planned_minutes"],
        ) * 100
    )

    result["performance_pct"] = (
        safe_divide(
            result["ideal_production_minutes"],
            result["operating_minutes"],
        ) * 100
    )

    result["quality_pct"] = (
        safe_divide(
            result["ideal_good_output_minutes"],
            result["ideal_production_minutes"],
        ) * 100
    )

    result["oee_pct"] = (
        safe_divide(
            result["ideal_good_output_minutes"],
            result["planned_minutes"],
        ) * 100
    )

    result["rejection_rate_pct"] = (
        safe_divide(
            result["rejected_quantity"],
            result["produced_quantity"],
        ) * 100
    )

    result["downtime_rate_pct"] = (
        safe_divide(
            result["downtime_minutes"],
            result["planned_minutes"],
        ) * 100
    )

    result["idle_time_rate_pct"] = (
        safe_divide(
            result["idle_minutes"],
            result["planned_minutes"],
        ) * 100
    )

    result["cost_per_good_unit_lkr"] = (
        safe_divide(
            result["total_production_cost_lkr"],
            result["accepted_quantity"],
        )
    )

    result["material_cost_share_pct"] = (
        safe_divide(
            result["material_cost_lkr"],
            result["total_production_cost_lkr"],
        ) * 100
    )

    return result


def calculate_production_kpis(production):
    """Calculate overall manufacturing KPIs."""

    result = calculate_production_performance(
        production
    ).iloc[0].to_dict()

    return {
        "production_orders": len(production),
        "active_factories": production[
            "factory_id"
        ].nunique(),
        "active_production_lines": production[
            "line_id"
        ].nunique(),
        **result,
    }


def build_quality_datasets(tables):
    """Build finished product inspection and defect datasets."""

    inspections = (
        tables["quality_inspections"]
        .loc[
            tables["quality_inspections"]
            ["inspection_type"] == "Finished Product"
        ]
        .copy()
    )

    inspections = (
        inspections.merge(
            tables["factories"][
                ["factory_id", "factory_name"]
            ],
            on="factory_id",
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
            left_on="item_id",
            right_on="product_id",
            how="left",
            validate="many_to_one",
        )
    )

    defects = tables["quality_defects"].merge(
        inspections[
            [
                "inspection_id",
                "inspection_date",
                "factory_name",
                "product_id",
                "product_category",
            ]
        ],
        on="inspection_id",
        how="inner",
        validate="many_to_one",
    )

    return inspections, defects


def calculate_defect_pareto(defects):
    """Rank finished product defects by frequency."""

    result = (
        defects.groupby("defect_category")
        ["defect_quantity"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )

    total_defects = result["defect_quantity"].sum()

    if total_defects <= 0:
        raise ValueError(
            "No finished product defects available."
        )

    result["defect_share_pct"] = (
        result["defect_quantity"]
        / total_defects
        * 100
    )

    result["cumulative_share_pct"] = (
        result["defect_share_pct"].cumsum()
    )

    return result


def calculate_production_costs(production):
    """Analyze manufacturing costs by product."""

    result = calculate_production_performance(
        production,
        [
            "product_id",
            "product_name",
            "product_category",
            "standard_unit_cost_lkr",
        ],
    )

    result["unit_cost_variance_lkr"] = (
        result["cost_per_good_unit_lkr"]
        - result["standard_unit_cost_lkr"]
    )

    result["unit_cost_variance_pct"] = (
        safe_divide(
            result["unit_cost_variance_lkr"],
            result["standard_unit_cost_lkr"],
        ) * 100
    )

    return result.sort_values(
        "total_production_cost_lkr",
        ascending=False,
    ).reset_index(drop=True)