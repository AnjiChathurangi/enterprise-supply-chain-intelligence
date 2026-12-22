"""Tests for final ERP data readiness."""

import pandas as pd
import pytest

from src.data_quality.integrity_validator import (
    IntegrityValidator,
    load_erp_tables,
)

from src.data_quality.data_profiler import DataProfiler

from src.data_quality.post_cleaning_validation import (
    QUARANTINE_DIR,
    load_cleaned_tables,
    release_quarantined_shipments,
    validate_business_coverage,
    compare_reference_dataset,
)


@pytest.fixture(scope="module")
def validated_result():

    tables = load_cleaned_tables()

    quarantined = pd.read_csv(
        QUARANTINE_DIR / "shipments.csv"
    )

    audit = release_quarantined_shipments(
        tables,
        quarantined,
    )

    return tables, audit


def test_shipment_release(validated_result):

    tables, audit = validated_result

    assert len(audit) == 47

    assert len(tables["shipments"]) == 23464

    assert tables["shipments"][
        "transport_mode"
    ].eq("Unknown").sum() == 47


def test_final_record_count(validated_result):

    tables, _ = validated_result

    assert len(tables) == 33

    assert sum(map(len, tables.values())) == 618090


def test_full_integrity_validation(validated_result):

    tables, _ = validated_result

    results = IntegrityValidator(
        tables
    ).run()

    assert len(results) == 117

    assert results["status"].eq("PASS").all()


def test_business_coverage(validated_result):

    tables, _ = validated_result

    results = validate_business_coverage(
        tables
    )

    assert len(results) == 4

    assert results["status"].eq("PASS").all()


def test_no_remaining_profile_issues(validated_result):

    tables, _ = validated_result

    assert DataProfiler(tables).run().empty


def test_reference_comparison(validated_result):

    tables, _ = validated_result

    reference = load_erp_tables()

    differences = compare_reference_dataset(
        tables,
        reference,
    )

    expected = {
        ("suppliers", "country"): 2,
        ("customers", "customer_segment"): 3,
        ("products", "product_category"): 2,
        ("shipments", "transport_mode"): 47,
    }

    actual = {
        (row.table_name, row.column_name):
        row.affected_records
        for row in differences.itertuples()
    }

    assert differences["difference_type"].eq(
        "Value Difference"
    ).all()

    assert actual == expected


def test_duplicate_shipment_release_rejected():

    tables = load_cleaned_tables()

    quarantined = pd.read_csv(
        QUARANTINE_DIR / "shipments.csv"
    )

    release_quarantined_shipments(
        tables,
        quarantined,
    )

    with pytest.raises(
        ValueError,
        match="already exist",
    ):

        release_quarantined_shipments(
            tables,
            quarantined,
        )


def test_unresolved_quarantine_reason_rejected():

    tables = load_cleaned_tables()

    quarantined = pd.read_csv(
        QUARANTINE_DIR / "shipments.csv"
    )

    quarantined.loc[
        quarantined.index[0],
        "quarantine_reason",
    ] = "orphan_key"

    with pytest.raises(ValueError):

        release_quarantined_shipments(
            tables,
            quarantined,
        )