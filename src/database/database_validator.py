"""Validate SQL Server ERP data against validated source datasets."""

import json

from datetime import datetime, timezone
from decimal import Decimal
from time import perf_counter

import pandas as pd

from src.config.settings import (
    PROJECT_ROOT,
    PROCESSED_DATA_DIR,
)

from src.database.connection import database_connection

from src.database.table_registry import TABLE_SCHEMAS

from src.database.type_converter import convert_batch

from src.database.data_loader import (
    validate_source_readiness,
    qualified_table_name,
    get_column_definitions,
)

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    IntegrityValidator,
)


SOURCE_DIR = PROCESSED_DATA_DIR / "validated"

OUTPUT_DIR = (
    PROCESSED_DATA_DIR
    / "validation"
    / "database"
)

SQL_VALIDATION_FILE = (
    PROJECT_ROOT
    / "sql"
    / "operational"
    / "13_validate_database.sql"
)

EXPECTED_RECORDS = 618090

EXPECTED_SQL_CHECKS = 30

MAX_MISMATCH_EXAMPLES = 20


def fetch_query(connection, query):
    """Execute a read-only query and return its result."""

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        rows = [
            tuple(row)
            for row in cursor.fetchall()
        ]

        return pd.DataFrame.from_records(
            rows,
            columns=columns,
        )

    finally:
        cursor.close()


def fetch_database_records(
    connection,
    table_name,
    column_names,
):
    """Retrieve SQL records without converting decimals to floats."""

    selected_columns = ", ".join(
        f"[{column}]"
        for column in column_names
    )

    query = (
        f"SELECT {selected_columns} "
        f"FROM {qualified_table_name(table_name)};"
    )

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        return [
            tuple(row)
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()


def index_records(records, key_position):
    """Index records by primary key and reject duplicate keys."""

    indexed = {}

    for record in records:

        key = record[key_position]

        if key is None:
            raise ValueError(
                "NULL primary key detected."
            )

        if key in indexed:
            raise ValueError(
                f"Duplicate primary key detected: {key}"
            )

        indexed[key] = record

    return indexed


def compare_records(
    source_records,
    database_records,
    column_names,
    primary_key,
    table_name,
):
    """Compare source and database records using their primary keys."""

    key_position = column_names.index(primary_key)

    source_index = index_records(
        source_records,
        key_position,
    )

    database_index = index_records(
        database_records,
        key_position,
    )

    source_keys = set(source_index)
    database_keys = set(database_index)

    missing_keys = source_keys - database_keys

    unexpected_keys = database_keys - source_keys

    common_keys = source_keys & database_keys

    mismatched_records = 0
    mismatched_values = 0

    examples = []

    def add_example(
        key,
        column,
        source_value,
        database_value,
        issue,
    ):

        if len(examples) < MAX_MISMATCH_EXAMPLES:

            examples.append({
                "table": table_name,
                "primary_key": key,
                "column": column,
                "source_value": source_value,
                "database_value": database_value,
                "issue": issue,
            })

    for key in sorted(missing_keys):

        add_example(
            key,
            primary_key,
            key,
            None,
            "Missing database record",
        )

    for key in sorted(unexpected_keys):

        add_example(
            key,
            primary_key,
            None,
            key,
            "Unexpected database record",
        )

    for key in sorted(common_keys):

        source_row = source_index[key]

        database_row = database_index[key]

        if source_row == database_row:
            continue

        mismatched_records += 1

        for column, source_value, database_value in zip(
            column_names,
            source_row,
            database_row,
            strict=True,
        ):

            if source_value != database_value:

                mismatched_values += 1

                add_example(
                    key,
                    column,
                    source_value,
                    database_value,
                    "Attribute mismatch",
                )

    passed = (
        not missing_keys
        and not unexpected_keys
        and mismatched_records == 0
    )

    result = {
        "schema": TABLE_SCHEMAS[table_name],
        "table": table_name,
        "source_rows": len(source_records),
        "database_rows": len(database_records),
        "record_difference": (
            len(database_records)
            - len(source_records)
        ),
        "matched_keys": len(common_keys),
        "missing_records": len(missing_keys),
        "unexpected_records": len(unexpected_keys),
        "mismatched_records": mismatched_records,
        "mismatched_values": mismatched_values,
        "status": "PASS" if passed else "FAIL",
    }

    return result, examples


def validate_table(
    connection,
    table_name,
):
    """Perform full source-to-database reconciliation for one table."""

    definitions = get_column_definitions(
        connection,
        table_name,
    )

    column_names = [
        column["column_name"]
        for column in definitions
    ]

    source = pd.read_csv(
        SOURCE_DIR / f"{table_name}.csv",
        dtype=str,
        keep_default_na=False,
    )

    source_records = convert_batch(
        source[column_names].itertuples(
            index=False,
            name=None,
        ),
        definitions,
    )

    database_records = fetch_database_records(
        connection,
        table_name,
        column_names,
    )

    result, examples = compare_records(
        source_records=source_records,
        database_records=database_records,
        column_names=column_names,
        primary_key=PRIMARY_KEYS[table_name],
        table_name=table_name,
    )

    # Prepare database data for the existing pandas integrity validator.
    # Exact decimal comparison has already been performed above.

    database_dataframe = pd.DataFrame.from_records(
        database_records,
        columns=column_names,
    )

    for definition in definitions:

        column = definition["column_name"]
        data_type = definition["data_type"]

        if data_type in {
            "decimal",
            "numeric",
            "tinyint",
            "smallint",
            "int",
            "bigint",
        }:

            database_dataframe[column] = pd.to_numeric(
                database_dataframe[column],
                errors="raise",
            )

        elif data_type == "date":

            database_dataframe[column] = (
                database_dataframe[column].map(
                    lambda value:
                    value.isoformat()
                    if value is not None
                    else None
                )
            )

    return result, examples, database_dataframe


def run_sql_validation(connection):
    """Execute SQL-based database business validation."""

    query = SQL_VALIDATION_FILE.read_text(
        encoding="utf-8-sig"
    )

    report = fetch_query(
        connection,
        query,
    )

    if len(report) != EXPECTED_SQL_CHECKS:

        raise RuntimeError(
            f"Expected {EXPECTED_SQL_CHECKS} SQL checks, "
            f"received {len(report)}."
        )

    if report["check_name"].duplicated().any():

        raise RuntimeError(
            "Duplicate SQL validation check names."
        )

    return report


def get_financial_summary(connection):
    """Calculate management financial KPIs directly in SQL Server."""

    query = """
        WITH SalesTotals AS (
            SELECT
                SUM(revenue_lkr) AS revenue_lkr,
                SUM(cogs_lkr) AS cogs_lkr,
                SUM(gross_profit_lkr) AS gross_profit_lkr
            FROM sales.sales_invoices
        ),
        FreightTotals AS (
            SELECT
                SUM(freight_cost_lkr) AS freight_cost_lkr
            FROM logistics.shipments
        ),
        ExpenseTotals AS (
            SELECT
                SUM(expense_amount_lkr) AS operating_expenses_lkr
            FROM finance.operating_expenses
        ),
        ProductionTotals AS (
            SELECT
                SUM(production_loss_lkr) AS production_loss_lkr
            FROM production.production_orders
        ),
        BudgetTotals AS (
            SELECT
                SUM(budget_amount_lkr) AS budget_lkr
            FROM finance.department_budgets
        )
        SELECT
            s.revenue_lkr,
            s.cogs_lkr,
            s.gross_profit_lkr,
            f.freight_cost_lkr,
            e.operating_expenses_lkr,
            p.production_loss_lkr,
            b.budget_lkr,
            s.gross_profit_lkr
                - f.freight_cost_lkr
                - e.operating_expenses_lkr
                - p.production_loss_lkr
                AS operating_profit_lkr,
            e.operating_expenses_lkr
                - b.budget_lkr
                AS budget_variance_lkr
        FROM SalesTotals AS s
        CROSS JOIN FreightTotals AS f
        CROSS JOIN ExpenseTotals AS e
        CROSS JOIN ProductionTotals AS p
        CROSS JOIN BudgetTotals AS b;
    """

    report = fetch_query(
        connection,
        query,
    )

    return report.iloc[0].to_dict()


def sum_source_decimal(
    table_name,
    column_name,
):
    """Calculate exact monetary totals from source CSV files."""

    source = pd.read_csv(
        SOURCE_DIR / f"{table_name}.csv",
        usecols=[column_name],
        dtype=str,
        keep_default_na=False,
    )

    return sum(
        (
            Decimal(value)
            for value in source[column_name]
        ),
        Decimal("0"),
    )


def get_source_financial_summary():
    """Calculate equivalent financial KPIs from validated sources."""

    revenue = sum_source_decimal(
        "sales_invoices",
        "revenue_lkr",
    )

    cogs = sum_source_decimal(
        "sales_invoices",
        "cogs_lkr",
    )

    gross_profit = sum_source_decimal(
        "sales_invoices",
        "gross_profit_lkr",
    )

    freight = sum_source_decimal(
        "shipments",
        "freight_cost_lkr",
    )

    expenses = sum_source_decimal(
        "operating_expenses",
        "expense_amount_lkr",
    )

    production_loss = sum_source_decimal(
        "production_orders",
        "production_loss_lkr",
    )

    budget = sum_source_decimal(
        "department_budgets",
        "budget_amount_lkr",
    )

    return {
        "revenue_lkr": revenue,
        "cogs_lkr": cogs,
        "gross_profit_lkr": gross_profit,
        "freight_cost_lkr": freight,
        "operating_expenses_lkr": expenses,
        "production_loss_lkr": production_loss,
        "budget_lkr": budget,
        "operating_profit_lkr": (
            gross_profit
            - freight
            - expenses
            - production_loss
        ),
        "budget_variance_lkr": (
            expenses - budget
        ),
    }


def reconcile_financial_metrics(
    source_metrics,
    database_metrics,
):
    """Compare exact source and database financial totals."""

    if set(source_metrics) != set(database_metrics):

        raise ValueError(
            "Financial metric definitions do not match."
        )

    results = []

    for metric, source_value in source_metrics.items():

        database_value = database_metrics[metric]

        difference = database_value - source_value

        results.append({
            "metric": metric,
            "source_value_lkr": source_value,
            "database_value_lkr": database_value,
            "difference_lkr": difference,
            "status": (
                "PASS"
                if difference == 0
                else "FAIL"
            ),
        })

    return pd.DataFrame(results)


def validate_operational_database():
    """Execute the complete operational database quality gate."""

    start_time = perf_counter()

    source_counts = validate_source_readiness()

    table_results = []
    mismatch_examples = []
    database_tables = {}

    with database_connection() as connection:

        for position, table_name in enumerate(
            TABLE_SCHEMAS,
            start=1,
        ):

            result, examples, dataframe = validate_table(
                connection,
                table_name,
            )

            if result["source_rows"] != source_counts[table_name]:

                raise RuntimeError(
                    f"Source changed during validation: {table_name}"
                )

            table_results.append(result)

            mismatch_examples.extend(examples)

            database_tables[table_name] = dataframe

            print(
                f"[{position:02d}/{len(TABLE_SCHEMAS)}] "
                f"{table_name:<30} "
                f"{result['database_rows']:>9,} records "
                f"{result['status']}"
            )

        sql_report = run_sql_validation(
            connection
        )

        database_financials = get_financial_summary(
            connection
        )

    # Reuse the existing Phase 03 integrity validator
    # against data retrieved from SQL Server.

    integrity_report = IntegrityValidator(
        database_tables
    ).run()

    source_financials = get_source_financial_summary()

    financial_report = reconcile_financial_metrics(
        source_financials,
        database_financials,
    )

    table_report = pd.DataFrame(
        table_results
    )

    mismatch_report = pd.DataFrame(
        mismatch_examples,
        columns=[
            "table",
            "primary_key",
            "column",
            "source_value",
            "database_value",
            "issue",
        ],
    )

    source_records = int(
        table_report["source_rows"].sum()
    )

    database_records = int(
        table_report["database_rows"].sum()
    )

    table_failures = int(
        table_report["status"].ne("PASS").sum()
    )

    sql_failures = int(
        sql_report["status"].ne("PASS").sum()
    )

    integrity_failures = int(
        integrity_report["status"].ne("PASS").sum()
    )

    financial_failures = int(
        financial_report["status"].ne("PASS").sum()
    )

    ready = (
        len(table_report) == len(TABLE_SCHEMAS)
        and source_records == EXPECTED_RECORDS
        and database_records == EXPECTED_RECORDS
        and table_failures == 0
        and sql_failures == 0
        and len(integrity_report) == 117
        and integrity_failures == 0
        and financial_failures == 0
    )

    summary = {
        "validated_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "tables_checked": len(table_report),
        "source_records": source_records,
        "database_records": database_records,
        "record_difference": (
            database_records - source_records
        ),
        "missing_records": int(
            table_report["missing_records"].sum()
        ),
        "unexpected_records": int(
            table_report["unexpected_records"].sum()
        ),
        "mismatched_records": int(
            table_report["mismatched_records"].sum()
        ),
        "mismatched_values": int(
            table_report["mismatched_values"].sum()
        ),
        "table_failures": table_failures,
        "sql_checks": len(sql_report),
        "sql_failures": sql_failures,
        "integrity_checks": len(integrity_report),
        "integrity_failures": integrity_failures,
        "financial_checks": len(financial_report),
        "financial_failures": financial_failures,
        "duration_seconds": round(
            perf_counter() - start_time,
            3,
        ),
        "readiness_status": (
            "READY" if ready else "NOT_READY"
        ),
    }

    return {
        "table_reconciliation": table_report,
        "attribute_mismatch_examples": mismatch_report,
        "sql_validation": sql_report,
        "database_integrity": integrity_report,
        "financial_reconciliation": financial_report,
        "summary": summary,
    }


def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    readiness_path = (
        OUTPUT_DIR
        / "database_readiness.json"
    )

    # Invalidate an earlier readiness result before starting
    # a new validation run.

    readiness_path.write_text(
        json.dumps(
            {"readiness_status": "NOT_READY"},
            indent=4,
        ),
        encoding="utf-8",
    )

    results = validate_operational_database()

    summary = results.pop("summary")

    for report_name, report in results.items():

        report.to_csv(
            OUTPUT_DIR / f"{report_name}.csv",
            index=False,
        )

    readiness_path.write_text(
        json.dumps(
            summary,
            indent=4,
        ),
        encoding="utf-8",
    )

    print("\nSQL business validation")

    print(
        results["sql_validation"]
        .to_string(index=False)
    )

    print("\nFinancial reconciliation")

    print(
        results["financial_reconciliation"]
        .to_string(index=False)
    )

    print("\nDatabase validation summary")

    for key, value in summary.items():

        label = key.replace("_", " ").title()

        print(f"{label:<28}: {value}")

    print(
        f"\nReports exported to: {OUTPUT_DIR}"
    )

    if summary["readiness_status"] != "READY":

        print("\nOperational database validation: FAIL")

        raise SystemExit(1)

    print("\nOperational database validation: PASS")


if __name__ == "__main__":
    main()