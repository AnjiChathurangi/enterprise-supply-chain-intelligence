"""Centralized SQL Server connection and transaction management."""

from contextlib import contextmanager

import pyodbc

from src.config.settings import (
    SQL_SERVER,
    SQL_DRIVER,
    OPERATIONAL_DATABASE,
)


class DatabaseConnectionError(ConnectionError):
    """Raised when a SQL Server connection cannot be established."""


def build_connection_string(
    database: str = OPERATIONAL_DATABASE,
) -> str:
    """Build a Windows-authenticated SQL Server connection string."""

    return (
        f"DRIVER={{{SQL_DRIVER}}};"
        f"SERVER={SQL_SERVER};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
    )


def get_connection(
    database: str = OPERATIONAL_DATABASE,
    autocommit: bool = False,
    timeout: int = 15,
) -> pyodbc.Connection:
    """Establish a connection to the requested SQL Server database."""

    try:
        return pyodbc.connect(
            build_connection_string(database),
            autocommit=autocommit,
            timeout=timeout,
        )

    except pyodbc.Error as exc:
        raise DatabaseConnectionError(
            f"Unable to connect to database '{database}' "
            f"on server '{SQL_SERVER}'."
        ) from exc


@contextmanager
def database_connection(
    database: str = OPERATIONAL_DATABASE,
):
    """Provide a connection and manage its transaction lifecycle."""

    connection = get_connection(database)

    try:
        yield connection
        connection.commit()

    except BaseException:
        connection.rollback()
        raise

    finally:
        connection.close()


def check_database_connection(
    database: str = OPERATIONAL_DATABASE,
) -> dict:
    """Verify connectivity and retrieve database server information."""

    query = """
        SELECT
            CAST(
                SERVERPROPERTY('ServerName')
                AS NVARCHAR(128)
            ) AS server_name,

            DB_NAME() AS database_name,

            CAST(
                SERVERPROPERTY('Edition')
                AS NVARCHAR(128)
            ) AS edition,

            CAST(
                SERVERPROPERTY('ProductVersion')
                AS NVARCHAR(50)
            ) AS product_version,

            ORIGINAL_LOGIN() AS login_name;
    """

    with database_connection(database) as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(query)

            row = cursor.fetchone()

            if row is None:
                raise RuntimeError(
                    "Database verification returned no results."
                )

            columns = [
                column[0]
                for column in cursor.description
            ]

            return dict(zip(columns, row))

        finally:
            cursor.close()


def main():
    """Run a database connectivity smoke test."""

    information = check_database_connection()

    print("SQL Server Connectivity")
    print("-" * 50)

    for key, value in information.items():
        label = key.replace("_", " ").title()
        print(f"{label:<20}: {value}")

    print("-" * 50)
    print("Database connectivity: PASS")


if __name__ == "__main__":
    main()