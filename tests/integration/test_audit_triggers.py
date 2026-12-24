"""Integration tests for transactional master data auditing."""

import json

from decimal import Decimal
from uuid import uuid4

import pyodbc
import pytest

from src.database.connection import database_connection


SUPPLIER_COLUMNS = """
    supplier_id,
    supplier_name,
    country,
    supplier_type,
    currency,
    standard_lead_time_days,
    payment_terms_days,
    delivery_reliability,
    baseline_rejection_rate,
    supplier_rating,
    supplier_status
"""


RELATIONSHIP_COLUMNS = """
    supplier_material_id,
    supplier_id,
    material_id,
    unit_price,
    currency,
    unit_price_lkr,
    lead_time_days,
    minimum_order_quantity,
    is_preferred_supplier,
    supplier_material_status
"""


@pytest.fixture
def connection():

    with database_connection() as conn:

        try:

            yield conn

        finally:

            # Never commit operational test changes.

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

    rows = fetch_rows(
        connection,
        query,
        parameters,
    )

    return next(iter(rows[0].values()))


def create_supplier(connection):

    supplier_id = "AUD_" + uuid4().hex[:20]

    execute(
        connection,
        f"""
        INSERT INTO master.suppliers
        (
            {SUPPLIER_COLUMNS}
        )

        SELECT TOP (1)
            ?,
            'Automated Audit Test Supplier',
            country,
            supplier_type,
            currency,
            standard_lead_time_days,
            payment_terms_days,
            delivery_reliability,
            baseline_rejection_rate,
            supplier_rating,
            supplier_status

        FROM master.suppliers

        ORDER BY supplier_id;
        """,
        (supplier_id,),
    )

    return supplier_id


def create_relationship(connection, supplier_id):

    relationship_id = "AUD_" + uuid4().hex[:20]

    execute(
        connection,
        f"""
        INSERT INTO master.supplier_materials
        (
            {RELATIONSHIP_COLUMNS}
        )

        SELECT TOP (1)
            ?,
            ?,
            material_id,
            unit_price,
            currency,
            unit_price_lkr,
            lead_time_days,
            minimum_order_quantity,
            0,
            supplier_material_status

        FROM master.supplier_materials

        ORDER BY supplier_material_id;
        """,
        (relationship_id, supplier_id),
    )

    return relationship_id


def get_supplier_events(connection, supplier_id):

    return fetch_rows(
        connection,
        """
        SELECT *

        FROM audit.supplier_history

        WHERE supplier_id = ?

        ORDER BY audit_id;
        """,
        (supplier_id,),
    )


def get_relationship_events(
    connection,
    relationship_id,
):

    return fetch_rows(
        connection,
        """
        SELECT *

        FROM audit.supplier_material_history

        WHERE supplier_material_id = ?

        ORDER BY audit_id;
        """,
        (relationship_id,),
    )


@pytest.fixture
def supplier(connection):

    return create_supplier(connection)


@pytest.fixture
def relationship(connection, supplier):

    return create_relationship(
        connection,
        supplier,
    )


# =============================================
# Schema and object registry
# =============================================

def test_audit_schema_exists(connection):

    assert scalar(
        connection,
        "SELECT SCHEMA_ID('audit');",
    ) is not None


@pytest.mark.parametrize(
    "table_name",
    [
        "supplier_history",
        "supplier_material_history",
    ],
)
def test_audit_table_exists(
    connection,
    table_name,
):

    assert scalar(
        connection,
        """
        SELECT OBJECT_ID(?, 'U');
        """,
        (f"audit.{table_name}",),
    ) is not None


@pytest.mark.parametrize(
    "trigger_name,table_name",
    [
        (
            "trg_supplier_audit",
            "suppliers",
        ),
        (
            "trg_supplier_material_audit",
            "supplier_materials",
        ),
    ],
)
def test_trigger_registration(
    connection,
    trigger_name,
    table_name,
):

    rows = fetch_rows(
        connection,
        """
        SELECT
            t.name AS table_name,
            tr.is_disabled,
            tr.is_instead_of_trigger,
            te.type_desc AS event_type

        FROM sys.triggers AS tr

        INNER JOIN sys.tables AS t
            ON tr.parent_id = t.object_id

        INNER JOIN sys.trigger_events AS te
            ON tr.object_id = te.object_id

        WHERE tr.name = ?;
        """,
        (trigger_name,),
    )

    assert len(rows) == 3

    assert {
        row["event_type"]

        for row in rows

    } == {"INSERT", "UPDATE", "DELETE"}

    assert all(
        row["table_name"] == table_name

        for row in rows
    )

    assert all(
        not row["is_disabled"]

        for row in rows
    )

    assert all(
        not row["is_instead_of_trigger"]

        for row in rows
    )


@pytest.mark.parametrize(
    "table_name,index_name",
    [
        (
            "supplier_history",
            "IX_SupplierAudit_Entity_Date",
        ),
        (
            "supplier_material_history",
            "IX_SupplierMaterialAudit_Entity_Date",
        ),
    ],
)
def test_audit_index_exists(
    connection,
    table_name,
    index_name,
):

    assert scalar(
        connection,
        """
        SELECT COUNT(*)

        FROM sys.indexes

        WHERE object_id = OBJECT_ID(?)

          AND name = ?

          AND is_disabled = 0;
        """,
        (
            f"audit.{table_name}",
            index_name,
        ),
    ) == 1


# =============================================
# Supplier audit operations
# =============================================

def test_supplier_insert_audit(
    connection,
    supplier,
):

    events = get_supplier_events(
        connection,
        supplier,
    )

    assert len(events) == 1

    event = events[0]

    assert event["operation_type"] == "INSERT"

    assert event["old_values"] is None

    values = json.loads(event["new_values"])

    assert values["supplier_id"] == supplier

    assert values["supplier_name"] == (
        "Automated Audit Test Supplier"
    )


def test_supplier_update_audit(
    connection,
    supplier,
):

    old_rating = scalar(
        connection,
        """
        SELECT supplier_rating

        FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier,),
    )

    new_rating = (
        "B" if old_rating == "A" else "A"
    )

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_rating = ?

        WHERE supplier_id = ?;
        """,
        (new_rating, supplier),
    )

    events = get_supplier_events(
        connection,
        supplier,
    )

    assert len(events) == 2

    event = events[-1]

    assert event["operation_type"] == "UPDATE"

    old_values = json.loads(
        event["old_values"]
    )

    new_values = json.loads(
        event["new_values"]
    )

    assert old_values["supplier_rating"] == old_rating

    assert new_values["supplier_rating"] == new_rating

    assert old_values["supplier_id"] == supplier

    assert new_values["supplier_id"] == supplier


def test_supplier_delete_audit(
    connection,
    supplier,
):

    execute(
        connection,
        """
        DELETE FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier,),
    )

    events = get_supplier_events(
        connection,
        supplier,
    )

    assert len(events) == 2

    event = events[-1]

    assert event["operation_type"] == "DELETE"

    assert event["new_values"] is None

    assert json.loads(
        event["old_values"]
    )["supplier_id"] == supplier

    assert scalar(
        connection,
        """
        SELECT COUNT(*)

        FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier,),
    ) == 0


def test_supplier_audit_metadata(
    connection,
    supplier,
):

    event = get_supplier_events(
        connection,
        supplier,
    )[0]

    expected = fetch_rows(
        connection,
        """
        SELECT
            SUSER_SNAME() AS changed_by,

            ORIGINAL_LOGIN() AS original_login,

            APP_NAME() AS application_name,

            @@SPID AS session_id;
        """,
    )[0]

    for column in expected:

        assert event[column] == expected[column]

    assert event["changed_at_utc"] is not None


def test_supplier_complete_snapshot(
    connection,
    supplier,
):

    source = fetch_rows(
        connection,
        """
        SELECT *

        FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier,),
    )[0]

    event = get_supplier_events(
        connection,
        supplier,
    )[0]

    snapshot = json.loads(
        event["new_values"],
        parse_float=Decimal,
    )

    assert snapshot == source


def test_supplier_multiple_updates(
    connection,
    supplier,
):

    for name in (
        "Audit Supplier Version Two",
        "Audit Supplier Version Three",
    ):

        execute(
            connection,
            """
            UPDATE master.suppliers

            SET supplier_name = ?

            WHERE supplier_id = ?;
            """,
            (name, supplier),
        )

    events = get_supplier_events(
        connection,
        supplier,
    )

    assert [
        event["operation_type"]

        for event in events

    ] == ["INSERT", "UPDATE", "UPDATE"]

    assert json.loads(
        events[1]["new_values"]
    ) == json.loads(
        events[2]["old_values"]
    )


def test_supplier_no_op_update(
    connection,
    supplier,
):

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_name = supplier_name

        WHERE supplier_id = ?;
        """,
        (supplier,),
    )

    event = get_supplier_events(
        connection,
        supplier,
    )[-1]

    assert event["operation_type"] == "UPDATE"

    assert json.loads(
        event["old_values"]
    ) == json.loads(
        event["new_values"]
    )


def test_zero_row_update(connection):

    before = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM audit.supplier_history;
        """,
    )

    missing_id = "AUD_" + uuid4().hex[:20]

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_name = 'No Matching Record'

        WHERE supplier_id = ?;
        """,
        (missing_id,),
    )

    after = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM audit.supplier_history;
        """,
    )

    assert after == before


# =============================================
# Multi-row trigger behavior
# =============================================

def test_multi_row_supplier_insert(connection):

    first_id = "AUD_" + uuid4().hex[:20]

    second_id = "AUD_" + uuid4().hex[:20]

    execute(
        connection,
        f"""
        INSERT INTO master.suppliers
        (
            {SUPPLIER_COLUMNS}
        )

        SELECT
            ids.supplier_id,
            'Multi-row Audit Supplier',
            s.country,
            s.supplier_type,
            s.currency,
            s.standard_lead_time_days,
            s.payment_terms_days,
            s.delivery_reliability,
            s.baseline_rejection_rate,
            s.supplier_rating,
            s.supplier_status

        FROM
        (
            SELECT TOP (1) *

            FROM master.suppliers

            ORDER BY supplier_id

        ) AS s

        CROSS JOIN
        (
            VALUES
                (CAST(? AS VARCHAR(30))),
                (CAST(? AS VARCHAR(30)))

        ) AS ids(supplier_id);
        """,
        (first_id, second_id),
    )

    for supplier_id in (first_id, second_id):

        events = get_supplier_events(
            connection,
            supplier_id,
        )

        assert len(events) == 1

        assert events[0]["operation_type"] == "INSERT"


def test_multi_row_supplier_update(connection):

    ids = [
        create_supplier(connection)

        for _ in range(3)
    ]

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_name = 'Batch Updated Supplier'

        WHERE supplier_id IN (?, ?, ?);
        """,
        tuple(ids),
    )

    for supplier_id in ids:

        events = get_supplier_events(
            connection,
            supplier_id,
        )

        assert len(events) == 2

        assert events[-1]["operation_type"] == "UPDATE"

        assert json.loads(
            events[-1]["new_values"]
        )["supplier_name"] == "Batch Updated Supplier"


def test_multi_row_supplier_delete(connection):

    ids = [
        create_supplier(connection)

        for _ in range(3)
    ]

    execute(
        connection,
        """
        DELETE FROM master.suppliers

        WHERE supplier_id IN (?, ?, ?);
        """,
        tuple(ids),
    )

    for supplier_id in ids:

        events = get_supplier_events(
            connection,
            supplier_id,
        )

        assert len(events) == 2

        assert events[-1]["operation_type"] == "DELETE"


# =============================================
# Supplier-material audit operations
# =============================================

def test_relationship_insert_audit(
    connection,
    relationship,
):

    events = get_relationship_events(
        connection,
        relationship,
    )

    assert len(events) == 1

    assert events[0]["operation_type"] == "INSERT"

    assert events[0]["old_values"] is None

    assert json.loads(
        events[0]["new_values"]
    )["supplier_material_id"] == relationship


def test_relationship_price_update(
    connection,
    relationship,
):

    original_price = scalar(
        connection,
        """
        SELECT unit_price_lkr

        FROM master.supplier_materials

        WHERE supplier_material_id = ?;
        """,
        (relationship,),
    )

    execute(
        connection,
        """
        UPDATE master.supplier_materials

        SET
            unit_price = unit_price * 1.10,

            unit_price_lkr = unit_price_lkr * 1.10

        WHERE supplier_material_id = ?;
        """,
        (relationship,),
    )

    current_price = scalar(
        connection,
        """
        SELECT unit_price_lkr

        FROM master.supplier_materials

        WHERE supplier_material_id = ?;
        """,
        (relationship,),
    )

    events = get_relationship_events(
        connection,
        relationship,
    )

    assert len(events) == 2

    event = events[-1]

    assert event["operation_type"] == "UPDATE"

    old_values = json.loads(
        event["old_values"],
        parse_float=Decimal,
    )

    new_values = json.loads(
        event["new_values"],
        parse_float=Decimal,
    )

    assert old_values["unit_price_lkr"] == original_price

    assert new_values["unit_price_lkr"] == current_price

    assert current_price > original_price


def test_relationship_delete_audit(
    connection,
    relationship,
):

    execute(
        connection,
        """
        DELETE FROM master.supplier_materials

        WHERE supplier_material_id = ?;
        """,
        (relationship,),
    )

    events = get_relationship_events(
        connection,
        relationship,
    )

    assert len(events) == 2

    assert events[-1]["operation_type"] == "DELETE"

    assert events[-1]["new_values"] is None

    assert events[-1]["old_values"] is not None


def test_multi_row_relationship_update(
    connection,
):

    ids = [

        create_relationship(
            connection,
            create_supplier(connection),
        )

        for _ in range(3)
    ]

    execute(
        connection,
        """
        UPDATE master.supplier_materials

        SET
            unit_price = unit_price * 1.05,

            unit_price_lkr = unit_price_lkr * 1.05

        WHERE supplier_material_id IN (?, ?, ?);
        """,
        tuple(ids),
    )

    for relationship_id in ids:

        events = get_relationship_events(
            connection,
            relationship_id,
        )

        assert len(events) == 2

        assert events[-1]["operation_type"] == "UPDATE"


# =============================================
# Audit reporting views
# =============================================

def test_supplier_audit_reporting_view(
    connection,
    supplier,
):

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_name = 'Updated Audit Supplier'

        WHERE supplier_id = ?;
        """,
        (supplier,),
    )

    row = fetch_rows(
        connection,
        """
        SELECT TOP (1) *

        FROM audit.vw_supplier_changes

        WHERE supplier_id = ?

          AND operation_type = 'UPDATE'

        ORDER BY audit_id DESC;
        """,
        (supplier,),
    )[0]

    assert row["old_supplier_name"] == (
        "Automated Audit Test Supplier"
    )

    assert row["new_supplier_name"] == (
        "Updated Audit Supplier"
    )


def test_price_change_reporting_view(
    connection,
    relationship,
):

    execute(
        connection,
        """
        UPDATE master.supplier_materials

        SET
            unit_price = unit_price * 1.10,

            unit_price_lkr = unit_price_lkr * 1.10

        WHERE supplier_material_id = ?;
        """,
        (relationship,),
    )

    row = fetch_rows(
        connection,
        """
        SELECT TOP (1) *

        FROM audit.vw_supplier_material_changes

        WHERE supplier_material_id = ?

          AND operation_type = 'UPDATE'

        ORDER BY audit_id DESC;
        """,
        (relationship,),
    )[0]

    expected_change = (

        row["new_unit_price_lkr"]

        - row["old_unit_price_lkr"]

    )

    assert row["price_change_lkr"] == expected_change

    expected_percentage = (

        expected_change

        * Decimal("100")

        / row["old_unit_price_lkr"]

    )

    assert abs(

        row["price_change_pct"]

        - expected_percentage

    ) <= Decimal("0.0001")


# =============================================
# Constraint failures and rollback
# =============================================

def test_invalid_supplier_update_not_audited(
    connection,
    supplier,
):

    with pytest.raises(
        pyodbc.Error,
        match="547",
    ):

        execute(
            connection,
            """
            UPDATE master.suppliers

            SET supplier_rating = 'Z'

            WHERE supplier_id = ?;
            """,
            (supplier,),
        )

    connection.rollback()

    assert get_supplier_events(
        connection,
        supplier,
    ) == []


def test_supplier_primary_key_protection(
    connection,
    supplier,
):

    new_id = "AUD_" + uuid4().hex[:20]

    with pytest.raises(
        pyodbc.Error,
        match="50030",
    ):

        execute(
            connection,
            """
            UPDATE master.suppliers

            SET supplier_id = ?

            WHERE supplier_id = ?;
            """,
            (new_id, supplier),
        )

    connection.rollback()

    assert get_supplier_events(
        connection,
        new_id,
    ) == []


def test_relationship_primary_key_protection(
    connection,
    relationship,
):

    new_id = "AUD_" + uuid4().hex[:20]

    with pytest.raises(
        pyodbc.Error,
        match="50031",
    ):

        execute(
            connection,
            """
            UPDATE master.supplier_materials

            SET supplier_material_id = ?

            WHERE supplier_material_id = ?;
            """,
            (new_id, relationship),
        )

    connection.rollback()

    assert get_relationship_events(
        connection,
        new_id,
    ) == []


def test_supplier_audit_transaction_rollback(
    connection,
):

    supplier_id = create_supplier(connection)

    assert len(
        get_supplier_events(
            connection,
            supplier_id,
        )
    ) == 1

    connection.rollback()

    assert get_supplier_events(
        connection,
        supplier_id,
    ) == []

    assert scalar(
        connection,
        """
        SELECT COUNT(*)

        FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier_id,),
    ) == 0


def test_relationship_audit_transaction_rollback(
    connection,
):

    supplier_id = create_supplier(connection)

    relationship_id = create_relationship(
        connection,
        supplier_id,
    )

    assert len(
        get_relationship_events(
            connection,
            relationship_id,
        )
    ) == 1

    connection.rollback()

    assert get_relationship_events(
        connection,
        relationship_id,
    ) == []

    assert scalar(
        connection,
        """
        SELECT COUNT(*)

        FROM master.supplier_materials

        WHERE supplier_material_id = ?;
        """,
        (relationship_id,),
    ) == 0


def test_existing_supplier_restored_after_rollback(
    connection,
):

    original = fetch_rows(
        connection,
        """
        SELECT TOP (1) *

        FROM master.suppliers

        ORDER BY supplier_id;
        """,
    )[0]

    supplier_id = original["supplier_id"]

    before_events = get_supplier_events(
        connection,
        supplier_id,
    )

    execute(
        connection,
        """
        UPDATE master.suppliers

        SET supplier_name = 'Rollback Verification'

        WHERE supplier_id = ?;
        """,
        (supplier_id,),
    )

    assert len(
        get_supplier_events(
            connection,
            supplier_id,
        )
    ) == len(before_events) + 1

    connection.rollback()

    restored = fetch_rows(
        connection,
        """
        SELECT *

        FROM master.suppliers

        WHERE supplier_id = ?;
        """,
        (supplier_id,),
    )[0]

    assert restored == original

    assert get_supplier_events(
        connection,
        supplier_id,
    ) == before_events


def test_operational_master_record_counts(connection):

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