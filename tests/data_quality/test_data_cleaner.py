"""Tests for ERP data cleaning and reconciliation."""

import numpy as np
import pandas as pd
import pytest

from src.data_quality.data_profiler import (
    DataProfiler,
    load_source_extracts,
)

from src.data_quality.data_cleaner import DataCleaner

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
)


@pytest.fixture(scope="module")
def cleaning_result():

    source = load_source_extracts()

    cleaned, quarantine, audit = (
        DataCleaner(source).run()
    )

    return source, cleaned, quarantine, audit


def test_table_coverage(cleaning_result):

    source, cleaned, _, _ = cleaning_result

    assert set(source) == set(cleaned)

    assert len(cleaned) == 33


def test_record_count_reconciliation(cleaning_result):

    source, cleaned, quarantine, audit = (
        cleaning_result
    )

    duplicates = audit["action"].eq(
        "Removed Duplicate"
    ).sum()

    assert sum(map(len, source.values())) == (
        sum(map(len, cleaned.values()))
        + sum(map(len, quarantine.values()))
        + duplicates
    )


def test_duplicate_removal(cleaning_result):

    _, cleaned, _, audit = cleaning_result

    assert audit["action"].eq(
        "Removed Duplicate"
    ).sum() == 393

    for dataframe in cleaned.values():

        assert not dataframe.duplicated().any()


def test_primary_key_integrity(cleaning_result):

    _, cleaned, _, _ = cleaning_result

    for name, dataframe in cleaned.items():

        key = PRIMARY_KEYS[name]

        assert dataframe[key].notna().all()

        assert dataframe[key].is_unique


def test_sales_quantity_recovery(cleaning_result):

    _, cleaned, _, audit = cleaning_result

    items = cleaned["sales_order_items"]

    assert (items["ordered_quantity"] > 0).all()

    np.testing.assert_allclose(
        items["ordered_quantity"],
        items["dispatched_quantity"]
        + items["outstanding_quantity"],
        rtol=0,
        atol=0,
    )

    recovered = audit.loc[
        (audit["table_name"] == "sales_order_items")
        & (audit["action"] == "Recovered")
    ]

    assert len(recovered) == 17


def test_receipt_quantity_recovery(cleaning_result):

    _, cleaned, _, audit = cleaning_result

    items = cleaned["goods_receipt_items"]

    assert (items["accepted_quantity"] >= 0).all()

    np.testing.assert_allclose(
        items["received_quantity"],
        items["accepted_quantity"]
        + items["rejected_quantity"],
        rtol=0,
        atol=0.000001,
    )

    recovered = audit.loc[
        (audit["table_name"] == "goods_receipt_items")
        & (audit["action"] == "Recovered")
    ]

    assert len(recovered) == 11


def test_supplier_recovery(cleaning_result):

    _, cleaned, _, _ = cleaning_result

    assert cleaned["purchase_orders"][
        "supplier_id"
    ].isin(
        cleaned["suppliers"]["supplier_id"]
    ).all()


def test_missing_attribute_handling(cleaning_result):

    _, _, _, audit = cleaning_result

    imputed = audit.loc[
        audit["action"] == "Imputed Unknown"
    ]

    assert len(imputed) == 7

    assert imputed["cleaned_value"].eq(
        "Unknown"
    ).all()


def test_invalid_transport_mode_quarantine(
    cleaning_result,
):

    _, cleaned, quarantine, _ = cleaning_result

    assert len(quarantine["shipments"]) == 47

    assert cleaned["shipments"][
        "transport_mode"
    ].isin(
        ["Road", "Air", "Sea"]
    ).all()


def test_format_corrections(cleaning_result):

    _, _, _, audit = cleaning_result

    corrected = audit.loc[
        audit["action"] == "Corrected"
    ]

    assert len(corrected) == 642


def test_quarantine_preserves_records(cleaning_result):

    _, cleaned, quarantine, _ = cleaning_result

    for name, dataframe in quarantine.items():

        key = PRIMARY_KEYS[name]

        assert not dataframe[key].isin(
            cleaned[name][key]
        ).any()

        assert dataframe[
            "quarantine_reason"
        ].notna().all()


def test_remaining_issues_are_relationship_related(
    cleaning_result,
):

    _, cleaned, _, _ = cleaning_result

    remaining = DataProfiler(cleaned).run()

    # Quarantining a parent document may leave related
    # child records requiring downstream reconciliation.
    assert set(
        remaining["issue_type"]
    ).issubset({"orphan_key"})


def test_source_data_not_modified(cleaning_result):

    source, _, _, _ = cleaning_result

    original = load_source_extracts()

    for name in source:

        pd.testing.assert_frame_equal(
            source[name],
            original[name],
        )