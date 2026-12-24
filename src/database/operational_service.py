"""Controlled operational database services."""

from decimal import Decimal, InvalidOperation

import pyodbc

from src.database.connection import database_connection


class PricingOperationError(RuntimeError):
    """Raised when a database pricing operation fails."""


def validate_positive_decimal(value, field_name):
    """Convert a value to a finite positive Decimal."""

    try:

        result = Decimal(str(value))

    except (InvalidOperation, ValueError, TypeError) as exc:

        raise ValueError(
            f"{field_name} must be a valid number."
        ) from exc

    if not result.is_finite() or result <= 0:

        raise ValueError(
            f"{field_name} must be finite and positive."
        )

    return result


def update_supplier_material_price(
    connection,
    supplier_material_id,
    new_unit_price,
    exchange_rate,
    expected_current_price,
    expected_current_price_lkr,
):
    """Execute a controlled pricing operation.

    Transaction ownership remains with the caller.
    The caller must commit or roll back the connection.
    """

    if (
        not isinstance(supplier_material_id, str)
        or not supplier_material_id.strip()
        or len(supplier_material_id.strip()) > 30
    ):

        raise ValueError(
            "A valid supplier-material ID is required."
        )

    parameters = (

        supplier_material_id.strip(),

        validate_positive_decimal(
            new_unit_price,
            "New unit price",
        ),

        validate_positive_decimal(
            exchange_rate,
            "Exchange rate",
        ),

        validate_positive_decimal(
            expected_current_price,
            "Expected current price",
        ),

        validate_positive_decimal(
            expected_current_price_lkr,
            "Expected current LKR price",
        ),
    )

    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            EXEC reporting.usp_update_supplier_material_price

                @SupplierMaterialID = ?,

                @NewUnitPrice = ?,

                @ExchangeRate = ?,

                @ExpectedCurrentPrice = ?,

                @ExpectedCurrentPriceLKR = ?;
            """,
            parameters,
        )

        columns = [
            column[0]
            for column in cursor.description
        ]

        row = cursor.fetchone()

        if row is None:

            raise PricingOperationError(
                "Pricing procedure returned no result."
            )

        return dict(zip(columns, row))

    except pyodbc.Error as exc:

        raise PricingOperationError(
            f"Supplier pricing operation failed: {exc}"
        ) from exc

    finally:

        cursor.close()


def apply_supplier_material_price(
    supplier_material_id,
    new_unit_price,
    exchange_rate,
    expected_current_price,
    expected_current_price_lkr,
):
    """Execute and commit an independent pricing operation."""

    with database_connection() as connection:

        result = update_supplier_material_price(
            connection=connection,
            supplier_material_id=supplier_material_id,
            new_unit_price=new_unit_price,
            exchange_rate=exchange_rate,
            expected_current_price=expected_current_price,
            expected_current_price_lkr=expected_current_price_lkr,
        )

    return result