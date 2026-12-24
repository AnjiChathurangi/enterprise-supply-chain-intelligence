"""Dependency-aware bulk loading of validated ERP data into SQL Server."""

import json
import logging

from datetime import datetime, timezone
from time import perf_counter

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR

from src.database.connection import database_connection

from src.database.table_registry import TABLE_SCHEMAS

from src.database.dependency_resolver import (
    get_table_loading_order,
)

from src.database.type_converter import convert_batch

from src.database.schema_manager import (
    validate_schema_compatibility,
)


SOURCE_DIR = PROCESSED_DATA_DIR / "validated"

OUTPUT_DIR = PROCESSED_DATA_DIR / "ingestion"

BATCH_SIZE = 5000

EXPECTED_RECORDS = 618090

LOGGER = logging.getLogger(__name__)


def qualified_table_name(table_name):
    """Return a trusted, schema-qualified SQL table name."""

    schema_name = TABLE_SCHEMAS[table_name]

    return f"[{schema_name}].[{table_name}]"


def validate_source_readiness():
    """Confirm that the validated ERP dataset is ready for ingestion."""

    readiness_path = (
        PROCESSED_DATA_DIR
        / "validation"
        / "data_readiness.json"
    )

    if not readiness_path.exists():

        raise FileNotFoundError(
            f"Data readiness report not found: {readiness_path}"
        )

    with readiness_path.open(
        "r",
        encoding="utf-8",
    ) as file:

        readiness = json.load(file)

    # Verify the existing Phase 04 data quality gate.

    if readiness.get("readiness_status") != "READY":

        raise RuntimeError(
            "ERP dataset has not passed the data quality gate."
        )

    # Verify individual data quality indicators.

    quality_checks = {
        "Integrity failures": (
            readiness.get("integrity_failures") == 0
        ),
        "Coverage failures": (
            readiness.get("coverage_failures") == 0
        ),
        "Remaining profile issues": (
            readiness.get("remaining_profile_issues") == 0
        ),
        "Record count reconciliation": (
            readiness.get("record_count_reconciled") is True
        ),
        "Validated table count": (
            readiness.get("tables") == len(TABLE_SCHEMAS)
        ),
        "Validated record count": (
            readiness.get("validated_records") == EXPECTED_RECORDS
        ),
    }

    failed_checks = [
        name
        for name, passed in quality_checks.items()
        if not passed
    ]

    if failed_checks:

        raise RuntimeError(
            f"Data readiness checks failed: {failed_checks}"
        )

    # Verify that all validated source files exist.

    missing_files = [
        table
        for table in TABLE_SCHEMAS
        if not (SOURCE_DIR / f"{table}.csv").exists()
    ]

    if missing_files:

        raise FileNotFoundError(
            f"Missing validated tables: {missing_files}"
        )

    # Verify source-to-database schema compatibility.

    report, issues = validate_schema_compatibility()

    if not issues.empty:

        raise RuntimeError(
            "Source-to-database schema compatibility failed.\n"
            + issues.to_string(index=False)
        )

    if (
        len(report) != len(TABLE_SCHEMAS)
        or set(report["table"]) != set(TABLE_SCHEMAS)
        or not report["status"].eq("PASS").all()
    ):

        raise RuntimeError(
            "Unexpected or incompatible validated source tables."
        )

    source_counts = {
        row.table: int(row.source_rows)
        for row in report.itertuples(index=False)
    }

    total_records = sum(source_counts.values())

    if total_records != EXPECTED_RECORDS:

        raise RuntimeError(
            f"Expected {EXPECTED_RECORDS:,} records, "
            f"but found {total_records:,}."
        )

    LOGGER.info(
        "All Phase 04 data readiness checks passed."
    )

    LOGGER.info(
        "Source readiness verified: %s tables, %s records.",
        len(source_counts),
        f"{total_records:,}",
    )

    return source_counts


def get_column_definitions(connection, table_name):
    """Retrieve SQL column definitions in their declared order."""

    schema_name = TABLE_SCHEMAS[table_name]

    query = """
        SELECT
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = ?
          AND TABLE_NAME = ?
        ORDER BY ORDINAL_POSITION;
    """

    cursor = connection.cursor()

    try:

        cursor.execute(
            query,
            (schema_name, table_name),
        )

        definitions = [
            {
                "column_name": row[0],
                "data_type": row[1],
                "nullable": row[2] == "YES",
            }
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()

    if not definitions:

        raise RuntimeError(
            f"No column definitions found for {table_name}."
        )

    return definitions


def get_table_row_count(connection, table_name):
    """Return the exact number of records in a database table."""

    cursor = connection.cursor()

    try:

        cursor.execute(
            f"SELECT COUNT_BIG(*) "
            f"FROM {qualified_table_name(table_name)};"
        )

        return int(cursor.fetchone()[0])

    finally:
        cursor.close()


def acquire_ingestion_lock(connection):
    """Prevent concurrent executions of this ingestion pipeline."""

    query = """
        DECLARE @result INT;

        EXEC @result = sys.sp_getapplock
            @Resource = N'IM_ERP_INITIAL_LOAD',
            @LockMode = 'Exclusive',
            @LockOwner = 'Transaction',
            @LockTimeout = 0;

        SELECT @result;
    """

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        result = int(cursor.fetchone()[0])

        if result < 0:

            raise RuntimeError(
                f"Unable to acquire ingestion lock: {result}"
            )

    finally:
        cursor.close()


def verify_empty_database(connection):
    """Prevent accidental duplicate loading or destructive replacement."""

    populated_tables = {}

    for table_name in TABLE_SCHEMAS:

        count = get_table_row_count(
            connection,
            table_name,
        )

        if count > 0:
            populated_tables[table_name] = count

    if populated_tables:

        raise RuntimeError(
            "Initial loading requires empty operational tables. "
            f"Existing records detected: {populated_tables}"
        )


def verify_database_constraints(connection):
    """Ensure foreign key and CHECK constraints remain enabled and trusted."""

    query = """
        SELECT name
        FROM sys.foreign_keys
        WHERE is_disabled = 1
           OR is_not_trusted = 1

        UNION ALL

        SELECT name
        FROM sys.check_constraints
        WHERE is_disabled = 1
           OR is_not_trusted = 1;
    """

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        invalid_constraints = [
            row[0]
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()

    if invalid_constraints:

        raise RuntimeError(
            "Disabled or untrusted constraints detected: "
            f"{invalid_constraints}"
        )


def load_table(
    connection,
    table_name,
    expected_rows,
    batch_size=BATCH_SIZE,
):
    """Load one ERP table using parameterized batch insertion."""

    start_time = perf_counter()

    definitions = get_column_definitions(
        connection,
        table_name,
    )

    column_names = [
        column["column_name"]
        for column in definitions
    ]

    sql_columns = ", ".join(
        f"[{column}]"
        for column in column_names
    )

    placeholders = ", ".join(
        "?"
        for _ in column_names
    )

    insert_query = (
        f"INSERT INTO {qualified_table_name(table_name)} "
        f"({sql_columns}) "
        f"VALUES ({placeholders});"
    )

    source_path = SOURCE_DIR / f"{table_name}.csv"

    inserted_rows = 0

    batch_count = 0

    cursor = connection.cursor()

    try:

        cursor.fast_executemany = True

        with pd.read_csv(
            source_path,
            dtype=str,
            keep_default_na=False,
            chunksize=batch_size,
        ) as reader:

            for batch in reader:

                batch_count += 1

                ordered_batch = batch[column_names]

                records = convert_batch(
                    ordered_batch.itertuples(
                        index=False,
                        name=None,
                    ),
                    definitions,
                )

                try:

                    cursor.executemany(
                        insert_query,
                        records,
                    )

                except Exception as exc:

                    raise RuntimeError(
                        f"Insertion failed for "
                        f"{qualified_table_name(table_name)}, "
                        f"batch {batch_count}, "
                        f"source rows {inserted_rows + 1:,} to "
                        f"{inserted_rows + len(records):,}."
                    ) from exc

                inserted_rows += len(records)

    finally:
        cursor.close()

    database_rows = get_table_row_count(
        connection,
        table_name,
    )

    if not (
        expected_rows
        == inserted_rows
        == database_rows
    ):

        raise RuntimeError(
            f"Record reconciliation failed for {table_name}: "
            f"expected={expected_rows}, "
            f"inserted={inserted_rows}, "
            f"database={database_rows}."
        )

    duration = perf_counter() - start_time

    return {
        "schema": TABLE_SCHEMAS[table_name],
        "table": table_name,
        "source_rows": expected_rows,
        "inserted_rows": inserted_rows,
        "database_rows": database_rows,
        "difference": database_rows - expected_rows,
        "batches": batch_count,
        "duration_seconds": round(duration, 3),
        "records_per_second": round(
            inserted_rows / duration,
            2,
        ) if duration > 0 else 0,
        "status": "PASS",
    }


def load_operational_database(batch_size=BATCH_SIZE):
    """Load the complete ERP dataset in one database transaction."""

    if batch_size <= 0:

        raise ValueError(
            "Batch size must be greater than zero."
        )

    start_time = perf_counter()

    started_at = datetime.now(
        timezone.utc
    ).isoformat()

    source_counts = validate_source_readiness()

    results = []

    with database_connection() as connection:

        acquire_ingestion_lock(connection)

        verify_empty_database(connection)

        verify_database_constraints(connection)

        loading_order = get_table_loading_order(
            connection
        )

        LOGGER.info(
            "Dependency-safe loading order established."
        )

        for position, table_name in enumerate(
            loading_order,
            start=1,
        ):

            LOGGER.info(
                "[%02d/%02d] Loading %s",
                position,
                len(loading_order),
                qualified_table_name(table_name),
            )

            result = load_table(
                connection=connection,
                table_name=table_name,
                expected_rows=source_counts[table_name],
                batch_size=batch_size,
            )

            result["loading_position"] = position

            results.append(result)

            LOGGER.info(
                "Loaded %s records in %.3f seconds.",
                f"{result['inserted_rows']:,}",
                result["duration_seconds"],
            )

        total_inserted = sum(
            result["inserted_rows"]
            for result in results
        )

        total_database = sum(
            result["database_rows"]
            for result in results
        )

        if not (
            total_inserted
            == total_database
            == EXPECTED_RECORDS
        ):

            raise RuntimeError(
                "Final ingestion reconciliation failed."
            )

        verify_database_constraints(connection)

        LOGGER.info(
            "All tables reconciled. Committing transaction."
        )

    # The connection context manager has committed successfully.

    duration = perf_counter() - start_time

    report = pd.DataFrame(results)

    summary = {
        "started_at": started_at,
        "completed_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "tables_loaded": len(report),
        "source_records": sum(source_counts.values()),
        "inserted_records": total_inserted,
        "database_records": total_database,
        "record_difference": (
            total_database - sum(source_counts.values())
        ),
        "batch_size": batch_size,
        "total_batches": int(report["batches"].sum()),
        "duration_seconds": round(duration, 3),
        "records_per_second": round(
            total_inserted / duration,
            2,
        ),
        "transaction_status": "COMMITTED",
        "status": "PASS",
    }

    return report, summary


def main():
    """Execute ingestion and export the reconciliation reports."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s | "
            "%(levelname)s | "
            "%(message)s"
        ),
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                OUTPUT_DIR / "ingestion.log",
                encoding="utf-8",
            ),
        ],
    )

    try:

        report, summary = load_operational_database()

    except Exception:

        LOGGER.exception(
            "Ingestion failed. Inspect the original error "
            "and transaction status before retrying."
        )

        raise

    try:

        report.to_csv(
            OUTPUT_DIR / "table_ingestion_report.csv",
            index=False,
        )

        with (
            OUTPUT_DIR / "ingestion_summary.json"
        ).open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                summary,
                file,
                indent=4,
            )

    except OSError:

        LOGGER.exception(
            "Database transaction committed successfully, "
            "but report export failed. Do not reload the data."
        )

        raise

    print("\nTable ingestion results")

    print(
        report[
            [
                "schema",
                "table",
                "source_rows",
                "database_rows",
                "difference",
                "duration_seconds",
                "status",
            ]
        ].to_string(index=False)
    )

    print("\nIngestion summary")

    for key, value in summary.items():

        label = key.replace("_", " ").title()

        print(f"{label:<25}: {value}")

    print("\nOperational database ingestion: PASS")


if __name__ == "__main__":
    main()