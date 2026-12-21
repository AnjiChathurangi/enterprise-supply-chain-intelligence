"""Generate synthetic historical exchange rates."""

import numpy as np
import pandas as pd

from src.config.settings import (
    RANDOM_SEED,
    START_DATE,
    END_DATE,
    BASE_CURRENCY,
)


# Starting rate, annual drift and daily volatility.
CURRENCY_PROFILES = {
    "LKR": (1.0, 0.0, 0.0),
    "USD": (365.0, -0.055, 0.0035),
    "GBP": (440.0, -0.035, 0.0045),
    "EUR": (390.0, -0.040, 0.0040),
    "CAD": (270.0, -0.045, 0.0038),
    "AUD": (245.0, -0.050, 0.0042),
}


def generate_exchange_rates() -> pd.DataFrame:
    """Generate reproducible daily currency exchange rates."""

    rng = np.random.default_rng(RANDOM_SEED + 3)

    dates = pd.date_range(
        START_DATE,
        END_DATE,
        freq="D",
    )

    records = []

    for currency, profile in CURRENCY_PROFILES.items():

        initial_rate, annual_drift, volatility = profile

        current_rate = initial_rate

        for index, rate_date in enumerate(dates):

            if currency != BASE_CURRENCY and index > 0:

                daily_return = (
                    annual_drift / 365
                    + rng.normal(0, volatility)
                )

                current_rate *= np.exp(daily_return)

            records.append({
                "exchange_rate_id": (
                    f"FX{len(records) + 1:06d}"
                ),
                "rate_date": rate_date.date(),
                "currency_code": currency,
                "base_currency": BASE_CURRENCY,
                "exchange_rate": round(
                    float(current_rate), 6
                ),
                "rate_type": "Synthetic Daily Rate",
            })

    return pd.DataFrame(records)


def build_exchange_rate_lookup(
    exchange_rates: pd.DataFrame,
) -> dict:
    """Create an efficient date-currency exchange rate lookup."""

    return {
        (
            pd.Timestamp(row.rate_date).date(),
            row.currency_code,
        ): row.exchange_rate

        for row in exchange_rates.itertuples(index=False)
    }
