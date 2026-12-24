"""Tests for SQL-compatible ERP data conversion."""

from datetime import date
from decimal import Decimal

import pytest

from src.database.type_converter import (
    convert_sql_value,
    convert_batch,
)


@pytest.mark.parametrize(
    "value,data_type,expected",
    [
        ("SUP001", "varchar", "SUP001"),
        ("A", "char", "A"),
        ("Sri Lanka", "nvarchar", "Sri Lanka"),
        ("1250", "int", 1250),
        ("1250.0", "int", 1250),
        ("30", "smallint", 30),
        ("1250.75", "decimal", Decimal("1250.75")),
        ("0.12345678", "numeric", Decimal("0.12345678")),
        ("2025-12-31", "date", date(2025, 12, 31)),
        ("True", "bit", True),
        ("False", "bit", False),
        ("1", "bit", True),
        ("0", "bit", False),
    ],
)
def test_valid_sql_conversion(
    value,
    data_type,
    expected,
):

    result = convert_sql_value(
        value,
        data_type,
        nullable=False,
    )

    assert result == expected

    assert type(result) is type(expected)


def test_nullable_value():

    assert convert_sql_value(
        "",
        "date",
        nullable=True,
    ) is None


def test_required_value_missing():

    with pytest.raises(
        ValueError,
        match="NULL value",
    ):

        convert_sql_value(
            "",
            "varchar",
            nullable=False,
        )


def test_fractional_integer_rejected():

    with pytest.raises(
        ValueError,
        match="Invalid integer",
    ):

        convert_sql_value(
            "10.5",
            "int",
            nullable=False,
        )


def test_invalid_boolean_rejected():

    with pytest.raises(
        ValueError,
        match="Invalid boolean",
    ):

        convert_sql_value(
            "unknown",
            "bit",
            nullable=False,
        )


def test_invalid_date_rejected():

    with pytest.raises(ValueError):

        convert_sql_value(
            "2025-02-30",
            "date",
            nullable=False,
        )


def test_non_finite_decimal_rejected():

    with pytest.raises(
        ValueError,
        match="Invalid decimal",
    ):

        convert_sql_value(
            "NaN",
            "decimal",
            nullable=False,
        )


def test_convert_batch():

    definitions = [
        {
            "column_name": "supplier_id",
            "data_type": "varchar",
            "nullable": False,
        },
        {
            "column_name": "unit_price",
            "data_type": "decimal",
            "nullable": False,
        },
        {
            "column_name": "delivery_date",
            "data_type": "date",
            "nullable": True,
        },
    ]

    rows = [
        ("SUP001", "150.25", "2025-12-31"),
        ("SUP002", "200.50", ""),
    ]

    result = convert_batch(
        rows,
        definitions,
    )

    assert result == [
        (
            "SUP001",
            Decimal("150.25"),
            date(2025, 12, 31),
        ),
        (
            "SUP002",
            Decimal("200.50"),
            None,
        ),
    ]


def test_unsupported_data_type():

    with pytest.raises(
        ValueError,
        match="Unsupported SQL data type",
    ):

        convert_sql_value(
            "example",
            "unsupported",
            nullable=False,
        )