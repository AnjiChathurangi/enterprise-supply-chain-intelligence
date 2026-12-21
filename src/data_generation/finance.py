"""Generate departmental budgets and operating expenses."""

import numpy as np
import pandas as pd

from src.config.settings import (
    RANDOM_SEED,
    START_DATE,
    END_DATE,
    BASE_CURRENCY,
)


# Base monthly budget ranges in LKR.
EXPENSE_PROFILES = {
    "Administration": {
        "Administrative Salaries": (450000, 750000),
        "Office Expenses": (80000, 150000),
    },
    "Human Resources": {
        "Recruitment": (50000, 120000),
        "Employee Training": (60000, 150000),
    },
    "Information Technology": {
        "Software Licences": (100000, 250000),
        "IT Support": (80000, 180000),
    },
    "Sales and Marketing": {
        "Marketing": (150000, 350000),
        "Customer Development": (80000, 200000),
    },
    "Supply Chain": {
        "Procurement Administration": (100000, 220000),
        "Warehouse Administration": (120000, 250000),
    },
    "Finance": {
        "Audit": (50000, 120000),
        "Professional Services": (60000, 150000),
    },
}


def generate_financial_data(
    factories: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Generate monthly budgets and corresponding expenses."""

    rng = np.random.default_rng(RANDOM_SEED + 9)

    months = pd.period_range(
        START_DATE,
        END_DATE,
        freq="M",
    )

    budgets = []
    expenses = []

    average_factory_size = (
        factories["number_of_lines"].mean()
    )

    for factory in factories.itertuples(index=False):

        factory_scale = (
            factory.number_of_lines
            / average_factory_size
        )

        for department, categories in EXPENSE_PROFILES.items():

            for category, budget_range in categories.items():

                base_budget = float(
                    rng.uniform(*budget_range)
                )

                for month in months:

                    fiscal_year = month.year

                    budget_growth = (
                        1.07 ** (fiscal_year - START_DATE.year)
                    )

                    budget_amount = round(
                        base_budget
                        * factory_scale
                        * budget_growth,
                        2,
                    )

                    budget_id = (
                        f"BUD{len(budgets) + 1:06d}"
                    )

                    budgets.append({
                        "budget_id": budget_id,
                        "factory_id": factory.factory_id,
                        "department": department,
                        "expense_category": category,
                        "budget_month": (
                            month.start_time.date()
                        ),
                        "fiscal_year": fiscal_year,
                        "budget_amount_lkr": budget_amount,
                        "currency": BASE_CURRENCY,
                        "budget_version": "Original",
                        "budget_status": "Approved",
                    })

                    # Actual spending varies around the budget.
                    spending_factor = float(
                        np.clip(
                            rng.normal(1.0, 0.12),
                            0.65,
                            1.45,
                        )
                    )

                    # Occasional unexpected expenditure.
                    if rng.random() < 0.05:

                        spending_factor *= float(
                            rng.uniform(1.10, 1.30)
                        )

                    actual_amount = round(
                        budget_amount * spending_factor,
                        2,
                    )

                    expense_date = min(
                        month.end_time.date(),
                        END_DATE,
                    )

                    expenses.append({
                        "expense_id": (
                            f"EXP{len(expenses) + 1:06d}"
                        ),
                        "budget_id": budget_id,
                        "factory_id": factory.factory_id,
                        "department": department,
                        "expense_category": category,
                        "expense_date": expense_date,
                        "expense_amount_lkr": actual_amount,
                        "currency": BASE_CURRENCY,
                        "expense_status": "Posted",
                    })

    return {
        "department_budgets": pd.DataFrame(budgets),
        "operating_expenses": pd.DataFrame(expenses),
    }
