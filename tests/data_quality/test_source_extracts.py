"""Tests for controlled ERP source extract generation."""

import pandas as pd
import pytest

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    load_erp_tables,
)

from src.data_quality.source_extracts import (
    DUPLICATE_RULES,
    generate_source_extracts,
)


@pytest.fixture(scope="module")
def reference_tables():

    return load_erp_tables()


@pytest.fixture(scope="module")
def generated(reference_tables):

    return generate_source_extracts(reference_tables)


def test_extract_table_coverage(
    reference_tables,
    generated,
):

    extracts, _ = generated

    assert len(extracts) == 33

    assert set(extracts) == set(reference_tables)


def test_reference_data_remains_unchanged():

    reference = load_erp_tables()

    generate_source_extracts(reference)

    original = load_erp_tables()

    for name in reference:

        pd.testing.assert_frame_equal(
            reference[name],
            original[name],
        )


def test_duplicate_record_counts(
    reference_tables,
    generated,
):

    extracts, issue_log = generated

    duplicates = issue_log.loc[
        issue_log["issue_type"] == "duplicate_record"
    ]

    for name, rate in DUPLICATE_RULES.items():

        expected = max(
            1,
            round(len(reference_tables[name]) * rate),
        )

        assert (
            len(extracts[name])
            - len(reference_tables[name])
        ) == expected

        assert (
            duplicates["table_name"] == name
        ).sum() == expected


def test_issue_log_record_references(generated):

    extracts, issue_log = generated

    for name, records in issue_log.groupby("table_name"):

        primary_key = PRIMARY_KEYS[name]

        assert records["record_id"].isin(
            extracts[name][primary_key]
        ).all()


def test_missing_values_introduced(
    reference_tables,
    generated,
):

    extracts, _ = generated

    assert (
        extracts["suppliers"]["country"].isna().sum()
        > reference_tables["suppliers"]["country"].isna().sum()
    )


def test_invalid_quantities_introduced(generated):

    extracts, _ = generated

    assert (
        extracts["sales_order_items"]["ordered_quantity"] < 0
    ).any()

    assert (
        extracts["goods_receipt_items"]["accepted_quantity"] < 0
    ).any()


def test_orphan_supplier_references_introduced(generated):

    extracts, _ = generated

    assert extracts["purchase_orders"][
        "supplier_id"
    ].eq("SUP999999").any()


def test_reproducibility(
    reference_tables,
    generated,
):

    _, original_log = generated

    _, regenerated_log = generate_source_extracts(
        reference_tables
    )

    pd.testing.assert_frame_equal(
        original_log,
        regenerated_log,
    )