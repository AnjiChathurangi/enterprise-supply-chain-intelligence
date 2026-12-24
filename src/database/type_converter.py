"""Convert validated CSV values into SQL-compatible Python types."""

from datetime import date
from decimal import Decimal


TEXT_TYPES = {
    "varchar",
    "nvarchar",
    "char",
    "nchar",
}

INTEGER_TYPES = {
    "tinyint",
    "smallint",
    "int",
    "bigint",
}

DECIMAL_TYPES = {
    "decimal",
    "numeric",
}


def convert_sql_value(value, data_type, nullable):
    """Convert one CSV value according to SQL Server metadata."""

    if value is None or str(value).strip() == "":

        if nullable:
            return None

        raise ValueError(
            "NULL value encountered in a required column."
        )

    if data_type in TEXT_TYPES:
        return str(value)

    if data_type in INTEGER_TYPES:

        number = Decimal(str(value))

        if (
            not number.is_finite()
            or number != number.to_integral_value()
        ):
            raise ValueError(
                f"Invalid integer value: {value}"
            )

        return int(number)

    if data_type in DECIMAL_TYPES:

        number = Decimal(str(value))

        if not number.is_finite():
            raise ValueError(
                f"Invalid decimal value: {value}"
            )

        return number

    if data_type == "date":
        return date.fromisoformat(str(value))

    if data_type == "bit":

        normalized = str(value).strip().lower()

        if normalized in {"true", "1"}:
            return True

        if normalized in {"false", "0"}:
            return False

        raise ValueError(
            f"Invalid boolean value: {value}"
        )

    raise ValueError(
        f"Unsupported SQL data type: {data_type}"
    )


def convert_batch(rows, column_definitions):
    """Convert a batch of source records into SQL parameter tuples."""

    converted_rows = []

    for row_number, row in enumerate(rows, start=1):

        converted = []

        for value, column in zip(
            row,
            column_definitions,
            strict=True,
        ):

            try:

                converted.append(
                    convert_sql_value(
                        value=value,
                        data_type=column["data_type"],
                        nullable=column["nullable"],
                    )
                )

            except (ValueError, ArithmeticError) as exc:

                raise ValueError(
                    f"Conversion failed at batch row {row_number}, "
                    f"column '{column['column_name']}': {value!r}"
                ) from exc

        converted_rows.append(tuple(converted))

    return converted_rows