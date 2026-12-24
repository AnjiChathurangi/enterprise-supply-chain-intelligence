"""Export executive business KPIs from SQL Server reporting views."""

import json

from src.config.settings import (
    PROJECT_ROOT,
    PROCESSED_DATA_DIR,
)

from src.database.connection import database_connection

from src.database.database_validator import fetch_query


READINESS_FILE = (
    PROCESSED_DATA_DIR
    / "validation"
    / "database"
    / "database_readiness.json"
)

EXECUTIVE_QUERY_FILE = (
    PROJECT_ROOT
    / "sql"
    / "analytics"
    / "02_executive_kpi_summary.sql"
)

OUTPUT_DIR = (
    PROCESSED_DATA_DIR
    / "reporting"
)


def verify_database_readiness():
    """Prevent reporting from an unvalidated database."""

    with READINESS_FILE.open(
        encoding="utf-8"
    ) as file:

        readiness = json.load(file)

    if readiness.get("readiness_status") != "READY":

        raise RuntimeError(
            "Operational database is not ready for reporting."
        )


def generate_executive_summary():
    """Execute the consolidated executive reporting query."""

    verify_database_readiness()

    query = EXECUTIVE_QUERY_FILE.read_text(
        encoding="utf-8-sig"
    )

    with database_connection() as connection:

        report = fetch_query(
            connection,
            query,
        )

    if len(report) != 1:

        raise RuntimeError(
            "Executive reporting query must return exactly one row."
        )

    return report


def main():

    report = generate_executive_summary()

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        OUTPUT_DIR
        / "executive_kpi_summary.csv"
    )

    report.to_csv(
        output_path,
        index=False,
    )

    print("\nIM Apparel Manufacturing")

    print("Executive KPI Summary")

    print("-" * 65)

    for metric, value in report.iloc[0].items():

        label = metric.replace("_", " ").title()

        if metric.endswith("_lkr"):

            formatted = f"LKR {value:,.2f}"

        elif metric.endswith("_pct"):

            formatted = f"{value:,.2f}%"

        elif isinstance(value, int):

            formatted = f"{value:,}"

        else:

            formatted = str(value)

        print(f"{label:<36}: {formatted}")

    print(
        f"\nReport exported to: {output_path}"
    )


if __name__ == "__main__":
    main()