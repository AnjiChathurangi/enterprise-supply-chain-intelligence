"""Integration tests for transactional supplier pricing."""

from decimal import Decimal

import pyodbc
import pytest

from src.database.connection import database_connection

from src.database.operational_service import (
    PricingOperationError,
    update_supplier_material_price,
    validate_positive_decimal,
)


@pytest.fixture
def connection():

    with database_connection() as conn:

        try:

            yield conn

        finally:

            conn.rollback()


def fetch_rows(connection, query, parameters=()):

    cursor = connection.cursor()

    try:

        cursor.execute(query, parameters)

        columns = [
            column[0]
            for column in cursor.description
        ]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    finally:

        cursor.close()


def execute(connection, query, parameters=()):

    cursor = connection.cursor()

    try:

        cursor.execute(query, parameters)

    finally:

        cursor.close()


def scalar(connection, query, parameters=()):

    return next(
        iter(
            fetch_rows(
                connection,
                query,
                parameters,
            )[0].values()
        )
    )


def get_price(connection, relationship_id):

    return fetch_rows(
        connection,
        """
        SELECT
            supplier_material_id,
            supplier_id,
            currency,
            unit_price,
            unit_price_lkr

        FROM master.supplier_materials

        WHERE supplier_material_id = ?;
        """,
        (relationship_id,),
    )[0]


def get_audit_count(connection, relationship_id):

    return scalar(
        connection,
        """
        SELECT COUNT_BIG(*)

        FROM audit.supplier_material_history

        WHERE supplier_material_id = ?;
        """,
        (relationship_id,),
    )


@pytest.fixture
def domestic_relationship(connection):

    return fetch_rows(
        connection,
        """
        SELECT TOP (1)

            sm.supplier_material_id,
            sm.supplier_id,
            sm.currency,
            sm.unit_price,
            sm.unit_price_lkr

        FROM master.supplier_materials AS sm

        INNER JOIN master.suppliers AS s
            ON sm.supplier_id = s.supplier_id

        WHERE sm.currency = 'LKR'

          AND sm.supplier_material_status = 'Active'

          AND s.supplier_status = 'Active'

        ORDER BY sm.supplier_material_id;
        """,
    )[0]


@pytest.fixture
def international_relationship(connection):

    return fetch_rows(
        connection,
        """
        SELECT TOP (1)

            sm.supplier_material_id,
            sm.supplier_id,
            sm.currency,
            sm.unit_price,
            sm.unit_price_lkr

        FROM master.supplier_materials AS sm

        INNER JOIN master.suppliers AS s
            ON sm.supplier_id = s.supplier_id

        WHERE sm.currency = 'USD'

          AND sm.supplier_material_status = 'Active'

          AND s.supplier_status = 'Active'

        ORDER BY sm.supplier_material_id;
        """,
    )[0]


def call_procedure(connection, record, **overrides):

    parameters = {

        "supplier_material_id":
            record["supplier_material_id"],

        "new_unit_price":
            record["unit_price"] + Decimal("10"),

        "exchange_rate":
            Decimal("1"),

        "expected_current_price":
            record["unit_price"],

        "expected_current_price_lkr":
            record["unit_price_lkr"],

    }

    parameters.update(overrides)

    return fetch_rows(
        connection,
        """
        EXEC reporting.usp_update_supplier_material_price
            ?, ?, ?, ?, ?;
        """,
        tuple(parameters.values()),
    )[0]


# =============================================
# Procedure registration
# =============================================

def test_pricing_procedure_exists(connection):

    assert scalar(
        connection,
        """
        SELECT OBJECT_ID(
            'reporting.usp_update_supplier_material_price',
            'P'
        );
        """,
    ) is not None


# =============================================
# Successful pricing operations
# =============================================

def test_domestic_price_update(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    result = call_procedure(connection, record)

    assert result["operation_status"] == "UPDATED"

    assert result["updated"]

    assert result["new_unit_price"] == (
        record["unit_price"] + Decimal("10")
    )

    assert result["new_unit_price_lkr"] == (
        result["new_unit_price"]
    )

    current = get_price(
        connection,
        record["supplier_material_id"],
    )

    assert current["unit_price"] == (
        result["new_unit_price"]
    )

    assert current["unit_price_lkr"] == (
        result["new_unit_price_lkr"]
    )


def test_international_price_conversion(
    connection,
    international_relationship,
):

    record = international_relationship

    result = call_procedure(
        connection,
        record,
        new_unit_price=Decimal("2.50"),
        exchange_rate=Decimal("300"),
    )

    assert result["new_unit_price_lkr"] == (
        Decimal("750")
    )

    current = get_price(
        connection,
        record["supplier_material_id"],
    )

    assert current["unit_price"] == Decimal("2.50")

    assert current["unit_price_lkr"] == Decimal("750")


def test_pricing_result_contract(
    connection,
    domestic_relationship,
):

    result = call_procedure(
        connection,
        domestic_relationship,
    )

    assert set(result) == {

        "supplier_material_id",
        "currency",
        "old_unit_price",
        "new_unit_price",
        "old_unit_price_lkr",
        "new_unit_price_lkr",
        "exchange_rate",
        "price_change_lkr",
        "updated",
        "operation_status",

    }

    assert result["price_change_lkr"] == (

        result["new_unit_price_lkr"]

        - result["old_unit_price_lkr"]

    )


def test_no_change_does_not_create_audit(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    relationship_id = record["supplier_material_id"]

    before = get_audit_count(
        connection,
        relationship_id,
    )

    result = call_procedure(
        connection,
        record,
        new_unit_price=record["unit_price"],
    )

    assert result["operation_status"] == "NO_CHANGE"

    assert not result["updated"]

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before


# =============================================
# Audit integration
# =============================================

def test_successful_update_creates_one_audit(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    relationship_id = record["supplier_material_id"]

    before = get_audit_count(
        connection,
        relationship_id,
    )

    call_procedure(connection, record)

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before + 1


def test_audit_price_values(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    result = call_procedure(connection, record)

    audit = fetch_rows(
        connection,
        """
        SELECT TOP (1) *

        FROM audit.vw_supplier_material_changes

        WHERE supplier_material_id = ?

        ORDER BY audit_id DESC;
        """,
        (record["supplier_material_id"],),
    )[0]

    assert audit["operation_type"] == "UPDATE"

    assert audit["old_unit_price_lkr"] == (
        record["unit_price_lkr"]
    )

    assert audit["new_unit_price_lkr"] == (
        result["new_unit_price_lkr"]
    )


# =============================================
# Business rule validation
# =============================================

@pytest.mark.parametrize(
    "overrides,error_number",
    [
        (
            {"supplier_material_id": None},
            "50100",
        ),
        (
            {"supplier_material_id": ""},
            "50100",
        ),
        (
            {"new_unit_price": None},
            "50101",
        ),
        (
            {"new_unit_price": Decimal("0")},
            "50101",
        ),
        (
            {"new_unit_price": Decimal("-10")},
            "50101",
        ),
        (
            {"exchange_rate": None},
            "50102",
        ),
        (
            {"exchange_rate": Decimal("0")},
            "50102",
        ),
        (
            {"exchange_rate": Decimal("-1")},
            "50102",
        ),
        (
            {"expected_current_price": None},
            "50103",
        ),
        (
            {"expected_current_price_lkr": None},
            "50103",
        ),
        (
            {"expected_current_price": Decimal("0")},
            "50103",
        ),
        (
            {
                "supplier_material_id":
                    "INVALID_RELATIONSHIP"
            },
            "50104",
        ),
        (
            {"exchange_rate": Decimal("2")},
            "50107",
        ),
    ],
)
def test_invalid_pricing_parameters(
    connection,
    domestic_relationship,
    overrides,
    error_number,
):

    record = domestic_relationship

    relationship_id = record["supplier_material_id"]

    before = get_audit_count(
        connection,
        relationship_id,
    )

    with pytest.raises(
        pyodbc.Error,
        match=error_number,
    ):

        call_procedure(
            connection,
            record,
            **overrides,
        )

    connection.rollback()

    assert get_price(
        connection,
        relationship_id,
    ) == record

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before


def test_inactive_relationship_rejected(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    execute(
        connection,
        """
        UPDATE master.supplier_materials

        SET supplier_material_status = 'Inactive'

        WHERE supplier_material_id = ?;
        """,
        (record["supplier_material_id"],),
    )

    with pytest.raises(
        pyodbc.Error,
        match="50105",
    ):

        call_procedure(connection, record)

    connection.rollback()


def test_inactive_supplier_rejected(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_status = 'Inactive'

        WHERE supplier_id = ?;
        """,
        (record["supplier_id"],),
    )

    with pytest.raises(
        pyodbc.Error,
        match="50106",
    ):

        call_procedure(connection, record)

    connection.rollback()


def test_converted_price_overflow(
    connection,
    international_relationship,
):

    with pytest.raises(
        pyodbc.Error,
        match="50108",
    ):

        call_procedure(
            connection,
            international_relationship,
            new_unit_price=Decimal("9999999999999"),
            exchange_rate=Decimal("1000"),
        )

    connection.rollback()


def test_converted_price_rounds_to_zero(
    connection,
    international_relationship,
):

    with pytest.raises(
        pyodbc.Error,
        match="50108",
    ):

        call_procedure(
            connection,
            international_relationship,
            new_unit_price=Decimal("0.000001"),
            exchange_rate=Decimal("0.00000001"),
        )

    connection.rollback()


# =============================================
# Optimistic concurrency validation
# =============================================

@pytest.mark.parametrize(
    "field",
    [
        "expected_current_price",
        "expected_current_price_lkr",
    ],
)
def test_stale_price_rejected(
    connection,
    domestic_relationship,
    field,
):

    record = domestic_relationship

    with pytest.raises(
        pyodbc.Error,
        match="50109",
    ):

        call_procedure(
            connection,
            record,
            **{field: Decimal("9999999999999")},
        )

    connection.rollback()


def test_second_update_with_stale_snapshot(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    call_procedure(connection, record)

    with pytest.raises(
        pyodbc.Error,
        match="50109",
    ):

        call_procedure(
            connection,
            record,
            new_unit_price=(
                record["unit_price"] + Decimal("20")
            ),
        )

    connection.rollback()

    assert get_price(
        connection,
        record["supplier_material_id"],
    ) == record


# =============================================
# Transaction ownership and rollback
# =============================================

def test_caller_transaction_remains_open(
    connection,
    domestic_relationship,
):

    execute(
        connection,
        """
        IF @@TRANCOUNT = 0
            BEGIN TRANSACTION;
        """,
    )

    before = scalar(
        connection,
        "SELECT @@TRANCOUNT;",
    )

    call_procedure(
        connection,
        domestic_relationship,
    )

    after = scalar(
        connection,
        "SELECT @@TRANCOUNT;",
    )

    assert before > 0

    assert after == before


def test_price_and_audit_rollback(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    relationship_id = record["supplier_material_id"]

    before = get_audit_count(
        connection,
        relationship_id,
    )

    call_procedure(connection, record)

    connection.rollback()

    assert get_price(
        connection,
        relationship_id,
    ) == record

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before


def test_multiple_updates_rolled_back_together(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    relationship_id = record["supplier_material_id"]

    before = get_audit_count(
        connection,
        relationship_id,
    )

    call_procedure(connection, record)

    updated = get_price(
        connection,
        relationship_id,
    )

    call_procedure(connection, updated)

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before + 2

    connection.rollback()

    assert get_price(
        connection,
        relationship_id,
    ) == record

    assert get_audit_count(
        connection,
        relationship_id,
    ) == before


def test_savepoint_partial_rollback(connection):

    row = fetch_rows(
        connection,
        """
        SET NOCOUNT ON;

        CREATE TABLE #SavepointTest
        (
            amount INT NOT NULL
        );

        INSERT INTO #SavepointTest VALUES (100);

        IF @@TRANCOUNT = 0
            BEGIN TRANSACTION;

        UPDATE #SavepointTest SET amount = 200;

        SAVE TRANSACTION TestCheckpoint;

        UPDATE #SavepointTest SET amount = 300;

        ROLLBACK TRANSACTION TestCheckpoint;

        SELECT
            amount,
            XACT_STATE() AS transaction_state

        FROM #SavepointTest;
        """,
    )[0]

    assert row["amount"] == 200

    assert row["transaction_state"] == 1


def test_uncommittable_transaction_detection(
    connection,
):

    row = fetch_rows(
        connection,
        """
        SET NOCOUNT ON;
        SET XACT_ABORT ON;

        CREATE TABLE #ErrorTest
        (
            amount INT CHECK (amount > 0)
        );

        IF @@TRANCOUNT = 0
            BEGIN TRANSACTION;

        BEGIN TRY

            INSERT INTO #ErrorTest VALUES (-1);

        END TRY

        BEGIN CATCH

            SELECT
                ERROR_NUMBER() AS error_number,

                XACT_STATE() AS transaction_state;

        END CATCH;
        """,
    )[0]

    assert row["error_number"] == 547

    assert row["transaction_state"] == -1

    connection.rollback()


# =============================================
# Python service integration
# =============================================

def test_python_pricing_service(
    connection,
    domestic_relationship,
):

    record = domestic_relationship

    result = update_supplier_material_price(
        connection=connection,

        supplier_material_id=(
            record["supplier_material_id"]
        ),

        new_unit_price=(
            record["unit_price"] + Decimal("5")
        ),

        exchange_rate=Decimal("1"),

        expected_current_price=(
            record["unit_price"]
        ),

        expected_current_price_lkr=(
            record["unit_price_lkr"]
        ),
    )

    assert result["operation_status"] == "UPDATED"

    connection.rollback()

    assert get_price(
        connection,
        record["supplier_material_id"],
    ) == record


def test_python_service_database_error(
    connection,
):

    with pytest.raises(
        PricingOperationError,
        match="50104",
    ):

        update_supplier_material_price(
            connection=connection,

            supplier_material_id="INVALID_ID",

            new_unit_price=100,

            exchange_rate=1,

            expected_current_price=90,

            expected_current_price_lkr=90,
        )

    connection.rollback()


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "invalid",
        0,
        -1,
        "NaN",
        "Infinity",
    ],
)
def test_python_decimal_validation(value):

    with pytest.raises(ValueError):

        validate_positive_decimal(
            value,
            "Test price",
        )


def test_python_decimal_conversion():

    assert validate_positive_decimal(
        "125.50",
        "Test price",
    ) == Decimal("125.50")


@pytest.mark.parametrize(
    "supplier_material_id",
    [
        None,
        "",
        "   ",
        "X" * 31,
    ],
)
def test_python_relationship_id_validation(
    connection,
    supplier_material_id,
):

    with pytest.raises(ValueError):

        update_supplier_material_price(
            connection=connection,

            supplier_material_id=supplier_material_id,

            new_unit_price=100,

            exchange_rate=1,

            expected_current_price=90,

            expected_current_price_lkr=90,
        )


# =============================================
# Operational baseline
# =============================================

def test_operational_master_counts(connection):

    assert scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM master.suppliers;
        """,
    ) == 40

    assert scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM master.supplier_materials;
        """,
    ) == 237