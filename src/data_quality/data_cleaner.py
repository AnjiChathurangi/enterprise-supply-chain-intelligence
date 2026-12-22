"""Clean ERP source extracts using deterministic business rules."""

import numpy as np
import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR

from src.data_quality.integrity_validator import PRIMARY_KEYS

from src.data_quality.data_profiler import (
    DataProfiler,
    load_source_extracts,
)

from src.data_quality.quality_rules import (
    REQUIRED_FIELDS,
    CATEGORY_DOMAINS,
    DATE_FIELDS,
)


AUDIT_COLUMNS = [
    "table_name",
    "record_id",
    "column_name",
    "issue_type",
    "original_value",
    "cleaned_value",
    "action",
    "reason",
]


class DataCleaner:
    """Standardize, reconcile and quarantine ERP records."""

    def __init__(self, tables):

        self.tables = {
            name: dataframe.copy(deep=True)
            for name, dataframe in tables.items()
        }

        self.audit = []

        self.quarantine = {}

    def record_action(
        self,
        table_name,
        record_id,
        column,
        issue_type,
        original,
        cleaned,
        action,
        reason,
    ):

        self.audit.append({
            "table_name": table_name,
            "record_id": record_id,
            "column_name": column,
            "issue_type": issue_type,
            "original_value": original,
            "cleaned_value": cleaned,
            "action": action,
            "reason": reason,
        })

    def apply_correction(
        self,
        table_name,
        index,
        column,
        value,
        issue_type,
        reason,
        action="Corrected",
    ):

        dataframe = self.tables[table_name]

        primary_key = PRIMARY_KEYS[table_name]

        original = dataframe.at[index, column]

        record_id = dataframe.at[index, primary_key]

        dataframe.at[index, column] = value

        self.record_action(
            table_name,
            record_id,
            column,
            issue_type,
            original,
            value,
            action,
            reason,
        )

    def remove_duplicates(self):

        for name, dataframe in self.tables.items():

            primary_key = PRIMARY_KEYS[name]

            duplicate_mask = dataframe.duplicated(
                keep="first"
            )

            for record_id in dataframe.loc[
                duplicate_mask,
                primary_key,
            ]:

                self.record_action(
                    name,
                    record_id,
                    "*",
                    "duplicate_record",
                    record_id,
                    None,
                    "Removed Duplicate",
                    "Exact duplicate of an existing record",
                )

            self.tables[name] = dataframe.loc[
                ~duplicate_mask
            ].copy()

    def standardize_whitespace(self):

        for name, dataframe in self.tables.items():

            columns = dataframe.select_dtypes(
                include=["object", "string"]
            ).columns

            for column in columns:

                series = dataframe[column].astype(
                    "string"
                )

                stripped = series.str.strip()

                mask = (
                    series.notna()
                    & series.ne(stripped)
                )

                for index in dataframe.index[
                    mask.fillna(False)
                ]:

                    self.apply_correction(
                        name,
                        index,
                        column,
                        stripped.loc[index],
                        "whitespace",
                        "Removed leading and trailing spaces",
                    )

    def standardize_categories(self):

        for (
            name,
            column,
        ), allowed in CATEGORY_DOMAINS.items():

            dataframe = self.tables[name]

            lookup = {
                value.casefold(): value
                for value in allowed
            }

            series = dataframe[column].astype(
                "string"
            )

            normalized = (
                series.str.casefold().map(lookup)
            )

            mask = (
                normalized.notna()
                & series.ne(normalized)
            )

            for index in dataframe.index[
                mask.fillna(False)
            ]:

                self.apply_correction(
                    name,
                    index,
                    column,
                    normalized.loc[index],
                    "lowercase",
                    "Standardized approved business category",
                )

    def standardize_dates(self):

        for name, columns in DATE_FIELDS.items():

            dataframe = self.tables[name]

            for column in columns:

                series = dataframe[column].astype(
                    "string"
                )

                alternative = pd.to_datetime(
                    series,
                    format="%d/%m/%Y",
                    errors="coerce",
                )

                mask = (
                    series.str.fullmatch(
                        r"\d{2}/\d{2}/\d{4}",
                        na=False,
                    )
                    & alternative.notna()
                )

                for index in dataframe.index[mask]:

                    self.apply_correction(
                        name,
                        index,
                        column,
                        alternative.loc[index].strftime(
                            "%Y-%m-%d"
                        ),
                        "date_format",
                        "Converted day/month/year to ISO format",
                    )

    def handle_missing_attributes(self):

        for name, columns in REQUIRED_FIELDS.items():

            dataframe = self.tables[name]

            for column in columns:

                series = dataframe[column]

                mask = (
                    series.isna()
                    | series.astype("string")
                    .str.strip().eq("")
                )

                for index in dataframe.index[
                    mask.fillna(False)
                ]:

                    self.apply_correction(
                        name,
                        index,
                        column,
                        "Unknown",
                        "missing",
                        "Original descriptive value unavailable",
                        action="Imputed Unknown",
                    )

    def reconcile_sales_quantities(self):

        name = "sales_order_items"

        dataframe = self.tables[name]

        invalid = (
            dataframe["ordered_quantity"] <= 0
        )

        for index in dataframe.index[invalid]:

            dispatched = dataframe.at[
                index, "dispatched_quantity"
            ]

            outstanding = dataframe.at[
                index, "outstanding_quantity"
            ]

            delivered = dataframe.at[
                index, "delivered_quantity"
            ]

            recovered = dispatched + outstanding

            if (
                np.isfinite(recovered)
                and recovered > 0
                and dispatched >= delivered >= 0
                and outstanding >= 0
                and float(recovered).is_integer()
            ):

                self.apply_correction(
                    name,
                    index,
                    "ordered_quantity",
                    int(recovered),
                    "negative",
                    "Reconciled dispatched and outstanding quantities",
                    action="Recovered",
                )

    def reconcile_receipt_quantities(self):

        name = "goods_receipt_items"

        dataframe = self.tables[name]

        invalid = (
            dataframe["accepted_quantity"] < 0
        )

        for index in dataframe.index[invalid]:

            received = dataframe.at[
                index, "received_quantity"
            ]

            rejected = dataframe.at[
                index, "rejected_quantity"
            ]

            recovered = round(
                received - rejected,
                3,
            )

            if (
                np.isfinite(recovered)
                and received > 0
                and 0 <= rejected <= received
            ):

                self.apply_correction(
                    name,
                    index,
                    "accepted_quantity",
                    recovered,
                    "negative",
                    "Reconciled received and rejected quantities",
                    action="Recovered",
                )

    def reconcile_supplier_references(self):

        name = "purchase_orders"

        orders = self.tables[name]

        deliveries = self.tables[
            "inbound_deliveries"
        ]

        valid_suppliers = set(
            self.tables["suppliers"]["supplier_id"]
        )

        invalid = ~orders["supplier_id"].isin(
            valid_suppliers
        )

        for index in orders.index[invalid]:

            po_id = orders.at[index, "po_id"]

            candidates = deliveries.loc[
                deliveries["po_id"] == po_id,
                "supplier_id",
            ]

            unique = candidates.dropna().unique()

            if (
                len(unique) == 1
                and candidates.notna().all()
                and unique[0] in valid_suppliers
            ):

                self.apply_correction(
                    name,
                    index,
                    "supplier_id",
                    unique[0],
                    "orphan_key",
                    "Recovered supplier from related inbound deliveries",
                    action="Recovered",
                )

    def quarantine_unresolved_records(self):

        remaining = DataProfiler(
            self.tables
        ).run()

        for name, issues in remaining.groupby(
            "table_name"
        ):

            dataframe = self.tables[name]

            primary_key = PRIMARY_KEYS[name]

            affected_ids = set(
                issues["record_id"].dropna()
            )

            mask = dataframe[primary_key].isin(
                affected_ids
            )

            if issues["record_id"].isna().any():
                mask |= dataframe[primary_key].isna()

            quarantined = dataframe.loc[
                mask
            ].copy()

            reason_lookup = (
                issues.dropna(subset=["record_id"])
                .groupby("record_id")["issue_type"]
                .agg(
                    lambda values: " | ".join(
                        sorted(set(values))
                    )
                )
            )

            quarantined["quarantine_reason"] = (
                quarantined[primary_key]
                .map(reason_lookup)
                .fillna("missing_key")
            )

            self.quarantine[name] = quarantined

            for issue in issues.itertuples():

                self.record_action(
                    name,
                    issue.record_id,
                    issue.column_name,
                    issue.issue_type,
                    issue.observed_value,
                    None,
                    "Quarantined",
                    "Insufficient evidence for safe correction",
                )

            self.tables[name] = dataframe.loc[
                ~mask
            ].copy()

    def run(self):

        self.remove_duplicates()

        self.standardize_whitespace()

        self.standardize_categories()

        self.standardize_dates()

        self.handle_missing_attributes()

        self.reconcile_sales_quantities()

        self.reconcile_receipt_quantities()

        self.reconcile_supplier_references()

        self.quarantine_unresolved_records()

        return (
            self.tables,
            self.quarantine,
            pd.DataFrame(
                self.audit,
                columns=AUDIT_COLUMNS,
            ),
        )


def main():

    source_tables = load_source_extracts()

    cleaner = DataCleaner(source_tables)

    cleaned, quarantine, audit = cleaner.run()

    cleaned_dir = PROCESSED_DATA_DIR / "cleaned"

    quarantine_dir = PROCESSED_DATA_DIR / "quarantine"

    report_dir = PROCESSED_DATA_DIR / "validation"

    for directory in [
        cleaned_dir,
        quarantine_dir,
        report_dir,
    ]:

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

    for name, dataframe in cleaned.items():

        dataframe.to_csv(
            cleaned_dir / f"{name}.csv",
            index=False,
        )

    for name, dataframe in quarantine.items():

        dataframe.to_csv(
            quarantine_dir / f"{name}.csv",
            index=False,
        )

    audit.to_csv(
        report_dir / "cleaning_audit.csv",
        index=False,
    )

    summary = (
        audit.groupby(
            ["table_name", "issue_type", "action"]
        )
        .size()
        .reset_index(name="issue_count")
    )

    summary.to_csv(
        report_dir / "cleaning_summary.csv",
        index=False,
    )

    source_count = sum(
        map(len, source_tables.values())
    )

    cleaned_count = sum(
        map(len, cleaned.values())
    )

    quarantine_count = sum(
        map(len, quarantine.values())
    )

    duplicate_count = int(
        audit["action"]
        .eq("Removed Duplicate").sum()
    )

    reconciled_count = (
        cleaned_count
        + quarantine_count
        + duplicate_count
    )

    print("\nERP DATA CLEANING")
    print("-" * 60)

    print(f"Source records: {source_count:,}")
    print(f"Cleaned records: {cleaned_count:,}")
    print(f"Quarantined records: {quarantine_count:,}")
    print(f"Duplicates removed: {duplicate_count:,}")
    print(f"Cleaning actions: {len(audit):,}")

    print("\nAction distribution")

    print(
        audit["action"]
        .value_counts()
        .to_string()
    )

    print("\nQuarantined tables")

    for name, dataframe in quarantine.items():

        print(f"{name:<30}: {len(dataframe):,}")

    print(
        "\nRecord count reconciliation: "
        + (
            "PASS"
            if source_count == reconciled_count
            else "FAIL"
        )
    )

    if source_count != reconciled_count:
        raise SystemExit(1)

    print(f"\nCleaned data: {cleaned_dir}")
    print(f"Quarantine: {quarantine_dir}")
    print(f"Audit reports: {report_dir}")


if __name__ == "__main__":
    main()