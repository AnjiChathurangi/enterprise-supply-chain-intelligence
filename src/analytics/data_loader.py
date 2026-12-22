"""Load validated ERP datasets for business analytics."""

import json

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR

from src.data_quality.integrity_validator import PRIMARY_KEYS


VALIDATED_DIR = PROCESSED_DATA_DIR / "validated"

READINESS_FILE = (
    PROCESSED_DATA_DIR
    / "validation"
    / "data_readiness.json"
)


def load_validated_tables(
    *table_names: str,
) -> dict[str, pd.DataFrame]:
    """Load requested ERP tables after checking data readiness."""

    with READINESS_FILE.open(
        encoding="utf-8"
    ) as file:

        readiness = json.load(file)

    if readiness["readiness_status"] != "READY":

        raise RuntimeError(
            "ERP dataset has not passed the data quality gate."
        )

    tables = {}

    for name in table_names:

        if name not in PRIMARY_KEYS:

            raise ValueError(
                f"Unknown ERP table: {name}"
            )

        dataframe = pd.read_csv(
            VALIDATED_DIR / f"{name}.csv",
            low_memory=False,
        )

        date_columns = [
            column
            for column in dataframe.columns
            if column.endswith("_date")
            or column == "budget_month"
        ]

        for column in date_columns:

            dataframe[column] = pd.to_datetime(
                dataframe[column],
                format="%Y-%m-%d",
                errors="raise",
            )

        tables[name] = dataframe

    return tables