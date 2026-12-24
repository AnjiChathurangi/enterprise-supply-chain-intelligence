"""Validate operational database definitions against ERP source files."""

from decimal import Decimal

import pandas as pd

from src.config.settings import PROCESSED_DATA_DIR
from src.database.connection import database_connection
from src.database.table_registry import TABLE_SCHEMAS
from src.data_quality.integrity_validator import PRIMARY_KEYS

def validate_schema_compatibility():
    """Check source columns and values against SQL Server metadata."""

    source_dir = PROCESSED_DATA_DIR / "validated"

    query = """
        SELECT
            TABLE_SCHEMA,
            TABLE_NAME,
            COLUMN_NAME,
            DATA_TYPE,
            IS_NULLABLE,
            CHARACTER_MAXIMUM_LENGTH,
            NUMERIC_PRECISION,
            NUMERIC_SCALE
        FROM INFORMATION_SCHEMA.COLUMNS
        ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION;
    """

    with database_connection() as connection:

        cursor = connection.cursor()

        try:
            cursor.execute(query)

            metadata = pd.DataFrame.from_records(
                [tuple(row) for row in cursor.fetchall()],
                columns=[
                    column[0]
                    for column in cursor.description
                ],
            )

        finally:
            cursor.close()

    results = []
    issues = []

    integer_limits = {
        "tinyint": (0, 255),
        "smallint": (-32768, 32767),
        "int": (-2147483648, 2147483647),
        "bigint": (-9223372036854775808, 9223372036854775807),
    }

    if set(TABLE_SCHEMAS) != set(PRIMARY_KEYS):
        raise ValueError("Table registry and primary key registry differ.")

    for table_name, schema_name in TABLE_SCHEMAS.items():

        source = pd.read_csv(
            source_dir / f"{table_name}.csv",
            dtype=str,
            keep_default_na=False,
        )

        definition = metadata.loc[
            (metadata["TABLE_SCHEMA"] == schema_name)
            & (metadata["TABLE_NAME"] == table_name)
        ]

        table_issues = []

        def record_issue(column, issue, count):
            if count:
                table_issues.append({
                    "schema": schema_name,
                    "table": table_name,
                    "column": column,
                    "issue": issue,
                    "affected_records": int(count),
                })

        source_columns = set(source.columns)
        sql_columns = set(definition["COLUMN_NAME"])

        for column in sorted(source_columns - sql_columns):
            record_issue(column, "Missing SQL column", 1)

        for column in sorted(sql_columns - source_columns):
            record_issue(column, "Missing source column", 1)

        for column in definition.itertuples(index=False):

            name = column.COLUMN_NAME

            if name not in source.columns:
                continue

            values = source[name]
            missing = values.str.strip().eq("")
            present = values.loc[~missing]

            if column.IS_NULLABLE == "NO":
                record_issue(
                    name, "NULL not permitted", missing.sum()
                )

            data_type = column.DATA_TYPE

            if data_type in {"varchar", "nvarchar", "char", "nchar"}:

                maximum_length = int(column.CHARACTER_MAXIMUM_LENGTH)

                if maximum_length != -1:
                    record_issue(
                        name,
                        "Text exceeds declared length",
                        present.str.len().gt(maximum_length).sum(),
                    )

            elif data_type in integer_limits:

                numeric = pd.to_numeric(present, errors="coerce")
                lower, upper = integer_limits[data_type]

                invalid = (
                    numeric.isna()
                    | numeric.lt(lower)
                    | numeric.gt(upper)
                    | numeric.mod(1).ne(0)
                )

                record_issue(
                    name, "Invalid integer value", invalid.sum()
                )

            elif data_type in {"decimal", "numeric"}:

                precision = int(column.NUMERIC_PRECISION)
                scale = int(column.NUMERIC_SCALE)

                limit = Decimal(10) ** (precision - scale)

                invalid = 0
                excess_scale = 0

                for value in present:

                    try:
                        number = Decimal(value)

                        if not number.is_finite() or abs(number) >= limit:
                            invalid += 1
                            continue

                        normalized = number.normalize()
                        decimal_places = max(
                            0, -normalized.as_tuple().exponent
                        )

                        if decimal_places > scale:
                            excess_scale += 1

                    except ArithmeticError:
                        invalid += 1

                record_issue(
                    name, "Invalid decimal or overflow", invalid
                )

                record_issue(
                    name, "Source precision exceeds SQL scale", excess_scale
                )

            elif data_type == "date":

                dates = pd.to_datetime(
                    present,
                    format="%Y-%m-%d",
                    errors="coerce",
                )

                record_issue(
                    name, "Invalid date", dates.isna().sum()
                )

            elif data_type == "bit":

                valid = present.str.lower().isin(
                    {"true", "false", "0", "1"}
                )

                record_issue(
                    name, "Invalid boolean value", (~valid).sum()
                )

        issues.extend(table_issues)

        results.append({
            "schema": schema_name,
            "table": table_name,
            "source_rows": len(source),
            "source_columns": len(source_columns),
            "sql_columns": len(sql_columns),
            "issue_count": len(table_issues),
            "status": "PASS" if not table_issues else "REVIEW",
        })

    return pd.DataFrame(results), pd.DataFrame(issues)


def main():

    report, issues = validate_schema_compatibility()

    output_dir = PROCESSED_DATA_DIR / "validation"
    output_dir.mkdir(parents=True, exist_ok=True)

    report.to_csv(
        output_dir / "database_schema_compatibility.csv",
        index=False,
    )

    issues.to_csv(
        output_dir / "database_schema_issues.csv",
        index=False,
    )

    print(report.to_string(index=False))

    print("\nSchema validation summary")
    print(f"Tables checked: {len(report)}")
    print(f"Source records: {report['source_rows'].sum():,}")
    print(f"Passed: {report['status'].eq('PASS').sum()}")
    print(f"Requires review: {report['status'].eq('REVIEW').sum()}")

    if not issues.empty:
        print("\nCompatibility issues:")
        print(issues.to_string(index=False))
        raise SystemExit(1)

    print("\nDatabase schema compatibility: PASS")


if __name__ == "__main__":
    main()