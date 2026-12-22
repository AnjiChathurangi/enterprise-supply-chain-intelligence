import numpy as np
import pandas as pd


def safe_divide(numerator, denominator):
    """Calculate ratios without division by zero."""

    return numerator / denominator.replace(0, np.nan)


def build_budget_dataset(tables):
    """Combine budget allocations and actual expenses."""

    actual = (
        tables["operating_expenses"]
        .groupby("budget_id")
        .agg(
            actual_expense_lkr=(
                "expense_amount_lkr", "sum"
            ),
            expense_count=(
                "expense_id", "count"
            ),
        )
        .reset_index()
    )

    budgets = (
        tables["department_budgets"]
        .merge(
            actual,
            on="budget_id",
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
    )

    budgets["actual_expense_lkr"] = (
        budgets["actual_expense_lkr"].fillna(0)
    )

    budgets["expense_count"] = (
        budgets["expense_count"]
        .fillna(0)
        .astype(int)
    )

    budgets["budget_variance_lkr"] = (
        budgets["actual_expense_lkr"]
        - budgets["budget_amount_lkr"]
    )

    budgets["budget_variance_pct"] = (
        safe_divide(
            budgets["budget_variance_lkr"],
            budgets["budget_amount_lkr"],
        ) * 100
    )

    budgets["budget_utilization_pct"] = (
        safe_divide(
            budgets["actual_expense_lkr"],
            budgets["budget_amount_lkr"],
        ) * 100
    )

    budgets["variance_status"] = np.select(
        [
            budgets["budget_variance_lkr"] > 0.01,
            budgets["budget_variance_lkr"] < -0.01,
        ],
        [
            "Unfavorable",
            "Favorable",
        ],
        default="On Budget",
    )

    return budgets


def calculate_budget_performance(
    budgets,
    group_columns,
):
    """Aggregate budget and expenditure performance."""

    result = (
        budgets.groupby(
            group_columns,
            dropna=False,
        )
        .agg(
            budget_amount_lkr=(
                "budget_amount_lkr", "sum"
            ),
            actual_expense_lkr=(
                "actual_expense_lkr", "sum"
            ),
            budget_records=(
                "budget_id", "count"
            ),
            expense_count=(
                "expense_count", "sum"
            ),
        )
        .reset_index()
    )

    result["budget_variance_lkr"] = (
        result["actual_expense_lkr"]
        - result["budget_amount_lkr"]
    )

    result["budget_variance_pct"] = (
        safe_divide(
            result["budget_variance_lkr"],
            result["budget_amount_lkr"],
        ) * 100
    )

    result["budget_utilization_pct"] = (
        safe_divide(
            result["actual_expense_lkr"],
            result["budget_amount_lkr"],
        ) * 100
    )

    result["variance_status"] = np.select(
        [
            result["budget_variance_lkr"] > 0.01,
            result["budget_variance_lkr"] < -0.01,
        ],
        [
            "Unfavorable",
            "Favorable",
        ],
        default="On Budget",
    )

    return result


def calculate_profitability_metrics(financials):
    """Derive financial measures from additive amounts."""

    result = financials.copy()

    result["gross_profit_lkr"] = (
        result["revenue_lkr"]
        - result["cogs_lkr"]
    )

    result["profit_after_freight_lkr"] = (
        result["gross_profit_lkr"]
        - result["freight_cost_lkr"]
    )

    result["operating_profit_lkr"] = (
        result["profit_after_freight_lkr"]
        - result["operating_expense_lkr"]
        - result["production_loss_lkr"]
    )

    for amount, ratio in [
        ("gross_profit_lkr", "gross_margin_pct"),
        (
            "operating_profit_lkr",
            "operating_margin_pct",
        ),
        (
            "operating_expense_lkr",
            "operating_expense_ratio_pct",
        ),
        (
            "freight_cost_lkr",
            "freight_cost_ratio_pct",
        ),
    ]:

        result[ratio] = (
            safe_divide(
                result[amount],
                result["revenue_lkr"],
            ) * 100
        )

    return result


def build_monthly_financials(tables):
    """Integrate monthly financial measures."""

    invoices = tables["sales_invoices"].copy()
    shipments = tables["shipments"].copy()
    expenses = tables["operating_expenses"].copy()
    production = tables["production_orders"].copy()

    for dataframe, date_column in [
        (invoices, "invoice_date"),
        (shipments, "shipment_date"),
        (expenses, "expense_date"),
        (production, "production_date"),
    ]:

        dataframe["financial_month"] = (
            dataframe[date_column]
            .dt.to_period("M")
            .dt.to_timestamp()
        )

    revenue = (
        invoices.groupby("financial_month")
        .agg(
            revenue_lkr=("revenue_lkr", "sum"),
            cogs_lkr=("cogs_lkr", "sum"),
        )
    )

    freight = (
        shipments.groupby("financial_month")[
            "freight_cost_lkr"
        ]
        .sum()
    )

    operating_expenses = (
        expenses.groupby("financial_month")[
            "expense_amount_lkr"
        ]
        .sum()
        .rename("operating_expense_lkr")
    )

    production_losses = (
        production.groupby("financial_month")[
            "production_loss_lkr"
        ]
        .sum()
    )

    financials = (
        pd.concat(
            [
                revenue,
                freight,
                operating_expenses,
                production_losses,
            ],
            axis=1,
        )
        .fillna(0)
        .sort_index()
        .reset_index()
    )

    financials["financial_year"] = (
        financials["financial_month"].dt.year
    )

    return calculate_profitability_metrics(
        financials
    )


def calculate_annual_financials(monthly):
    """Calculate annual financial results."""

    amount_columns = [
        "revenue_lkr",
        "cogs_lkr",
        "freight_cost_lkr",
        "operating_expense_lkr",
        "production_loss_lkr",
    ]

    annual = (
        monthly.groupby("financial_year")[
            amount_columns
        ]
        .sum()
        .reset_index()
        .sort_values("financial_year")
    )

    annual = calculate_profitability_metrics(
        annual
    )

    annual["revenue_growth_pct"] = (
        annual["revenue_lkr"].pct_change() * 100
    )

    annual["operating_profit_growth_pct"] = (
        annual["operating_profit_lkr"]
        .pct_change() * 100
    )

    return annual


def calculate_financial_kpis(
    monthly,
    budgets,
):
    """Calculate overall financial KPIs."""

    amounts = [
        "revenue_lkr",
        "cogs_lkr",
        "gross_profit_lkr",
        "freight_cost_lkr",
        "profit_after_freight_lkr",
        "operating_expense_lkr",
        "production_loss_lkr",
        "operating_profit_lkr",
    ]

    kpis = {
        column: monthly[column].sum()
        for column in amounts
    }

    revenue = kpis["revenue_lkr"]

    for amount, ratio in [
        ("gross_profit_lkr", "gross_margin_pct"),
        (
            "operating_profit_lkr",
            "operating_margin_pct",
        ),
        (
            "operating_expense_lkr",
            "operating_expense_ratio_pct",
        ),
        (
            "freight_cost_lkr",
            "freight_cost_ratio_pct",
        ),
    ]:

        kpis[ratio] = (
            kpis[amount] / revenue * 100
            if revenue else np.nan
        )

    budget = budgets["budget_amount_lkr"].sum()
    actual = budgets["actual_expense_lkr"].sum()

    kpis.update({
        "total_budget_lkr": budget,
        "actual_budgeted_expense_lkr": actual,
        "budget_variance_lkr": actual - budget,
        "budget_variance_pct": (
            (actual - budget) / budget * 100
            if budget else np.nan
        ),
        "budget_utilization_pct": (
            actual / budget * 100
            if budget else np.nan
        ),
        "over_budget_records": (
            budgets["variance_status"]
            .eq("Unfavorable")
            .sum()
        ),
        "under_budget_records": (
            budgets["variance_status"]
            .eq("Favorable")
            .sum()
        ),
        "on_budget_records": (
            budgets["variance_status"]
            .eq("On Budget")
            .sum()
        ),
    })

    return kpis


def calculate_exchange_rate_performance(rates):
    """Summarize annual foreign exchange movements."""

    rates = rates.loc[
        rates["currency_code"]
        != rates["base_currency"]
    ].copy()

    rates = rates.sort_values("rate_date")

    rates["year"] = rates["rate_date"].dt.year

    annual = (
        rates.groupby(
            ["currency_code", "year"]
        )
        .agg(
            opening_rate=("exchange_rate", "first"),
            closing_rate=("exchange_rate", "last"),
            average_rate=("exchange_rate", "mean"),
            minimum_rate=("exchange_rate", "min"),
            maximum_rate=("exchange_rate", "max"),
            rate_std=("exchange_rate", "std"),
        )
        .reset_index()
    )

    annual["annual_rate_change_pct"] = (
        safe_divide(
            annual["closing_rate"]
            - annual["opening_rate"],
            annual["opening_rate"],
        ) * 100
    )

    annual["rate_variability_pct"] = (
        safe_divide(
            annual["rate_std"],
            annual["average_rate"],
        ) * 100
    )

    return annual