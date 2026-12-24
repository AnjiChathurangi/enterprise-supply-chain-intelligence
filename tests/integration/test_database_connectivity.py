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

    query = """
        SELECT
            s.name AS schema_name,
            t.name AS table_name
        FROM sys.tables AS t
        INNER JOIN sys.schemas AS s
            ON t.schema_id = s.schema_id
        WHERE t.is_ms_shipped = 0;
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(query)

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

    assert actual_tables == expected_tables
    assert len(actual_tables) == 33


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