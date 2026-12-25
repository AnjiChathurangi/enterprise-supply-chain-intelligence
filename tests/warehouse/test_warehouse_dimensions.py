"""Integration tests for warehouse dimensions."""

from datetime import date, timedelta

import pyodbc
import pytest

from src.config.settings import WAREHOUSE_DATABASE
from src.database.connection import get_connection


DIMENSIONS = {
    "Date": "DateKey",
    "Factory": "FactoryKey",
    "Warehouse": "WarehouseKey",
    "ProductionLine": "ProductionLineKey",
    "Supplier": "SupplierKey",
    "Customer": "CustomerKey",
    "Product": "ProductKey",
    "Material": "MaterialKey",
    "Item": "ItemKey",
    "Currency": "CurrencyKey",
    "Department": "DepartmentKey",
    "ExpenseCategory": "ExpenseCategoryKey",
    "TransportMode": "TransportModeKey",
    "MovementType": "MovementTypeKey",
    "InspectionType": "InspectionTypeKey",
    "DefectCategory": "DefectCategoryKey",
    "Geography": "GeographyKey",
}


BUSINESS_DIMENSIONS = {
    "Factory",
    "Warehouse",
    "ProductionLine",
    "Supplier",
    "Customer",
    "Product",
    "Material",
    "Item",
}


SCD_DIMENSIONS = {
    "Supplier",
    "Customer",
    "Product",
    "Material",
    "Item",
}


CALENDAR_START = date(2023, 1, 1)
CALENDAR_END = date(2030, 12, 31)

EXPECTED_CALENDAR_RECORDS = (
    CALENDAR_END - CALENDAR_START
).days + 1


@pytest.fixture
def connection():
    """Provide a rollback-isolated warehouse connection."""

    conn = get_connection(
        database=WAREHOUSE_DATABASE,
        autocommit=False,
    )

    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SET QUOTED_IDENTIFIER ON;
            SET ANSI_NULLS ON;
            SET ANSI_PADDING ON;
            SET ANSI_WARNINGS ON;
            SET CONCAT_NULL_YIELDS_NULL ON;
            SET ARITHABORT ON;
            SET NUMERIC_ROUNDABORT OFF;
            """
        )

        cursor.close()

        yield conn

    finally:
        try:
            conn.rollback()
        finally:
            conn.close()


def fetch_scalar(connection, query, *parameters):
    """Execute a scalar SQL query."""

    cursor = connection.cursor()

    cursor.execute(query, *parameters)

    return cursor.fetchone()[0]


# =============================================
# DIMENSION STRUCTURE
# =============================================


def test_dimension_table_registry(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID('dim');
        """
    )

    actual = {
        row[0]
        for row in cursor.fetchall()
    }

    assert actual == set(DIMENSIONS)


@pytest.mark.parametrize(
    "table_name",
    sorted(DIMENSIONS),
)
def test_dimension_primary_key(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT c.name

        FROM sys.key_constraints AS kc

        INNER JOIN sys.index_columns AS ic
            ON kc.parent_object_id = ic.object_id
            AND kc.unique_index_id = ic.index_id

        INNER JOIN sys.columns AS c
            ON ic.object_id = c.object_id
            AND ic.column_id = c.column_id

        WHERE kc.parent_object_id = OBJECT_ID(?)
        AND kc.type = 'PK';
        """,
        f"dim.{table_name}",
    )

    assert [
        row[0]
        for row in cursor.fetchall()
    ] == [DIMENSIONS[table_name]]


@pytest.mark.parametrize(
    "table_name",
    sorted(DIMENSIONS),
)
def test_dimension_key_data_type(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            TYPE_NAME(user_type_id),
            is_nullable,
            is_identity

        FROM sys.columns

        WHERE object_id = OBJECT_ID(?)
        AND name = ?;
        """,
        f"dim.{table_name}",
        DIMENSIONS[table_name],
    )

    row = cursor.fetchone()

    assert row is not None
    assert row[0] == "int"
    assert not row[1]
    assert bool(row[2]) == (table_name != "Date")


@pytest.mark.parametrize(
    "table_name",
    sorted(BUSINESS_DIMENSIONS),
)
def test_business_dimension_metadata(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.columns
        WHERE object_id = OBJECT_ID(?);
        """,
        f"dim.{table_name}",
    )

    columns = {
        row[0]
        for row in cursor.fetchall()
    }

    assert {
        "SourceSystem",
        "CreatedAtUTC",
        "UpdatedAtUTC",
        "BatchID",
        "RowHash",
    }.issubset(columns)


@pytest.mark.parametrize(
    "table_name",
    sorted(BUSINESS_DIMENSIONS),
)
def test_business_dimension_batch_foreign_key(
    connection,
    table_name,
):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.foreign_keys

        WHERE parent_object_id = OBJECT_ID(?)
        AND referenced_object_id =
            OBJECT_ID('etl.BatchExecution')
        AND is_disabled = 0
        AND is_not_trusted = 0;
        """,
        f"dim.{table_name}",
    )

    assert count == 1


# =============================================
# SPECIAL DIMENSION MEMBERS
# =============================================


@pytest.mark.parametrize(
    "table_name",
    sorted(DIMENSIONS),
)
def test_special_dimension_members(
    connection,
    table_name,
):

    key_column = DIMENSIONS[table_name]

    cursor = connection.cursor()

    cursor.execute(
        f"""
        SELECT [{key_column}]
        FROM dim.[{table_name}]
        WHERE [{key_column}] < 0;
        """
    )

    actual_keys = {
        row[0]
        for row in cursor.fetchall()
    }

    expected_keys = (
        {-1, -2, -3}
        if table_name == "Date"
        else {-1, -2}
    )

    assert actual_keys == expected_keys


@pytest.mark.parametrize(
    "table_name",
    sorted(BUSINESS_DIMENSIONS),
)
def test_special_member_metadata(
    connection,
    table_name,
):

    key_column = DIMENSIONS[table_name]

    cursor = connection.cursor()

    cursor.execute(
        f"""
        SELECT SourceSystem, BatchID, RowHash
        FROM dim.[{table_name}]
        WHERE [{key_column}] < 0;
        """
    )

    rows = cursor.fetchall()

    assert len(rows) == 2

    assert all(
        row[0] == "SYSTEM"
        and row[1] is None
        and row[2] is None
        for row in rows
    )


def test_unknown_supplier_numeric_attributes(
    connection,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            StandardLeadTimeDays,
            PaymentTermsDays,
            DeliveryReliability,
            BaselineRejectionRate

        FROM dim.Supplier

        WHERE SupplierKey = -1;
        """
    )

    assert tuple(cursor.fetchone()) == (
        None,
        None,
        None,
        None,
    )


def test_special_date_members_have_no_calendar_date(
    connection,
):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]
        WHERE DateKey < 0
        AND FullDate IS NULL;
        """,
    )

    assert count == 3


# =============================================
# DATE DIMENSION VALIDATION
# =============================================


def test_calendar_record_count(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]
        WHERE FullDate BETWEEN ? AND ?;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    assert count == EXPECTED_CALENDAR_RECORDS
    assert count == 2922


def test_calendar_date_continuity(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT FullDate
        FROM dim.[Date]
        WHERE FullDate BETWEEN ? AND ?
        ORDER BY FullDate;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    actual = [
        row[0]
        for row in cursor.fetchall()
    ]

    expected = [
        CALENDAR_START + timedelta(days=i)
        for i in range(EXPECTED_CALENDAR_RECORDS)
    ]

    assert actual == expected


def test_calendar_date_keys(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]
        WHERE FullDate IS NOT NULL
        AND DateKey <>
            CONVERT(
                INT,
                CONVERT(CHAR(8), FullDate, 112)
            );
        """,
    )

    assert count == 0


def test_calendar_leap_days(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT FullDate
        FROM dim.[Date]

        WHERE FullDate BETWEEN ? AND ?
        AND MonthNumber = 2
        AND DayOfMonth = 29

        ORDER BY FullDate;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    assert [
        row[0]
        for row in cursor.fetchall()
    ] == [
        date(2024, 2, 29),
        date(2028, 2, 29),
    ]


def test_calendar_year_end_flags(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]

        WHERE FullDate BETWEEN ? AND ?
        AND IsYearEnd = 1;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    assert count == 8


def test_calendar_month_end_flags(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]

        WHERE FullDate BETWEEN ? AND ?
        AND IsMonthEnd = 1;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    assert count == 96


def test_calendar_quarter_end_flags(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM dim.[Date]

        WHERE FullDate BETWEEN ? AND ?
        AND IsQuarterEnd = 1;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    assert count == 32


@pytest.mark.parametrize(
    "test_date",
    [
        date(2023, 1, 1),
        date(2023, 1, 2),
        date(2024, 2, 29),
        date(2024, 12, 30),
        date(2025, 12, 31),
        date(2028, 2, 29),
        date(2030, 12, 31),
    ],
)
def test_calendar_attributes(
    connection,
    test_date,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            DateKey,
            DayOfMonth,
            DayOfWeek,
            DayOfYear,
            ISOWeekNumber,
            ISOWeekYear,
            MonthNumber,
            YearMonthKey,
            QuarterNumber,
            YearNumber,
            IsWeekend

        FROM dim.[Date]
        WHERE FullDate = ?;
        """,
        test_date,
    )

    iso_year, iso_week, iso_weekday = (
        test_date.isocalendar()
    )

    expected = (
        int(test_date.strftime("%Y%m%d")),
        test_date.day,
        iso_weekday,
        test_date.timetuple().tm_yday,
        iso_week,
        iso_year,
        test_date.month,
        test_date.year * 100 + test_date.month,
        (test_date.month - 1) // 3 + 1,
        test_date.year,
        test_date.weekday() >= 5,
    )

    assert tuple(cursor.fetchone()) == expected


def test_calendar_month_boundaries(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            FullDate,
            MonthStartDate,
            MonthEndDate,
            IsMonthStart,
            IsMonthEnd

        FROM dim.[Date]
        WHERE FullDate BETWEEN ? AND ?;
        """,
        CALENDAR_START,
        CALENDAR_END,
    )

    for row in cursor.fetchall():

        full_date, start, end, is_start, is_end = row

        assert start == full_date.replace(day=1)

        next_month = (
            full_date.replace(day=28)
            + timedelta(days=4)
        ).replace(day=1)

        assert end == next_month - timedelta(days=1)

        assert bool(is_start) == (full_date == start)
        assert bool(is_end) == (full_date == end)


# =============================================
# SCD STRUCTURE
# =============================================


@pytest.mark.parametrize(
    "table_name",
    sorted(SCD_DIMENSIONS),
)
def test_scd_metadata_columns(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.columns
        WHERE object_id = OBJECT_ID(?);
        """,
        f"dim.{table_name}",
    )

    actual = {
        row[0]
        for row in cursor.fetchall()
    }

    assert {
        "EffectiveFrom",
        "EffectiveTo",
        "IsCurrent",
        "VersionNumber",
    }.issubset(actual)


@pytest.mark.parametrize(
    "table_name",
    sorted(SCD_DIMENSIONS),
)
def test_scd_current_version_index(
    connection,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            is_unique,
            has_filter,
            is_disabled

        FROM sys.indexes

        WHERE object_id = OBJECT_ID(?)
        AND name = ?;
        """,
        f"dim.{table_name}",
        f"UX_Dim{table_name}_Current",
    )

    assert tuple(cursor.fetchone()) == (
        True,
        True,
        False,
    )


@pytest.mark.parametrize(
    "table_name",
    sorted(SCD_DIMENSIONS),
)
def test_scd_version_uniqueness_index(
    connection,
    table_name,
):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.indexes

        WHERE object_id = OBJECT_ID(?)
        AND name = ?
        AND is_unique = 1
        AND is_disabled = 0;
        """,
        f"dim.{table_name}",
        f"UX_Dim{table_name}_Version",
    )

    assert count == 1


@pytest.mark.parametrize(
    "table_name",
    sorted(SCD_DIMENSIONS),
)
def test_scd_special_member_validity(
    connection,
    table_name,
):

    key_column = DIMENSIONS[table_name]

    count = fetch_scalar(
        connection,
        f"""
        SELECT COUNT(*)
        FROM dim.[{table_name}]

        WHERE [{key_column}] < 0
        AND IsCurrent = 1
        AND VersionNumber = 1
        AND EffectiveFrom < EffectiveTo
        AND EffectiveTo =
            '9999-12-31T23:59:59.999';
        """,
    )

    assert count == 2


# =============================================
# SURROGATE KEY AND CONSTRAINT BEHAVIOR
# =============================================


def insert_test_supplier(
    cursor,
    version=1,
    is_current=1,
    effective_from="2023-01-01",
    effective_to="9999-12-31T23:59:59.999",
):

    cursor.execute(
        """
        INSERT INTO dim.Supplier
        (
            SupplierID,
            SupplierName,
            Country,
            SupplierType,
            SupplierStatus,
            EffectiveFrom,
            EffectiveTo,
            IsCurrent,
            VersionNumber
        )

        OUTPUT INSERTED.SupplierKey

        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        "__TEST_SUPPLIER__",
        "Warehouse Test Supplier",
        "Sri Lanka",
        "Domestic",
        "Active",
        effective_from,
        effective_to,
        is_current,
        version,
    )

    return cursor.fetchone()[0]


def test_positive_surrogate_key_generation(connection):

    cursor = connection.cursor()

    supplier_key = insert_test_supplier(cursor)

    assert supplier_key > 0


def test_duplicate_current_supplier_is_rejected(
    connection,
):

    cursor = connection.cursor()

    insert_test_supplier(cursor)

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_supplier(
            cursor,
            version=2,
            effective_from="2025-01-01",
        )


def test_historical_supplier_versions_are_allowed(
    connection,
):

    cursor = connection.cursor()

    old_key = insert_test_supplier(
        cursor,
        version=1,
        is_current=0,
        effective_to="2025-01-01",
    )

    new_key = insert_test_supplier(
        cursor,
        version=2,
        is_current=1,
        effective_from="2025-01-01",
    )

    assert old_key > 0
    assert new_key > 0
    assert old_key != new_key


def test_duplicate_supplier_version_is_rejected(
    connection,
):

    cursor = connection.cursor()

    insert_test_supplier(
        cursor,
        version=1,
        is_current=0,
        effective_to="2025-01-01",
    )

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_supplier(
            cursor,
            version=1,
            is_current=1,
            effective_from="2025-01-01",
        )


def test_invalid_effective_period_is_rejected(
    connection,
):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_supplier(
            cursor,
            is_current=0,
            effective_from="2025-01-01",
            effective_to="2024-01-01",
        )


def test_invalid_version_number_is_rejected(
    connection,
):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_supplier(
            cursor,
            version=0,
        )


def test_current_member_requires_open_end_date(
    connection,
):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_supplier(
            cursor,
            is_current=1,
            effective_to="2025-01-01",
        )


def test_duplicate_lookup_member_is_rejected(
    connection,
):

    cursor = connection.cursor()

    query = """
        INSERT INTO dim.Department
        (DepartmentName)
        VALUES (?);
    """

    cursor.execute(query, "__TEST_DEPARTMENT__")

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(query, "__TEST_DEPARTMENT__")


def test_invalid_item_type_is_rejected(connection):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO dim.Item
            (
                ItemType,
                ItemID,
                ItemCode,
                ItemName,
                ItemCategory,
                ItemStatus,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )

            VALUES
            (
                'INVALID',
                '__TEST_ITEM__',
                '__TEST_ITEM__',
                'Test Item',
                'Test Category',
                'Active',
                '2023-01-01',
                '9999-12-31T23:59:59.999',
                1,
                1
            );
            """
        )


def test_invalid_date_key_is_rejected(connection):

    cursor = connection.cursor()

    with pytest.raises(pyodbc.IntegrityError):

        cursor.execute(
            """
            INSERT INTO dim.[Date]
            (
                DateKey,
                FullDate,
                MemberLabel
            )
            VALUES
            (
                20310102,
                '2031-01-01',
                'Invalid Date Key'
            );
            """
        )