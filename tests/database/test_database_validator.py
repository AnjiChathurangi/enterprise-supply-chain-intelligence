"""Tests for database reconciliation and validation."""

from decimal import Decimal

import pytest

from src.database.database_validator import (
    index_records,
    compare_records,
    reconcile_financial_metrics,
)


COLUMNS = [
    "supplier_id",
    "supplier_name",
    "supplier_rating",
]

SOURCE_RECORDS = [
    ("SUP001", "Supplier A", "A"),
    ("SUP002", "Supplier B", "B"),
]


def compare(source, database):

    return compare_records(
        source_records=source,
        database_records=database,
        column_names=COLUMNS,
        primary_key="supplier_id",
        table_name="suppliers",
    )


def test_index_records():

    result = index_records(
        SOURCE_RECORDS,
        key_position=0,
    )

    assert len(result) == 2

    assert result["SUP001"] == SOURCE_RECORDS[0]


def test_duplicate_primary_key():

    records = [
        ("SUP001", "Supplier A", "A"),
        ("SUP001", "Supplier B", "B"),
    ]

    with pytest.raises(
        ValueError,
        match="Duplicate primary key",
    ):

        index_records(
            records,
            key_position=0,
        )


def test_null_primary_key():

    with pytest.raises(
        ValueError,
        match="NULL primary key",
    ):

        index_records(
            [(None, "Supplier A", "A")],
            key_position=0,
        )


def test_identical_records():

    result, examples = compare(
        SOURCE_RECORDS,
        SOURCE_RECORDS,
    )

    assert result["status"] == "PASS"

    assert result["matched_keys"] == 2

    assert result["mismatched_values"] == 0

    assert examples == []


def test_different_row_order():

    result, examples = compare(
        SOURCE_RECORDS,
        list(reversed(SOURCE_RECORDS)),
    )

    assert result["status"] == "PASS"

    assert examples == []


def test_missing_database_record():

    result, examples = compare(
        SOURCE_RECORDS,
        SOURCE_RECORDS[:1],
    )

    assert result["status"] == "FAIL"

    assert result["missing_records"] == 1

    assert result["record_difference"] == -1

    assert examples[0]["issue"] == (
        "Missing database record"
    )


def test_unexpected_database_record():

    database = SOURCE_RECORDS + [
        ("SUP003", "Supplier C", "C"),
    ]

    result, examples = compare(
        SOURCE_RECORDS,
        database,
    )

    assert result["status"] == "FAIL"

    assert result["unexpected_records"] == 1

    assert result["record_difference"] == 1


def test_equal_counts_different_keys():

    database = [
        ("SUP001", "Supplier A", "A"),
        ("SUP003", "Supplier C", "C"),
    ]

    result, examples = compare(
        SOURCE_RECORDS,
        database,
    )

    assert result["record_difference"] == 0

    assert result["missing_records"] == 1

    assert result["unexpected_records"] == 1

    assert result["status"] == "FAIL"


def test_attribute_mismatch():

    database = [
        ("SUP001", "Supplier A", "B"),
        ("SUP002", "Supplier B", "B"),
    ]

    result, examples = compare(
        SOURCE_RECORDS,
        database,
    )

    assert result["status"] == "FAIL"

    assert result["mismatched_records"] == 1

    assert result["mismatched_values"] == 1

    assert examples[0]["column"] == (
        "supplier_rating"
    )


def test_multiple_attribute_mismatches():

    database = [
        ("SUP001", "Changed Supplier", "C"),
        ("SUP002", "Supplier B", "B"),
    ]

    result, examples = compare(
        SOURCE_RECORDS,
        database,
    )

    assert result["mismatched_records"] == 1

    assert result["mismatched_values"] == 2

    assert len(examples) == 2


def test_exact_decimal_comparison():

    columns = [
        "invoice_id",
        "revenue_lkr",
    ]

    source = [
        ("INV001", Decimal("150000.00")),
    ]

    database = [
        ("INV001", Decimal("150000.000000")),
    ]

    result, examples = compare_records(
        source,
        database,
        columns,
        "invoice_id",
        "sales_invoices",
    )

    assert result["status"] == "PASS"

    assert examples == []


def test_financial_reconciliation_pass():

    source = {
        "revenue_lkr": Decimal("100000.00"),
        "cogs_lkr": Decimal("60000.00"),
    }

    report = reconcile_financial_metrics(
        source,
        source.copy(),
    )

    assert report["status"].eq("PASS").all()

    assert report["difference_lkr"].eq(0).all()


def test_financial_reconciliation_fail():

    source = {
        "revenue_lkr": Decimal("100000.00"),
    }

    database = {
        "revenue_lkr": Decimal("100000.01"),
    }

    report = reconcile_financial_metrics(
        source,
        database,
    )

    assert report.iloc[0]["status"] == "FAIL"

    assert report.iloc[0]["difference_lkr"] == (
        Decimal("0.01")
    )


def test_financial_metric_definition_mismatch():

    source = {
        "revenue_lkr": Decimal("100000.00"),
    }

    database = {
        "cogs_lkr": Decimal("60000.00"),
    }

    with pytest.raises(
        ValueError,
        match="Financial metric definitions",
    ):

        reconcile_financial_metrics(
            source,
            database,
        )