"""Finalize cleaned ERP data and validate analytical readiness."""

import json

import numpy as np
import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    IntegrityValidator,
    load_erp_tables,
)

from src.data_quality.data_profiler import DataProfiler


CLEANED_DIR = PROCESSED_DATA_DIR / "cleaned"

QUARANTINE_DIR = PROCESSED_DATA_DIR / "quarantine"

VALIDATED_DIR = PROCESSED_DATA_DIR / "validated"

REPORT_DIR = PROCESSED_DATA_DIR / "validation"


def load_cleaned_tables():
    """Load all cleaned staging tables."""

    return {
        name: pd.read_csv(
            CLEANED_DIR / f"{name}.csv",
            low_memory=False,
        )
        for name in PRIMARY_KEYS
    }


def release_quarantined_shipments(
    tables,
    quarantined,
):
    """Preserve shipment records with unresolved transport modes."""

    shipments = tables["shipments"]

    released = quarantined.copy()

    if not released["quarantine_reason"].eq(
        "invalid_category"
    ).all():

        raise ValueError(
            "Shipment quarantine contains unresolved "
            "issues other than invalid categories."
        )

    if not released["transport_mode"].eq(
        "UNKNOWN_MODE"
    ).all():

        raise ValueError(
            "Unexpected quarantined transport values."
        )

    if released["shipment_id"].isna().any():

        raise ValueError(
            "Missing shipment identifiers."
        )

    if released["shipment_id"].duplicated().any():

        raise ValueError(
            "Duplicate quarantined shipment identifiers."
        )

    if released["shipment_id"].isin(
        shipments["shipment_id"]
    ).any():

        raise ValueError(
            "Quarantined shipments already exist "
            "in cleaned data."
        )

    if not released["obd_id"].isin(
        tables["outbound_deliveries"]["obd_id"]
    ).all():

        raise ValueError(
            "Unresolved outbound delivery references."
        )

    audit = pd.DataFrame({
        "table_name": "shipments",
        "record_id": released["shipment_id"],
        "column_name": "transport_mode",
        "original_value": released["transport_mode"],
        "cleaned_value": "Unknown",
        "action": "Released With Unknown Attribute",
        "reason": (
            "Preserve shipment transactions without "
            "fabricating transportation information"
        ),
    })

    released["transport_mode"] = "Unknown"

    released = released.drop(
        columns="quarantine_reason"
    )

    tables["shipments"] = pd.concat(
        [shipments, released],
        ignore_index=True,
    ).sort_values(
        "shipment_id"
    ).reset_index(drop=True)

    return audit


def validate_business_coverage(tables):
    """Check essential relationships beyond foreign keys."""

    shipments = tables["shipments"]

    deliveries = tables["outbound_deliveries"]

    invoices = tables["sales_invoices"]

    checks = {
        "Unique shipment per outbound delivery": (
            shipments["obd_id"]
            .duplicated().sum()
        ),
        "Outbound deliveries without shipments": (
            ~deliveries["obd_id"].isin(
                shipments["obd_id"]
            )
        ).sum(),
        "Unique invoice per outbound delivery": (
            invoices["obd_id"]
            .duplicated().sum()
        ),
        "Outbound deliveries without invoices": (
            ~deliveries["obd_id"].isin(
                invoices["obd_id"]
            )
        ).sum(),
    }

    return pd.DataFrame([
        {
            "check_name": name,
            "failed_records": int(count),
            "status": "PASS" if count == 0 else "FAIL",
        }
        for name, count in checks.items()
    ])


def compare_reference_dataset(
    validated,
    reference,
):
    """Evaluate remediation against synthetic ground truth."""

    results = []

    for name, original in reference.items():

        key = PRIMARY_KEYS[name]

        expected = original.set_index(
            key
        ).sort_index()

        actual = validated[name].set_index(
            key
        ).sort_index()

        missing_records = len(
            expected.index.difference(actual.index)
        )

        unexpected_records = len(
            actual.index.difference(expected.index)
        )

        common = expected.index.intersection(
            actual.index
        )

        expected = expected.loc[common]

        actual = actual.loc[common]

        for column in expected.columns:

            left = expected[column]

            right = actual[column]

            if pd.api.types.is_numeric_dtype(left):

                matches = np.isclose(
                    left.to_numpy(dtype=float),
                    right.to_numpy(dtype=float),
                    rtol=0,
                    atol=0.000001,
                    equal_nan=True,
                )

            else:

                matches = (
                    left.eq(right)
                    | (left.isna() & right.isna())
                ).fillna(False).to_numpy()

            differences = int(
                (~matches).sum()
            )

            if differences:

                results.append({
                    "table_name": name,
                    "column_name": column,
                    "difference_type": "Value Difference",
                    "affected_records": differences,
                })

        if missing_records:

            results.append({
                "table_name": name,
                "column_name": key,
                "difference_type": "Missing Record",
                "affected_records": missing_records,
            })

        if unexpected_records:

            results.append({
                "table_name": name,
                "column_name": key,
                "difference_type": "Unexpected Record",
                "affected_records": unexpected_records,
            })

    return pd.DataFrame(
        results,
        columns=[
            "table_name",
            "column_name",
            "difference_type",
            "affected_records",
        ],
    )


def main():

    tables = load_cleaned_tables()

    quarantine_files = {
        path.stem
        for path in QUARANTINE_DIR.glob("*.csv")
    }

    unexpected = quarantine_files - {"shipments"}

    if unexpected:

        raise ValueError(
            f"Unresolved quarantine tables: {unexpected}"
        )

    quarantined = pd.read_csv(
        QUARANTINE_DIR / "shipments.csv"
    )

    release_audit = release_quarantined_shipments(
        tables,
        quarantined,
    )

    integrity = IntegrityValidator(
        tables
    ).run()

    remaining_issues = DataProfiler(
        tables
    ).run()

    coverage = validate_business_coverage(
        tables
    )

    integrity_failures = int(
        integrity["status"].eq("FAIL").sum()
    )

    coverage_failures = int(
        coverage["status"].eq("FAIL").sum()
    )

    record_count = sum(
        map(len, tables.values())
    )

    cleaning_audit = pd.read_csv(
        REPORT_DIR / "cleaning_audit.csv"
    )

    duplicates_removed = int(
        cleaning_audit["action"]
        .eq("Removed Duplicate").sum()
    )

    source_profile = pd.read_csv(
        PROCESSED_DATA_DIR
        / "profiling"
        / "source_table_profile.csv"
    )

    source_count = int(
        source_profile["record_count"].sum()
    )

    record_reconciliation = (
        record_count + duplicates_removed
        == source_count
    )

    ready = (
        integrity_failures == 0
        and coverage_failures == 0
        and remaining_issues.empty
        and record_reconciliation
    )

    summary = {
        "tables": len(tables),
        "validated_records": record_count,
        "shipments_released": len(release_audit),
        "integrity_checks": len(integrity),
        "integrity_failures": integrity_failures,
        "coverage_checks": len(coverage),
        "coverage_failures": coverage_failures,
        "remaining_profile_issues": len(remaining_issues),
        "record_count_reconciled": record_reconciliation,
        "readiness_status": (
            "READY" if ready else "BLOCKED"
        ),
    }

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    reports = {
        "post_cleaning_integrity": integrity,
        "business_coverage_checks": coverage,
        "remaining_quality_issues": remaining_issues,
        "quarantine_release_audit": release_audit,
    }

    for name, dataframe in reports.items():

        dataframe.to_csv(
            REPORT_DIR / f"{name}.csv",
            index=False,
        )

    with open(
        REPORT_DIR / "data_readiness.json",
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
        )

    print("\nPOST-CLEANING DATA VALIDATION")
    print("-" * 65)

    for name, value in summary.items():

        print(f"{name:<30}: {value}")

    if not ready:

        print("\nDataset blocked from analytical loading.")

        raise SystemExit(1)

    # Synthetic benchmark evaluation only.
    # Reference values are never used to repair records.
    reference = load_erp_tables()

    comparison = compare_reference_dataset(
        tables,
        reference,
    )

    comparison.to_csv(
        REPORT_DIR / "reference_comparison.csv",
        index=False,
    )

    print("\nRemaining differences from synthetic reference")

    print(comparison.to_string(index=False))

    VALIDATED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    for name, dataframe in tables.items():

        dataframe.to_csv(
            VALIDATED_DIR / f"{name}.csv",
            index=False,
        )

    print(f"\nValidated data: {VALIDATED_DIR}")

    print("\nDataset ready for analytical processing.")


if __name__ == "__main__":
    main()