"""Integration tests for the warehouse database foundation."""

import pyodbc
import pytest

from src.config.settings import (
    OPERATIONAL_DATABASE,
    WAREHOUSE_DATABASE,
)

from src.database.connection import get_connection


EXPECTED_SCHEMAS = {
    "staging",
    "dim",
    "fact",
    "ref",
    "etl",
    "reporting",
}


EXPECTED_ETL_TABLES = {
    "BatchExecution",
    "TableLoadExecution",
    "LoadWatermark",
    "ErrorLog",
}


@pytest.fixture
def connection():
    """Provide an isolated warehouse database connection."""

    conn = get_connection(
        database=WAREHOUSE_DATABASE,
        autocommit=False,
    )

    try:
        yield conn

    finally:
        conn.rollback()
        conn.close()


def insert_batch(cursor):
    """Create a temporary test batch."""

    cursor.execute(
        """
        INSERT INTO etl.BatchExecution
        (
            BatchName,
            LoadType
        )

        OUTPUT INSERTED.BatchID

        VALUES (?, ?);
        """,
        "Warehouse integration test",
        "FULL",
    )

    return cursor.fetchone()[0]


def insert_table_load(cursor, batch_id):
    """Create a temporary table load execution."""

    cursor.execute(
        """
        INSERT INTO etl.TableLoadExecution
        (
            BatchID,
            SourceTable,
            TargetTable
        )

        OUTPUT INSERTED.TableLoadID

        VALUES (?, ?, ?);
        """,
        batch_id,
        "master.suppliers",
        "dim.Supplier",
    )

    return cursor.fetchone()[0]


# ======================================================
# DATABASE CONNECTIVITY AND CONFIGURATION
# ======================================================


def test_warehouse_database_connection(connection):

    cursor = connection.cursor()

    cursor.execute("SELECT DB_NAME();")

    database_name = cursor.fetchone()[0]

    assert database_name == WAREHOUSE_DATABASE


def test_operational_and_warehouse_databases_are_separate(
    connection,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            DB_ID(?),
            DB_ID(?);
        """,
        OPERATIONAL_DATABASE,
        WAREHOUSE_DATABASE,
    )

    operational_id, warehouse_id = cursor.fetchone()

    assert operational_id is not None
    assert warehouse_id is not None
    assert operational_id != warehouse_id


def test_warehouse_database_configuration(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            state_desc,
            compatibility_level,
            recovery_model_desc,
            is_auto_close_on,
            is_auto_shrink_on,
            is_auto_create_stats_on,
            is_auto_update_stats_on,
            is_query_store_on

        FROM sys.databases

        WHERE name = ?;
        """,
        WAREHOUSE_DATABASE,
    )

    row = cursor.fetchone()

    assert row is not None

    assert tuple(row) == (
        "ONLINE",
        160,
        "SIMPLE",
        False,
        False,
        True,
        True,
        True,
    )


def test_database_collation_matches_source(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            name,
            collation_name

        FROM sys.databases

        WHERE name IN (?, ?);
        """,
        OPERATIONAL_DATABASE,
        WAREHOUSE_DATABASE,
    )

    collations = {
        row[0]: row[1]
        for row in cursor.fetchall()
    }

    assert (
        collations[OPERATIONAL_DATABASE]
        == collations[WAREHOUSE_DATABASE]
    )


def test_query_store_configuration(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            actual_state_desc,
            max_storage_size_mb

        FROM sys.database_query_store_options;
        """
    )

    state, maximum_storage = cursor.fetchone()

    assert state == "READ_WRITE"
    assert maximum_storage == 100


# ======================================================
# SCHEMA AND TABLE VALIDATION
# ======================================================


def test_required_warehouse_schemas(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.schemas;
        """
    )

    actual_schemas = {
        row[0]
        for row in cursor.fetchall()
    }

    assert EXPECTED_SCHEMAS.issubset(actual_schemas)


def test_etl_control_tables(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT t.name

        FROM sys.tables AS t

        INNER JOIN sys.schemas AS s
            ON t.schema_id = s.schema_id

        WHERE s.name = 'etl';
        """
    )

    actual_tables = {
        row[0]
        for row in cursor.fetchall()
    }

    assert EXPECTED_ETL_TABLES.issubset(actual_tables)


@pytest.mark.parametrize(
    "table_name",
    sorted(EXPECTED_ETL_TABLES),
)
def test_etl_table_primary_key(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT COUNT(*)

        FROM sys.key_constraints

        WHERE parent_object_id = OBJECT_ID(?)
        AND type = 'PK';
        """,
        f"etl.{table_name}",
    )

    assert cursor.fetchone()[0] == 1


def test_etl_foreign_keys_are_enabled_and_trusted(
    connection,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            name,
            is_disabled,
            is_not_trusted

        FROM sys.foreign_keys

        WHERE SCHEMA_NAME(schema_id) = 'etl';
        """
    )

    foreign_keys = cursor.fetchall()

    expected_names = {
        "FK_TableLoadExecution_Batch",
        "FK_LoadWatermark_Batch",
        "FK_ErrorLog_Batch",
        "FK_ErrorLog_TableLoad",
    }

    actual_names = {
        row[0]
        for row in foreign_keys
    }

    assert expected_names.issubset(actual_names)

    assert all(
        not row[1] and not row[2]
        for row in foreign_keys
    )


def test_etl_check_constraints_are_enabled_and_trusted(
    connection,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            name,
            is_disabled,
            is_not_trusted

        FROM sys.check_constraints

        WHERE SCHEMA_NAME(schema_id) = 'etl';
        """
    )

    constraints = cursor.fetchall()

    assert len(constraints) >= 11

    assert all(
        not row[1] and not row[2]
        for row in constraints
    )


def test_etl_monitoring_indexes(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT i.name

        FROM sys.indexes AS i

        INNER JOIN sys.tables AS t
            ON i.object_id = t.object_id

        INNER JOIN sys.schemas AS s
            ON t.schema_id = s.schema_id

        WHERE s.name = 'etl'
        AND i.is_disabled = 0;
        """
    )

    actual_indexes = {
        row[0]
        for row in cursor.fetchall()
    }

    expected_indexes = {
        "IX_BatchExecution_StatusStartedAt",
        "IX_TableLoadExecution_BatchStatus",
        "IX_ErrorLog_BatchErrorAt",
    }

    assert expected_indexes.issubset(actual_indexes)


# ======================================================
# ETL BATCH EXECUTION BEHAVIOR
# ======================================================


def test_create_etl_batch(connection):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    cursor.execute(
        """
        SELECT
            BatchName,
            LoadType,
            ExecutionStatus,
            CompletedAtUTC,
            RecordsExtracted,
            RecordsInserted,
            RecordsUpdated,
            RecordsUnchanged,
            RecordsRejected

        FROM etl.BatchExecution

        WHERE BatchID = ?;
        """,
        batch_id,
    )

    row = cursor.fetchone()

    assert batch_id > 0

    assert tuple(row) == (
        "Warehouse integration test",
        "FULL",
        "RUNNING",
        None,
        0,
        0,
        0,
        0,
        0,
    )


def test_complete_etl_batch(connection):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    cursor.execute(
        """
        UPDATE etl.BatchExecution

        SET
            ExecutionStatus = 'SUCCESS',
            CompletedAtUTC = SYSUTCDATETIME(),
            RecordsExtracted = 40,
            RecordsInserted = 40

        WHERE BatchID = ?;
        """,
        batch_id,
    )

    cursor.execute(
        """
        SELECT
            ExecutionStatus,
            RecordsExtracted,
            RecordsInserted,
            CompletedAtUTC

        FROM etl.BatchExecution

        WHERE BatchID = ?;
        """,
        batch_id,
    )

    row = cursor.fetchone()

    assert row[0] == "SUCCESS"
    assert row[1] == 40
    assert row[2] == 40
    assert row[3] is not None


@pytest.mark.parametrize(
    "load_type",
    ["INVALID", "APPEND"],
)
def test_invalid_batch_load_type_is_rejected(
    connection,
    load_type,
):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.BatchExecution
            (
                BatchName,
                LoadType
            )

            VALUES (?, ?);
            """,
            "Invalid batch",
            load_type,
        )


def test_negative_batch_record_count_is_rejected(
    connection,
):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.BatchExecution
            (
                BatchName,
                LoadType,
                RecordsInserted
            )

            VALUES (?, ?, ?);
            """,
            "Invalid record count",
            "FULL",
            -1,
        )


def test_completed_batch_requires_completion_timestamp(
    connection,
):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            UPDATE etl.BatchExecution

            SET ExecutionStatus = 'SUCCESS'

            WHERE BatchID = ?;
            """,
            batch_id,
        )


# ======================================================
# TABLE LOAD EXECUTION BEHAVIOR
# ======================================================


def test_create_table_load_execution(connection):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    table_load_id = insert_table_load(
        cursor,
        batch_id,
    )

    cursor.execute(
        """
        SELECT
            BatchID,
            SourceTable,
            TargetTable,
            ExecutionStatus

        FROM etl.TableLoadExecution

        WHERE TableLoadID = ?;
        """,
        table_load_id,
    )

    assert tuple(cursor.fetchone()) == (
        batch_id,
        "master.suppliers",
        "dim.Supplier",
        "RUNNING",
    )


def test_orphan_table_load_is_rejected(connection):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.TableLoadExecution
            (
                BatchID,
                SourceTable,
                TargetTable
            )

            VALUES (?, ?, ?);
            """,
            -1,
            "master.suppliers",
            "dim.Supplier",
        )


# ======================================================
# WATERMARK MANAGEMENT
# ======================================================


def test_create_hash_comparison_watermark(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO etl.LoadWatermark
        (
            SourceTable,
            TargetTable,
            ChangeDetectionStrategy
        )

        OUTPUT INSERTED.WatermarkID

        VALUES (?, ?, ?);
        """,
        "test.master.suppliers",
        "test.dim.Supplier",
        "HASH_COMPARISON",
    )

    watermark_id = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT
            ChangeDetectionStrategy,
            WatermarkColumn,
            LastSuccessfulWatermark,
            LastSuccessfulBatchID

        FROM etl.LoadWatermark

        WHERE WatermarkID = ?;
        """,
        watermark_id,
    )

    assert tuple(cursor.fetchone()) == (
        "HASH_COMPARISON",
        None,
        None,
        None,
    )


def test_duplicate_watermark_is_rejected(connection):

    cursor = connection.cursor()

    query = """
        INSERT INTO etl.LoadWatermark
        (
            SourceTable,
            TargetTable,
            ChangeDetectionStrategy
        )

        VALUES (?, ?, ?);
    """

    parameters = (
        "test.master.suppliers",
        "test.dim.Supplier",
        "HASH_COMPARISON",
    )

    cursor.execute(query, *parameters)

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(query, *parameters)


def test_date_watermark_requires_column(connection):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.LoadWatermark
            (
                SourceTable,
                TargetTable,
                ChangeDetectionStrategy
            )

            VALUES (?, ?, ?);
            """,
            "test.sales.sales_orders",
            "test.fact.SalesOrder",
            "DATE_WATERMARK",
        )


# ======================================================
# ERROR LOGGING
# ======================================================


def test_create_etl_error_log(connection):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    table_load_id = insert_table_load(
        cursor,
        batch_id,
    )

    cursor.execute(
        """
        INSERT INTO etl.ErrorLog
        (
            BatchID,
            TableLoadID,
            SourceTable,
            SourceRecordID,
            ErrorCategory,
            ErrorMessage,
            SourceRecordDetails
        )

        OUTPUT INSERTED.ErrorID

        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        batch_id,
        table_load_id,
        "master.suppliers",
        "SUP001",
        "DATA_VALIDATION",
        "Example validation failure",
        '{"supplier_id": "SUP001"}',
    )

    error_id = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT
            BatchID,
            TableLoadID,
            ErrorCategory,
            ISJSON(SourceRecordDetails)

        FROM etl.ErrorLog

        WHERE ErrorID = ?;
        """,
        error_id,
    )

    assert tuple(cursor.fetchone()) == (
        batch_id,
        table_load_id,
        "DATA_VALIDATION",
        1,
    )


def test_invalid_error_json_is_rejected(connection):

    cursor = connection.cursor()

    batch_id = insert_batch(cursor)

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.ErrorLog
            (
                BatchID,
                ErrorCategory,
                ErrorMessage,
                SourceRecordDetails
            )

            VALUES (?, ?, ?, ?);
            """,
            batch_id,
            "DATA_VALIDATION",
            "Invalid JSON example",
            "This is not JSON",
        )


def test_error_log_rejects_mismatched_batch(
    connection,
):

    cursor = connection.cursor()

    first_batch_id = insert_batch(cursor)
    second_batch_id = insert_batch(cursor)

    table_load_id = insert_table_load(
        cursor,
        first_batch_id,
    )

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO etl.ErrorLog
            (
                BatchID,
                TableLoadID,
                ErrorCategory,
                ErrorMessage
            )

            VALUES (?, ?, ?, ?);
            """,
            second_batch_id,
            table_load_id,
            "RELATIONSHIP_ERROR",
            "Mismatched batch and table load",
        )