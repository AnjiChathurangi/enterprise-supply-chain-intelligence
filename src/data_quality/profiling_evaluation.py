"""Evaluate data profiling against controlled injected issues."""

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR


MATCH_COLUMNS = [
    "table_name",
    "record_id",
    "column_name",
    "issue_type",
]


def evaluate_detection(
    injected: pd.DataFrame,
    detected: pd.DataFrame,
) -> tuple[dict, pd.DataFrame]:
    """Compare detected issues with injection ground truth."""

    expected = injected[MATCH_COLUMNS].copy()

    actual = detected[MATCH_COLUMNS].copy()

    # Occurrence numbers preserve repeated issue identities
    # instead of silently removing duplicate events.
    expected["occurrence"] = (
        expected.groupby(
            MATCH_COLUMNS,
            dropna=False,
        ).cumcount()
    )

    actual["occurrence"] = (
        actual.groupby(
            MATCH_COLUMNS,
            dropna=False,
        ).cumcount()
    )

    comparison = expected.merge(
        actual,
        on=MATCH_COLUMNS + ["occurrence"],
        how="outer",
        indicator=True,
        validate="one_to_one",
    )

    comparison["evaluation_status"] = (
        comparison["_merge"].map({
            "both": "True Positive",
            "left_only": "False Negative",
            "right_only": "False Positive",
        })
    )

    comparison = comparison.drop(
        columns="_merge"
    )

    tp = int(
        comparison["evaluation_status"]
        .eq("True Positive").sum()
    )

    fp = int(
        comparison["evaluation_status"]
        .eq("False Positive").sum()
    )

    fn = int(
        comparison["evaluation_status"]
        .eq("False Negative").sum()
    )

    precision = (
        tp / (tp + fp)
        if tp + fp
        else 0
    )

    recall = (
        tp / (tp + fn)
        if tp + fn
        else 0
    )

    f1 = (
        2 * precision * recall
        / (precision + recall)
        if precision + recall
        else 0
    )

    metrics = {
        "injected_issues": len(expected),
        "detected_issues": len(actual),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
    }

    return metrics, comparison


def main():

    injected = pd.read_csv(
        PROCESSED_DATA_DIR
        / "validation"
        / "injected_issue_log.csv"
    )

    profiling_dir = (
        PROCESSED_DATA_DIR / "profiling"
    )

    detected = pd.read_csv(
        profiling_dir / "detected_issues.csv"
    )

    metrics, comparison = evaluate_detection(
        injected,
        detected,
    )

    pd.DataFrame([metrics]).to_csv(
        profiling_dir / "detection_metrics.csv",
        index=False,
    )

    comparison.to_csv(
        profiling_dir / "detection_comparison.csv",
        index=False,
    )

    print("\nDATA QUALITY DETECTION EVALUATION")
    print("-" * 55)

    for name, value in metrics.items():

        if name in [
            "precision",
            "recall",
            "f1_score",
        ]:
            print(f"{name:<22}: {value:.2%}")

        else:
            print(f"{name:<22}: {value:,}")

    unmatched = comparison.loc[
        comparison["evaluation_status"]
        != "True Positive"
    ]

    if not unmatched.empty:

        print("\nUnmatched issues")

        print(
            unmatched.groupby(
                ["issue_type", "evaluation_status"],
                observed=True,
            ).size().to_string()
        )


if __name__ == "__main__":
    main()