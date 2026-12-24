"""Tests for operational database ingestion safeguards."""

from unittest.mock import MagicMock, patch

import pytest

from src.database.data_loader import (
    qualified_table_name,
    verify_empty_database,
    verify_database_constraints,
    load_operational_database,
)


def test_qualified_table_name():

    assert qualified_table_name(
        "suppliers"
    ) == "[master].[suppliers]"


def test_unknown_table_rejected():

    with pytest.raises(KeyError):

        qualified_table_name(
            "unknown_table"
        )


@patch(
    "src.database.data_loader.get_table_row_count",
    return_value=0,
)
def test_empty_database_accepted(mock_count):

    verify_empty_database(MagicMock())

    assert mock_count.call_count == 33


@patch(
    "src.database.data_loader.get_table_row_count"
)
def test_populated_database_rejected(mock_count):

    mock_count.side_effect = (
        lambda connection, table:
        40 if table == "suppliers" else 0
    )

    with pytest.raises(
        RuntimeError,
        match="Existing records detected",
    ):

        verify_empty_database(MagicMock())


def test_disabled_constraint_rejected():

    connection = MagicMock()

    connection.cursor.return_value.fetchall.return_value = [
        ("FK_test_constraint",)
    ]

    with pytest.raises(
        RuntimeError,
        match="Disabled or untrusted constraints",
    ):

        verify_database_constraints(connection)


def test_invalid_batch_size():

    with pytest.raises(
        ValueError,
        match="Batch size",
    ):

        load_operational_database(
            batch_size=0
        )