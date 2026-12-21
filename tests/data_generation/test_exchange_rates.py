"""Integrity tests for synthetic exchange rates."""

import pandas as pd

from src.config.settings import START_DATE, END_DATE

from src.data_generation.exchange_rates import (
    CURRENCY_PROFILES,
    generate_exchange_rates,
    build_exchange_rate_lookup,
)


def test_exchange_rate_coverage_and_integrity():

    rates = generate_exchange_rates()

    number_of_days = (END_DATE - START_DATE).days + 1

    assert len(rates) == (
        number_of_days * len(CURRENCY_PROFILES)
    )

    assert rates["exchange_rate_id"].is_unique

    assert not rates.duplicated(
        ["rate_date", "currency_code"]
    ).any()

    assert (rates["exchange_rate"] > 0).all()

    assert rates.loc[
        rates["currency_code"] == "LKR",
        "exchange_rate",
    ].eq(1).all()


def test_exchange_rate_reproducibility():

    pd.testing.assert_frame_equal(
        generate_exchange_rates(),
        generate_exchange_rates(),
    )


def test_exchange_rate_lookup():

    rates = generate_exchange_rates()

    lookup = build_exchange_rate_lookup(rates)

    assert lookup[(START_DATE, "LKR")] == 1

    assert lookup[(START_DATE, "USD")] == 365
