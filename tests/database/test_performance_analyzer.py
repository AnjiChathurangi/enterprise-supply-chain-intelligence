"""Tests for SQL Server benchmark analysis."""

import pandas as pd
import pytest

from src.database.performance_analyzer import (
    QUERY_NAMES,
    parse_benchmark,
    calculate_reduction,
    compare_benchmarks,
)


def make_benchmark_text(logical_reads=100):

    sections = []

    for query_id, query_name in QUERY_NAMES.items():

        sections.append(
            f"{query_id} - {query_name}\n"
            f"Table 'example'. Scan count 1, "
            f"logical reads {logical_reads}, "
            f"physical reads 0.\n"
            f"SQL Server Execution Times:\n"
            f"CPU time = 10 ms, "
            f"elapsed time = 15 ms.\n"
        )

    return "\n".join(sections)


def test_parse_all_queries():

    report = parse_benchmark(
        make_benchmark_text()
    )

    assert len(report) == 6
    assert report["logical_reads"].eq(100).all()
    assert report["cpu_time_ms"].eq(10).all()
    assert report["elapsed_time_ms"].eq(15).all()


def test_multiple_table_reads():

    text = make_benchmark_text().replace(
        "SQL Server Execution Times:",
        "Table 'second'. Scan count 1, "
        "logical reads 25, physical reads 0.\n"
        "SQL Server Execution Times:",
    )

    report = parse_benchmark(text)

    assert report["logical_reads"].eq(125).all()


def test_missing_query_section():

    with pytest.raises(
        ValueError,
        match="Benchmark section not found",
    ):

        parse_benchmark("Invalid benchmark")


def test_missing_statistics():

    text = make_benchmark_text().replace(
        "logical reads 100",
        "missing reads",
    )

    with pytest.raises(
        ValueError,
        match="Incomplete performance statistics",
    ):

        parse_benchmark(text)


def test_percentage_reduction():

    before = pd.Series([100, 200, 100])
    after = pd.Series([50, 100, 125])

    result = calculate_reduction(
        before,
        after,
    )

    assert result.tolist() == [
        50.0,
        50.0,
        -25.0,
    ]


def test_zero_baseline():

    result = calculate_reduction(
        pd.Series([0]),
        pd.Series([0]),
    )

    assert pd.isna(result.iloc[0])


@pytest.mark.parametrize(
    "before,after,expected",
    [
        (100, 50, "Improved"),
        (100, 100, "Unchanged"),
        (100, 150, "Regressed"),
    ],
)
def test_performance_classification(
    before,
    after,
    expected,
):

    baseline = parse_benchmark(
        make_benchmark_text(before)
    )

    optimized = parse_benchmark(
        make_benchmark_text(after)
    )

    comparison = compare_benchmarks(
        baseline,
        optimized,
    )

    assert comparison[
        "performance_status"
    ].eq(expected).all()


def test_mismatched_benchmark_queries():

    baseline = parse_benchmark(
        make_benchmark_text()
    )

    optimized = baseline.iloc[:-1].copy()

    with pytest.raises(
        ValueError,
        match="Benchmark query sets do not match",
    ):

        compare_benchmarks(
            baseline,
            optimized,
        )