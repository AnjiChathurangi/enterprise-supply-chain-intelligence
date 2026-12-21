"""Integrity tests for financial data generation."""

import pandas as pd
import pytest

from src.config.settings import (
    RAW_DATA_DIR,
    START_DATE,
    END_DATE,
)

from src.data_generation.finance import (
    EXPENSE_PROFILES,
    generate_financial_data,
)


@pytest.fixture(scope="module")
def tables():

    factories = pd.read_csv(
        RAW_DATA_DIR / "master" / "factories.csv"
    )

    return generate_financial_data(factories)


def test_financial_record_counts(tables):

    months = len(
        pd.period_range(
            START_DATE,
            END_DATE,
            freq="M",
        )
    )

    category_count = sum(
        len(categories)
        for categories in EXPENSE_PROFILES.values()
    )

    expected = 3 * months * category_count

    assert len(tables["department_budgets"]) == expected
    assert len(tables["operating_expenses"]) == expected


def test_financial_primary_keys(tables):

    assert tables["department_budgets"][
        "budget_id"
    ].is_unique

    assert tables["operating_expenses"][
        "expense_id"
    ].is_unique


def test_expense_budget_relationship(tables):

    budgets = tables["department_budgets"]

    expenses = tables["operating_expenses"]

    merged = expenses.merge(
        budgets,
        on="budget_id",
        how="left",
        validate="one_to_one",
        suffixes=("_actual", "_budget"),
        indicator=True,
    )

    assert merged["_merge"].eq("both").all()

    for column in [
        "factory_id",
        "department",
        "expense_category",
    ]:

        assert merged[
            f"{column}_actual"
        ].eq(
            merged[f"{column}_budget"]
        ).all()

    assert pd.to_datetime(
        merged["expense_date"]
    ).dt.to_period("M").eq(
        pd.to_datetime(
            merged["budget_month"]
        ).dt.to_period("M")
    ).all()


def test_financial_amounts_are_positive(tables):

    assert (
        tables["department_budgets"][
            "budget_amount_lkr"
        ] > 0
    ).all()

    assert (
        tables["operating_expenses"][
            "expense_amount_lkr"
        ] > 0
    ).all()


def test_budget_variance_has_meaningful_variation(tables):

    merged = tables["operating_expenses"].merge(
        tables["department_budgets"],
        on="budget_id",
        validate="one_to_one",
    )

    variance = (
        merged["expense_amount_lkr"]
        - merged["budget_amount_lkr"]
    )

    assert (variance > 0).any()
    assert (variance < 0).any()


def test_financial_reproducibility(tables):

    factories = pd.read_csv(
        RAW_DATA_DIR / "master" / "factories.csv"
    )

    regenerated = generate_financial_data(factories)

    for name in tables:

        pd.testing.assert_frame_equal(
            tables[name],
            regenerated[name],
        )
