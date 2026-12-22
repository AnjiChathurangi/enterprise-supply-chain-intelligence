"""Tests for ERP profiling and detection evaluation."""

import pandas as pd
import pytest

from src.data_quality.data_profiler import (
    DataProfiler,
    load_source_extracts,
)

from src.data_quality.profiling_evaluation import (
    evaluate_detection,
)


@pytest.fixture(scope="module")
def detected():

    tables = load_source_extracts()

    return DataProfiler(tables).run()


@pytest.mark.parametrize(
    "issue_type, expected_count",
    [
        ("missing", 7),
        ("whitespace", 99),
        ("lowercase", 12),
        ("date_format", 531),
        ("invalid_category", 47),
        ("negative", 28),
        ("orphan_key", 10),
        ("duplicate_record", 393),
    ],
)
def test_detected_issue_counts(
    detected,
    issue_type,
    expected_count,
):

    assert (
        detected["issue_type"] == issue_type
    ).sum() == expected_count


def test_issue_report_structure(detected):

    assert detected[
        [
            "table_name",
            "record_id",
            "column_name",
            "issue_type",
            "severity",
        ]
    ].notna().all().all()


def test_detection_evaluation():

    columns = [
        "table_name",
        "record_id",
        "column_name",
        "issue_type",
    ]

    injected = pd.DataFrame(
        [
            ["suppliers", "SUP001", "country", "missing"],
            ["suppliers", "SUP002", "country", "missing"],
        ],
        columns=columns,
    )

    detected = pd.DataFrame(
        [
            ["suppliers", "SUP001", "country", "missing"],
            ["suppliers", "SUP003", "country", "missing"],
        ],
        columns=columns,
    )

    metrics, comparison = evaluate_detection(
        injected,
        detected,
    )

    assert metrics["true_positives"] == 1
    assert metrics["false_positives"] == 1
    assert metrics["false_negatives"] == 1

    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["f1_score"] == 0.5

    assert len(comparison) == 3