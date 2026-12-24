"""Integration tests for the operational SQL Server database."""

from src.config.settings import OPERATIONAL_DATABASE

from src.database.connection import (
    check_database_connection,
    database_connection,
)

from src.database.table_registry import TABLE_SCHEMAS


def test_operational_database_connection():

    information = check_database_connection()

    assert (
        information["database_name"]
        == OPERATIONAL_DATABASE
    )

    assert information["server_name"]
    assert information["product_version"]


def test_operational_table_registry():
    """Verify the registered operational ERP tables."""

    operational_schemas = sorted(
        set(TABLE_SCHEMAS.values())
    )

    placeholders = ", ".join(
        "?" for _ in operational_schemas
    )

    query = f"""
        SELECT
            s.name AS schema_name,
            t.name AS table_name

        FROM sys.tables AS t

        INNER JOIN sys.schemas AS s
            ON t.schema_id = s.schema_id

        WHERE t.is_ms_shipped = 0

          AND s.name IN ({placeholders});
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                query,
                operational_schemas,
            )

            actual_tables = {
                (row[0], row[1])
                for row in cursor.fetchall()
            }

        finally:

            cursor.close()

    expected_tables = {
        (schema, table)
        for table, schema in TABLE_SCHEMAS.items()
    }

    assert actual_tables == expected_tables, (
        f"Missing operational tables: "
        f"{expected_tables - actual_tables}; "
        f"Unexpected operational tables: "
        f"{actual_tables - expected_tables}"
    )


def test_parameterized_query():

    with database_connection() as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(
                "SELECT CAST(? AS INT) AS test_value;",
                (42,),
            )

            result = cursor.fetchone()

        finally:
            cursor.close()

    assert result[0] == 42