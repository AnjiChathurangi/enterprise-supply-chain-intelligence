"""Profile ERP source extracts and identify data quality issues."""

import pandas as pd

from src.config.settings import (
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
)

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    FOREIGN_KEYS,
)

from src.data_quality.data_dictionary import (
    generate_data_dictionary,
)

from src.data_quality.quality_rules import (
    REQUIRED_FIELDS,
    CATEGORY_DOMAINS,
    DATE_FIELDS,
    POSITIVE_FIELDS,
    NON_NEGATIVE_FIELDS,
    ISSUE_SEVERITY,
)


ISSUE_COLUMNS = [
    "table_name",
    "record_id",
    "column_name",
    "issue_type",
    "observed_value",
    "severity",
]


def load_source_extracts() -> dict[str, pd.DataFrame]:
    """Load ERP source extracts."""

    extract_dir = RAW_DATA_DIR / "extracts"

    return {
        name: pd.read_csv(
            extract_dir / f"{name}.csv",
            low_memory=False,
        )
        for name in PRIMARY_KEYS
    }


class DataProfiler:
    """Identify record-level data quality issues."""

    def __init__(self, tables):

        self.tables = tables

        self.issues = []

        # Remove exact duplicates from the profiling view
        # to avoid counting their other issues twice.
        self.unique_tables = {
            name: dataframe.drop_duplicates().copy()
            for name, dataframe in tables.items()
        }

    def record_issues(
        self,
        table_name,
        dataframe,
        column,
        mask,
        issue_type,
    ):
        """Record affected rows for a validation rule."""

        affected = dataframe.loc[
            mask.fillna(False)
        ]

        primary_key = PRIMARY_KEYS[table_name]

        for _, row in affected.iterrows():

            self.issues.append({
                "table_name": table_name,
                "record_id": row[primary_key],
                "column_name": column,
                "issue_type": issue_type,
                "observed_value": (
                    row[column]
                    if column != "*"
                    else row[primary_key]
                ),
                "severity": ISSUE_SEVERITY[issue_type],
            })

    def profile_duplicates(self):
        """Detect exact duplicates and conflicting keys."""

        for name, dataframe in self.tables.items():

            self.record_issues(
                name,
                dataframe,
                "*",
                dataframe.duplicated(keep="first"),
                "duplicate_record",
            )

            unique = self.unique_tables[name]

            key = PRIMARY_KEYS[name]

            self.record_issues(
                name,
                unique,
                key,
                unique[key].duplicated(keep=False),
                "duplicate_key",
            )

            self.record_issues(
                name,
                unique,
                key,
                unique[key].isna(),
                "missing_key",
            )

    def profile_missing_values(self):
        """Detect missing required business attributes."""

        for name, columns in REQUIRED_FIELDS.items():

            dataframe = self.unique_tables[name]

            for column in columns:

                series = dataframe[column]

                missing = (
                    series.isna()
                    | series.astype("string")
                    .str.strip().eq("")
                )

                self.record_issues(
                    name,
                    dataframe,
                    column,
                    missing,
                    "missing",
                )

    def profile_whitespace(self):
        """Detect leading and trailing whitespace."""

        for name, dataframe in self.unique_tables.items():

            text_columns = dataframe.select_dtypes(
                include=["object", "string"]
            ).columns

            for column in text_columns:

                series = dataframe[column].astype(
                    "string"
                )

                invalid = (
                    series.notna()
                    & series.ne(series.str.strip())
                )

                self.record_issues(
                    name,
                    dataframe,
                    column,
                    invalid,
                    "whitespace",
                )

    def profile_categories(self):
        """Detect inconsistent and invalid categories."""

        for (
            name,
            column,
        ), allowed_values in CATEGORY_DOMAINS.items():

            dataframe = self.unique_tables[name]

            series = (
                dataframe[column]
                .astype("string")
                .str.strip()
            )

            normalized_values = {
                value.casefold(): value
                for value in allowed_values
            }

            normalized = (
                series.str.casefold()
                .map(normalized_values)
            )

            inconsistent = (
                series.notna()
                & normalized.notna()
                & series.ne(normalized)
            )

            invalid = (
                series.notna()
                & normalized.isna()
            )

            self.record_issues(
                name,
                dataframe,
                column,
                inconsistent,
                "lowercase",
            )

            self.record_issues(
                name,
                dataframe,
                column,
                invalid,
                "invalid_category",
            )

    def profile_dates(self):
        """Detect inconsistent or invalid date formats."""

        for name, columns in DATE_FIELDS.items():

            dataframe = self.unique_tables[name]

            for column in columns:

                series = (
                    dataframe[column]
                    .astype("string")
                    .str.strip()
                )

                iso_dates = pd.to_datetime(
                    series,
                    format="%Y-%m-%d",
                    errors="coerce",
                )

                alternative_dates = pd.to_datetime(
                    series,
                    format="%d/%m/%Y",
                    errors="coerce",
                )

                iso_pattern = series.str.fullmatch(
                    r"\d{4}-\d{2}-\d{2}",
                    na=False,
                )

                valid_iso = (
                    iso_pattern & iso_dates.notna()
                )

                inconsistent = (
                    series.notna()
                    & ~valid_iso
                    & alternative_dates.notna()
                )

                invalid = (
                    series.notna()
                    & ~valid_iso
                    & alternative_dates.isna()
                )

                self.record_issues(
                    name,
                    dataframe,
                    column,
                    inconsistent,
                    "date_format",
                )

                self.record_issues(
                    name,
                    dataframe,
                    column,
                    invalid,
                    "invalid_date",
                )

    def profile_numeric_values(self):
        """Detect invalid transaction quantities."""

        rules = (
            (POSITIVE_FIELDS, True),
            (NON_NEGATIVE_FIELDS, False),
        )

        for fields, strictly_positive in rules:

            for name, columns in fields.items():

                dataframe = self.unique_tables[name]

                for column in columns:

                    numeric = pd.to_numeric(
                        dataframe[column],
                        errors="coerce",
                    )

                    invalid = numeric.isna()

                    if strictly_positive:
                        negative = numeric <= 0
                    else:
                        negative = numeric < 0

                    self.record_issues(
                        name,
                        dataframe,
                        column,
                        invalid,
                        "invalid_numeric",
                    )

                    self.record_issues(
                        name,
                        dataframe,
                        column,
                        negative,
                        "negative",
                    )

    def profile_foreign_keys(self):
        """Detect unresolved foreign key references."""

        for child, column, parent in FOREIGN_KEYS:

            dataframe = self.unique_tables[child]

            parent_key = PRIMARY_KEYS[parent]

            child_values = (
                dataframe[column]
                .astype("string")
                .str.strip()
            )

            parent_values = (
                self.unique_tables[parent][parent_key]
                .astype("string")
                .str.strip()
            )

            invalid = (
                child_values.isna()
                | ~child_values.isin(parent_values)
            )

            self.record_issues(
                child,
                dataframe,
                column,
                invalid,
                "orphan_key",
            )

    def run(self) -> pd.DataFrame:
        """Execute all configured profiling rules."""

        self.issues.clear()

        self.profile_duplicates()
        self.profile_missing_values()
        self.profile_whitespace()
        self.profile_categories()
        self.profile_dates()
        self.profile_numeric_values()
        self.profile_foreign_keys()

        return pd.DataFrame(
            self.issues,
            columns=ISSUE_COLUMNS,
        )


def main():

    tables = load_source_extracts()

    table_profile, column_profile = (
        generate_data_dictionary(tables)
    )

    profiler = DataProfiler(tables)

    issues = profiler.run()

    output_dir = PROCESSED_DATA_DIR / "profiling"

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    issue_summary = (
        issues.groupby(
            ["table_name", "issue_type", "severity"]
        )
        .size()
        .reset_index(name="issue_count")
    )

    reports = {
        "source_table_profile": table_profile,
        "source_column_profile": column_profile,
        "detected_issues": issues,
        "detected_issue_summary": issue_summary,
    }

    for name, dataframe in reports.items():

        dataframe.to_csv(
            output_dir / f"{name}.csv",
            index=False,
        )

    print("\nERP SOURCE DATA PROFILING")
    print("-" * 60)

    print(f"Tables profiled: {len(tables)}")

    print(
        f"Records profiled: "
        f"{sum(map(len, tables.values())):,}"
    )

    print(f"Detected issues: {len(issues):,}")

    print(
        f"Affected tables: "
        f"{issues['table_name'].nunique()}"
    )

    print("\nIssue distribution")

    print(
        issues["issue_type"]
        .value_counts()
        .to_string()
    )

    print("\nSeverity distribution")

    print(
        issues["severity"]
        .value_counts()
        .to_string()
    )

    print(f"\nProfiling reports: {output_dir}")


if __name__ == "__main__":
    main()