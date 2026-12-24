"""Compare SQL Server query performance benchmark results."""

import re

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR


PERFORMANCE_DIR = PROCESSED_DATA_DIR / "performance"

QUERY_NAMES = {
    "Q01": "Supplier Purchase Orders",
    "Q02": "Warehouse Inventory Movements",
    "Q03": "Factory Production Performance",
    "Q04": "Customer Revenue and Profitability",
    "Q05": "Shipment Performance",
    "Q06": "Product Demand Analysis",
}


def parse_benchmark(text):
    """Extract query execution statistics from sqlcmd output."""

    results = []

    for query_id, query_name in QUERY_NAMES.items():

        pattern = (
            rf"(?m)^{query_id}\s*-\s*[^\r\n]+"
            rf"[\r\n]+(.*?)"
            rf"(?=^Q\d{{2}}\s*-|\Z)"
        )

        match = re.search(
            pattern,
            text,
            flags=re.DOTALL | re.MULTILINE,
        )

        if match is None:
            raise ValueError(
                f"Benchmark section not found: {query_id}"
            )

        section = match.group(1)

        logical_reads = re.findall(
            r"\blogical reads\s+(\d+)",
            section,
            flags=re.IGNORECASE,
        )

        physical_reads = re.findall(
            r"\bphysical reads\s+(\d+)",
            section,
            flags=re.IGNORECASE,
        )

        execution_times = re.findall(
            r"SQL Server Execution Times:\s*"
            r"CPU time\s*=\s*(\d+)\s*ms,\s*"
            r"elapsed time\s*=\s*(\d+)\s*ms",
            section,
            flags=re.IGNORECASE,
        )

        if not logical_reads or not execution_times:

            raise ValueError(
                f"Incomplete performance statistics: {query_id}"
            )

        results.append({
            "query_id": query_id,
            "query_name": query_name,
            "logical_reads": sum(
                map(int, logical_reads)
            ),
            "physical_reads": sum(
                map(int, physical_reads)
            ),
            "cpu_time_ms": sum(
                int(cpu)
                for cpu, elapsed in execution_times
            ),
            "elapsed_time_ms": sum(
                int(elapsed)
                for cpu, elapsed in execution_times
            ),
        })

    return pd.DataFrame(results)


def calculate_reduction(before, after):
    """Calculate percentage reduction, handling zero baselines."""

    denominator = before.where(before.ne(0))

    return (
        (before - after)
        .div(denominator)
        .mul(100)
        .round(2)
    )


def compare_benchmarks(baseline, optimized):
    """Compare baseline and optimized query performance."""

    if set(baseline["query_id"]) != set(
        optimized["query_id"]
    ):
        raise ValueError(
            "Benchmark query sets do not match."
        )

    comparison = baseline.merge(
        optimized,
        on=["query_id", "query_name"],
        suffixes=("_before", "_after"),
        validate="one_to_one",
    )

    if len(comparison) != len(baseline):

        raise ValueError(
            "Benchmark query names do not match."
        )

    for metric in [
        "logical_reads",
        "physical_reads",
        "cpu_time_ms",
        "elapsed_time_ms",
    ]:

        comparison[f"{metric}_reduction_pct"] = (
            calculate_reduction(
                comparison[f"{metric}_before"],
                comparison[f"{metric}_after"],
            )
        )

    comparison["performance_status"] = "Unchanged"

    comparison.loc[
        comparison["logical_reads_after"]
        < comparison["logical_reads_before"],
        "performance_status",
    ] = "Improved"

    comparison.loc[
        comparison["logical_reads_after"]
        > comparison["logical_reads_before"],
        "performance_status",
    ] = "Regressed"

    return comparison


def read_benchmark_file(path):
    """Read sqlcmd output using its supported text encodings."""

    content = path.read_bytes()

    if content.startswith(
        (b"\xff\xfe", b"\xfe\xff")
    ):
        return content.decode("utf-16")

    try:
        return content.decode("utf-8-sig")

    except UnicodeDecodeError:
        return content.decode("cp1252")


def main():

    baseline = parse_benchmark(
        read_benchmark_file(
            PERFORMANCE_DIR / "baseline_benchmark.txt"
        )
    )

    optimized = parse_benchmark(
        read_benchmark_file(
            PERFORMANCE_DIR / "optimized_benchmark.txt"
        )
    )

    comparison = compare_benchmarks(
        baseline,
        optimized,
    )

    comparison.to_csv(
        PERFORMANCE_DIR / "query_performance_comparison.csv",
        index=False,
    )

    total_before = int(
        comparison["logical_reads_before"].sum()
    )

    total_after = int(
        comparison["logical_reads_after"].sum()
    )

    reduction = (
        (total_before - total_after)
        / total_before
        * 100
        if total_before > 0
        else None
    )

    summary = pd.DataFrame([{
        "queries_benchmarked": len(comparison),
        "queries_improved": int(
            comparison["performance_status"]
            .eq("Improved").sum()
        ),
        "queries_unchanged": int(
            comparison["performance_status"]
            .eq("Unchanged").sum()
        ),
        "queries_regressed": int(
            comparison["performance_status"]
            .eq("Regressed").sum()
        ),
        "total_logical_reads_before": total_before,
        "total_logical_reads_after": total_after,
        "overall_logical_reads_reduction_pct": (
            round(reduction, 2)
            if reduction is not None
            else None
        ),
    }])

    summary.to_csv(
        PERFORMANCE_DIR / "performance_summary.csv",
        index=False,
    )

    display_columns = [
        "query_id",
        "query_name",
        "logical_reads_before",
        "logical_reads_after",
        "logical_reads_reduction_pct",
        "performance_status",
    ]

    print("\nQuery performance comparison")

    print(
        comparison[display_columns]
        .to_string(index=False)
    )

    print("\nPerformance summary")

    print(
        summary.T.to_string(header=False)
    )

    print(
        f"\nReports exported to: {PERFORMANCE_DIR}"
    )


if __name__ == "__main__":
    main()