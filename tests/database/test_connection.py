"""Unit tests for SQL Server connection management."""

from unittest.mock import MagicMock, patch

import pyodbc
import pytest

from src.config.settings import (
    SQL_DRIVER,
    SQL_SERVER,
    OPERATIONAL_DATABASE,
)

from src.database.connection import (
    DatabaseConnectionError,
    build_connection_string,
    get_connection,
    database_connection,
)


def test_default_connection_string():

    connection_string = build_connection_string()

    assert f"DRIVER={{{SQL_DRIVER}}};" in connection_string
    assert f"SERVER={SQL_SERVER};" in connection_string

    assert (
        f"DATABASE={OPERATIONAL_DATABASE};"
        in connection_string
    )

    assert "Trusted_Connection=yes;" in connection_string
    assert "Encrypt=yes;" in connection_string


def test_custom_database_connection_string():

    connection_string = build_connection_string("IM_DW")

    assert "DATABASE=IM_DW;" in connection_string


@patch("src.database.connection.pyodbc.connect")
def test_get_connection(mock_connect):

    expected_connection = MagicMock()

    mock_connect.return_value = expected_connection

    result = get_connection()

    assert result is expected_connection

    mock_connect.assert_called_once_with(
        build_connection_string(),
        autocommit=False,
        timeout=15,
    )


@patch("src.database.connection.pyodbc.connect")
def test_connection_error(mock_connect):

    mock_connect.side_effect = pyodbc.Error(
        "Connection failed"
    )

    with pytest.raises(DatabaseConnectionError) as exc_info:
        get_connection()

    assert isinstance(
        exc_info.value.__cause__,
        pyodbc.Error,
    )


@patch("src.database.connection.get_connection")
def test_successful_transaction(mock_get_connection):

    connection = MagicMock()

    mock_get_connection.return_value = connection

    with database_connection() as result:

        assert result is connection

    connection.commit.assert_called_once()
    connection.rollback.assert_not_called()
    connection.close.assert_called_once()


@patch("src.database.connection.get_connection")
def test_failed_transaction(mock_get_connection):

    connection = MagicMock()

    mock_get_connection.return_value = connection

    with pytest.raises(ValueError, match="Invalid data"):

        with database_connection():
            raise ValueError("Invalid data")

    connection.commit.assert_not_called()
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


@patch("src.database.connection.get_connection")
def test_failed_commit(mock_get_connection):

    connection = MagicMock()

    connection.commit.side_effect = pyodbc.Error(
        "Commit failed"
    )

    mock_get_connection.return_value = connection

    with pytest.raises(pyodbc.Error):

        with database_connection():
            pass

    connection.rollback.assert_called_once()
    connection.close.assert_called_once()