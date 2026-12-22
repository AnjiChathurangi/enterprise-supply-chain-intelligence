"""Generate ERP extracts containing controlled data quality issues."""

import numpy as np
import pandas as pd

from src.config.settings import (
    RANDOM_SEED,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
)

from src.data_quality.integrity_validator import (
    PRIMARY_KEYS,
    load_erp_tables,
)


ISSUE_RULES = (
    ("suppliers", "country", "missing", 0.05),
    ("customers", "customer_segment", "missing", 0.03),
    ("products", "product_category", "missing", 0.03),

    ("suppliers", "supplier_name", "whitespace", 0.10),
    ("customers", "market_type", "lowercase", 0.08),
    ("materials", "material_category", "lowercase", 0.05),

    ("purchase_orders", "supplier_id", "whitespace", 0.01),

    ("purchase_orders", "order_date", "date_format", 0.02),
    ("sales_orders", "order_date", "date_format", 0.02),

    ("shipments", "transport_mode", "invalid_category", 0.002),

    ("sales_order_items", "ordered_quantity", "negative", 0.001),
    ("goods_receipt_items", "accepted_quantity", "negative", 0.001),

    ("purchase_orders", "supplier_id", "orphan_key", 0.001),
)


DUPLICATE_RULES = {
    "purchase_orders": 0.005,
    "sales_orders": 0.005,
    "inventory_movements": 0.002,
    "goods_receipt_items": 0.003,
}


def generate_source_extracts(
    reference_tables: dict[str, pd.DataFrame],
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Introduce reproducible issues without changing reference data."""

    rng = np.random.default_rng(RANDOM_SEED + 10)

    extracts = {
        name: dataframe.copy(deep=True)
        for name, dataframe in reference_tables.items()
    }

    issue_log = []

    # Prevent multiple injected issues from overwriting
    # the same cell.
    modified_cells = set()

    for table_name, column, issue_type, rate in ISSUE_RULES:

        dataframe = extracts[table_name]

        primary_key = PRIMARY_KEYS[table_name]

        candidates = [
            index
            for index in dataframe.index[
                dataframe[column].notna()
            ]
            if (table_name, column, index)
            not in modified_cells
        ]

        if issue_type == "negative":

            candidates = [
                index
                for index in candidates
                if dataframe.at[index, column] > 0
            ]

        count = min(
            len(candidates),
            max(1, round(len(dataframe) * rate)),
        )

        if count == 0:
            continue

        selected = rng.choice(
            candidates,
            size=count,
            replace=False,
        )

        for index in selected:

            original = dataframe.at[index, column]

            if issue_type == "missing":

                replacement = pd.NA

            elif issue_type == "whitespace":

                replacement = f"  {original}  "

            elif issue_type == "lowercase":

                replacement = str(original).lower()

            elif issue_type == "date_format":

                replacement = pd.Timestamp(
                    original
                ).strftime("%d/%m/%Y")

            elif issue_type == "invalid_category":

                replacement = "UNKNOWN_MODE"

            elif issue_type == "negative":

                replacement = -abs(original)

            elif issue_type == "orphan_key":

                replacement = "SUP999999"

            else:

                raise ValueError(
                    f"Unsupported issue: {issue_type}"
                )

            dataframe.at[index, column] = replacement

            modified_cells.add(
                (table_name, column, index)
            )

            issue_log.append({
                "table_name": table_name,
                "record_id": dataframe.at[index, primary_key],
                "column_name": column,
                "issue_type": issue_type,
                "original_value": original,
                "modified_value": replacement,
            })

    # Introduce exact duplicate records after cell modifications.
    for table_name, rate in DUPLICATE_RULES.items():

        dataframe = extracts[table_name]

        primary_key = PRIMARY_KEYS[table_name]

        count = min(
            len(dataframe),
            max(1, round(len(dataframe) * rate)),
        )

        if count == 0:
            continue

        selected = rng.choice(
            dataframe.index,
            size=count,
            replace=False,
        )

        duplicates = dataframe.loc[selected].copy()

        for record_id in duplicates[primary_key]:

            issue_log.append({
                "table_name": table_name,
                "record_id": record_id,
                "column_name": "*",
                "issue_type": "duplicate_record",
                "original_value": record_id,
                "modified_value": record_id,
            })

        extracts[table_name] = pd.concat(
            [dataframe, duplicates],
            ignore_index=True,
        )

    return extracts, pd.DataFrame(issue_log)


def main():

    reference_tables = load_erp_tables()

    extracts, issue_log = generate_source_extracts(
        reference_tables
    )

    extract_dir = RAW_DATA_DIR / "extracts"

    report_dir = PROCESSED_DATA_DIR / "validation"

    extract_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    for name, dataframe in extracts.items():

        dataframe.to_csv(
            extract_dir / f"{name}.csv",
            index=False,
            encoding="utf-8",
        )

    issue_log.to_csv(
        report_dir / "injected_issue_log.csv",
        index=False,
    )

    summary = (
        issue_log.groupby(
            ["table_name", "issue_type"]
        )
        .size()
        .reset_index(name="issue_count")
    )

    summary.to_csv(
        report_dir / "injected_issue_summary.csv",
        index=False,
    )

    reference_count = sum(
        len(df) for df in reference_tables.values()
    )

    extract_count = sum(
        len(df) for df in extracts.values()
    )

    print("\nERP SOURCE EXTRACT GENERATION")
    print("-" * 65)

    print(f"Tables exported: {len(extracts)}")
    print(f"Reference records: {reference_count:,}")
    print(f"Extract records: {extract_count:,}")
    print(f"Additional duplicate records: {extract_count-reference_count:,}")
    print(f"Injected issues: {len(issue_log):,}")

    print("\nIssue distribution")

    print(
        issue_log["issue_type"]
        .value_counts()
        .to_string()
    )

    print(f"\nExtract directory: {extract_dir}")
    print(f"Validation reports: {report_dir}")


if __name__ == "__main__":
    main()