"""Integration tests for warehouse fact and reference tables."""

from decimal import Decimal

import pyodbc
import pytest

from src.config.settings import WAREHOUSE_DATABASE
from src.database.connection import get_connection


# ======================================================
# TABLE AND BUSINESS GRAIN REGISTRY
# ======================================================

FACT_GRAINS = {
    "PurchaseOrder": ("PurchaseOrderItemID",),

    "InboundDelivery": ("InboundDeliveryID",),

    "GoodsReceipt": ("GoodsReceiptItemID",),

    "InventoryMovement": ("MovementID",),

    "InventorySnapshot": (
        "SnapshotDateKey",
        "WarehouseID",
        "ItemType",
        "ItemID",
    ),

    "InventoryPolicy": (
        "WarehouseID",
        "MaterialID",
        "EffectiveDateKey",
    ),

    "ProductionPlan": ("PlanID",),

    "ProductionOrder": ("ProductionOrderID",),

    "ProductionOperation": ("OperationID",),

    "MaterialConsumption": ("ConsumptionID",),

    "QualityInspection": ("InspectionID",),

    "QualityDefect": ("DefectID",),

    "SalesOrder": ("SalesOrderItemID",),

    "SalesInvoice": ("InvoiceID",),

    "OutboundDelivery": ("OutboundDeliveryItemID",),

    "Shipment": ("ShipmentID",),

    "OperatingExpense": ("ExpenseID",),

    "DepartmentBudget": (
        "FactoryKey",
        "DepartmentKey",
        "ExpenseCategoryKey",
        "BudgetMonthDateKey",
        "BudgetVersion",
    ),
}


REFERENCE_GRAINS = {
    "SupplierMaterial": (
        "SupplierKey",
        "MaterialKey",
    ),

    "BillOfMaterials": (
        "ProductKey",
        "MaterialKey",
        "BOMVersion",
    ),

    "ExchangeRate": (
        "RateDateKey",
        "CurrencyKey",
        "BaseCurrencyKey",
        "RateType",
    ),
}


TABLES = [
    ("fact", table_name)
    for table_name in FACT_GRAINS
] + [
    ("ref", table_name)
    for table_name in REFERENCE_GRAINS
]


# ======================================================
# EXPECTED DIMENSION RELATIONSHIPS
# ======================================================

FACT_RELATIONSHIPS = {

    "PurchaseOrder": {
        "OrderDateKey": "Date",
        "ExpectedDeliveryDateKey": "Date",
        "SupplierKey": "Supplier",
        "MaterialKey": "Material",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "CurrencyKey": "Currency",
    },

    "InboundDelivery": {
        "DispatchDateKey": "Date",
        "ExpectedDeliveryDateKey": "Date",
        "ActualDeliveryDateKey": "Date",
        "SupplierKey": "Supplier",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
    },

    "GoodsReceipt": {
        "ReceiptDateKey": "Date",
        "SupplierKey": "Supplier",
        "MaterialKey": "Material",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
    },

    "InventoryMovement": {
        "MovementDateKey": "Date",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "ItemKey": "Item",
        "MovementTypeKey": "MovementType",
    },

    "InventorySnapshot": {
        "SnapshotDateKey": "Date",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "ItemKey": "Item",
    },

    "InventoryPolicy": {
        "EffectiveDateKey": "Date",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "MaterialKey": "Material",
        "PreferredSupplierKey": "Supplier",
    },

    "ProductionPlan": {
        "PlanDateKey": "Date",
        "FactoryKey": "Factory",
        "ProductionLineKey": "ProductionLine",
        "ProductKey": "Product",
    },

    "ProductionOrder": {
        "ProductionDateKey": "Date",
        "FactoryKey": "Factory",
        "ProductionLineKey": "ProductionLine",
        "ProductKey": "Product",
    },

    "ProductionOperation": {
        "OperationDateKey": "Date",
        "FactoryKey": "Factory",
        "ProductionLineKey": "ProductionLine",
        "ProductKey": "Product",
    },

    "MaterialConsumption": {
        "ConsumptionDateKey": "Date",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "ProductionLineKey": "ProductionLine",
        "ProductKey": "Product",
        "MaterialKey": "Material",
    },

    "QualityInspection": {
        "InspectionDateKey": "Date",
        "FactoryKey": "Factory",
        "ItemKey": "Item",
        "InspectionTypeKey": "InspectionType",
    },

    "QualityDefect": {
        "InspectionDateKey": "Date",
        "FactoryKey": "Factory",
        "ItemKey": "Item",
        "InspectionTypeKey": "InspectionType",
        "DefectCategoryKey": "DefectCategory",
    },

    "SalesOrder": {
        "OrderDateKey": "Date",
        "RequestedDeliveryDateKey": "Date",
        "CustomerKey": "Customer",
        "ProductKey": "Product",
        "CurrencyKey": "Currency",
    },

    "SalesInvoice": {
        "InvoiceDateKey": "Date",
        "PaymentDueDateKey": "Date",
        "CustomerKey": "Customer",
        "ProductKey": "Product",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "CurrencyKey": "Currency",
    },

    "OutboundDelivery": {
        "DispatchDateKey": "Date",
        "RequestedDeliveryDateKey": "Date",
        "CustomerKey": "Customer",
        "ProductKey": "Product",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
    },

    "Shipment": {
        "ShipmentDateKey": "Date",
        "ExpectedArrivalDateKey": "Date",
        "ActualArrivalDateKey": "Date",
        "CustomerKey": "Customer",
        "WarehouseKey": "Warehouse",
        "FactoryKey": "Factory",
        "TransportModeKey": "TransportMode",
        "DestinationGeographyKey": "Geography",
    },

    "OperatingExpense": {
        "ExpenseDateKey": "Date",
        "FactoryKey": "Factory",
        "DepartmentKey": "Department",
        "ExpenseCategoryKey": "ExpenseCategory",
        "CurrencyKey": "Currency",
    },

    "DepartmentBudget": {
        "BudgetMonthDateKey": "Date",
        "FactoryKey": "Factory",
        "DepartmentKey": "Department",
        "ExpenseCategoryKey": "ExpenseCategory",
        "CurrencyKey": "Currency",
    },
}


REFERENCE_RELATIONSHIPS = {

    "SupplierMaterial": {
        "SupplierKey": "Supplier",
        "MaterialKey": "Material",
        "CurrencyKey": "Currency",
    },

    "BillOfMaterials": {
        "ProductKey": "Product",
        "MaterialKey": "Material",
    },

    "ExchangeRate": {
        "RateDateKey": "Date",
        "CurrencyKey": "Currency",
        "BaseCurrencyKey": "Currency",
    },
}


# ======================================================
# CONNECTION FIXTURE
# ======================================================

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

    cursor = connection.cursor()

    cursor.execute(query, *parameters)

    return cursor.fetchone()[0]


def create_test_batch(connection):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO etl.BatchExecution
        (
            BatchName,
            LoadType
        )

        OUTPUT INSERTED.BatchID

        VALUES (?, ?);
        """,
        "Fact and reference integration test",
        "FULL",
    )

    return cursor.fetchone()[0]


# ======================================================
# TABLE REGISTRY TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, expected_tables",
    [
        ("fact", set(FACT_GRAINS)),
        ("ref", set(REFERENCE_GRAINS)),
    ],
)
def test_table_registry(
    connection,
    schema,
    expected_tables,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID(?);
        """,
        schema,
    )

    actual = {
        row[0]
        for row in cursor.fetchall()
    }

    assert actual == expected_tables


# ======================================================
# PRIMARY KEY TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, table_name",
    TABLES,
)
def test_surrogate_primary_key(
    connection,
    schema,
    table_name,
):

    expected_key = (
        "BOMKey"
        if table_name == "BillOfMaterials"
        else f"{table_name}Key"
    )

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            c.name,
            TYPE_NAME(c.user_type_id),
            c.is_identity,
            c.is_nullable

        FROM sys.key_constraints AS kc

        INNER JOIN sys.index_columns AS ic
            ON kc.parent_object_id = ic.object_id
            AND kc.unique_index_id = ic.index_id

        INNER JOIN sys.columns AS c
            ON ic.object_id = c.object_id
            AND ic.column_id = c.column_id

        WHERE kc.parent_object_id = OBJECT_ID(?)
        AND kc.type = 'PK'
        AND ic.key_ordinal > 0;
        """,
        f"{schema}.{table_name}",
    )

    rows = cursor.fetchall()

    assert len(rows) == 1

    assert tuple(rows[0]) == (
        expected_key,
        "bigint",
        True,
        False,
    )


# ======================================================
# BUSINESS GRAIN TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, table_name",
    TABLES,
)
def test_business_grain_constraint(
    connection,
    schema,
    table_name,
):

    expected_grain = (
        FACT_GRAINS[table_name]
        if schema == "fact"
        else REFERENCE_GRAINS[table_name]
    )

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            i.name,
            c.name,
            ic.key_ordinal

        FROM sys.indexes AS i

        INNER JOIN sys.index_columns AS ic
            ON i.object_id = ic.object_id
            AND i.index_id = ic.index_id

        INNER JOIN sys.columns AS c
            ON ic.object_id = c.object_id
            AND ic.column_id = c.column_id

        WHERE i.object_id = OBJECT_ID(?)
        AND i.is_unique = 1
        AND i.is_disabled = 0
        AND i.has_filter = 0
        AND ic.key_ordinal > 0

        ORDER BY i.name, ic.key_ordinal;
        """,
        f"{schema}.{table_name}",
    )

    indexes = {}

    for index_name, column_name, _ in cursor.fetchall():

        indexes.setdefault(
            index_name,
            [],
        ).append(column_name)

    actual_grains = {
        tuple(columns)
        for columns in indexes.values()
    }

    assert expected_grain in actual_grains


# ======================================================
# ETL METADATA TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, table_name",
    TABLES,
)
def test_etl_metadata_columns(
    connection,
    schema,
    table_name,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            name,
            TYPE_NAME(user_type_id),
            is_nullable,
            scale

        FROM sys.columns

        WHERE object_id = OBJECT_ID(?)
        AND name IN
        (
            'BatchID',
            'CreatedAtUTC',
            'UpdatedAtUTC'
        );
        """,
        f"{schema}.{table_name}",
    )

    columns = {
        row[0]: (
            row[1],
            bool(row[2]),
            row[3],
        )
        for row in cursor.fetchall()
    }

    assert columns["BatchID"] == (
        "bigint",
        False,
        0,
    )

    assert columns["CreatedAtUTC"] == (
        "datetime2",
        False,
        3,
    )

    assert columns["UpdatedAtUTC"] == (
        "datetime2",
        False,
        3,
    )


# ======================================================
# FOREIGN KEY TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, table_name",
    TABLES,
)
def test_foreign_key_relationships(
    connection,
    schema,
    table_name,
):

    expected_dimensions = (
        FACT_RELATIONSHIPS[table_name]
        if schema == "fact"
        else REFERENCE_RELATIONSHIPS[table_name]
    )

    expected = {
        (
            source_column,
            "dim",
            target_table,
            f"{target_table}Key",
        )
        for source_column, target_table
        in expected_dimensions.items()
    }

    expected.add(
        (
            "BatchID",
            "etl",
            "BatchExecution",
            "BatchID",
        )
    )

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            pc.name,
            rs.name,
            rt.name,
            rc.name,
            fk.is_disabled,
            fk.is_not_trusted,
            pc.is_nullable,
            fk.delete_referential_action,
            fk.update_referential_action

        FROM sys.foreign_keys AS fk

        INNER JOIN sys.foreign_key_columns AS fkc
            ON fk.object_id = fkc.constraint_object_id

        INNER JOIN sys.columns AS pc
            ON fkc.parent_object_id = pc.object_id
            AND fkc.parent_column_id = pc.column_id

        INNER JOIN sys.tables AS rt
            ON fkc.referenced_object_id = rt.object_id

        INNER JOIN sys.schemas AS rs
            ON rt.schema_id = rs.schema_id

        INNER JOIN sys.columns AS rc
            ON fkc.referenced_object_id = rc.object_id
            AND fkc.referenced_column_id = rc.column_id

        WHERE fk.parent_object_id = OBJECT_ID(?);
        """,
        f"{schema}.{table_name}",
    )

    rows = cursor.fetchall()

    actual = {
        tuple(row[:4])
        for row in rows
    }

    assert actual == expected

    for row in rows:

        assert not row[4]  # Enabled
        assert not row[5]  # Trusted
        assert not row[6]  # Mandatory key

        assert row[7] == 0  # No cascade delete
        assert row[8] == 0  # No cascade update


def test_no_fact_to_fact_relationships(connection):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)

        FROM sys.foreign_keys AS fk

        INNER JOIN sys.tables AS pt
            ON fk.parent_object_id = pt.object_id

        INNER JOIN sys.tables AS rt
            ON fk.referenced_object_id = rt.object_id

        WHERE pt.schema_id = SCHEMA_ID('fact')
        AND rt.schema_id = SCHEMA_ID('fact');
        """,
    )

    assert count == 0


# ======================================================
# FINANCIAL AND QUANTITY PRECISION TESTS
# ======================================================

@pytest.mark.parametrize(
    "schema, table_name, column_name, precision, scale",
    [
        (
            "fact",
            "PurchaseOrder",
            "PurchaseAmountLKR",
            19,
            2,
        ),
        (
            "fact",
            "PurchaseOrder",
            "OrderedQuantity",
            19,
            3,
        ),
        (
            "fact",
            "InventorySnapshot",
            "InventoryValueLKR",
            19,
            2,
        ),
        (
            "fact",
            "InventoryMovement",
            "UnitCostLKR",
            19,
            6,
        ),
        (
            "fact",
            "ProductionOrder",
            "TotalProductionCostLKR",
            19,
            2,
        ),
        (
            "fact",
            "ProductionOperation",
            "IdealProductionMinutes",
            25,
            6,
        ),
        (
            "fact",
            "SalesInvoice",
            "RevenueLKR",
            19,
            2,
        ),
        (
            "fact",
            "SalesInvoice",
            "COGSLKR",
            19,
            2,
        ),
        (
            "fact",
            "SalesInvoice",
            "GrossProfitLKR",
            19,
            2,
        ),
        (
            "fact",
            "Shipment",
            "FreightCostLKR",
            19,
            2,
        ),
        (
            "fact",
            "OperatingExpense",
            "ExpenseAmountLKR",
            19,
            2,
        ),
        (
            "fact",
            "DepartmentBudget",
            "BudgetAmountLKR",
            19,
            2,
        ),
        (
            "ref",
            "SupplierMaterial",
            "UnitPriceLKR",
            19,
            6,
        ),
        (
            "ref",
            "BillOfMaterials",
            "GrossQuantityPerUnit",
            19,
            6,
        ),
        (
            "ref",
            "ExchangeRate",
            "ExchangeRate",
            19,
            8,
        ),
    ],
)
def test_measure_precision(
    connection,
    schema,
    table_name,
    column_name,
    precision,
    scale,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            TYPE_NAME(user_type_id),
            precision,
            scale

        FROM sys.columns

        WHERE object_id = OBJECT_ID(?)
        AND name = ?;
        """,
        f"{schema}.{table_name}",
        column_name,
    )

    row = cursor.fetchone()

    assert row is not None

    assert tuple(row) == (
        "decimal",
        precision,
        scale,
    )


# ======================================================
# PRODUCTION KPI STRUCTURE
# ======================================================

def test_production_operation_base_measurements(
    connection,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT name
        FROM sys.columns
        WHERE object_id =
            OBJECT_ID('fact.ProductionOperation');
        """
    )

    columns = {
        row[0]
        for row in cursor.fetchall()
    }

    required = {
        "PlannedMinutes",
        "DowntimeMinutes",
        "IdleMinutes",
        "OperatingMinutes",
        "IdealCycleTimeMinutes",
        "IdealProductionMinutes",
        "ProducedQuantity",
        "AcceptedQuantity",
    }

    assert required.issubset(columns)

    assert not {
        "OEE",
        "Availability",
        "Performance",
        "QualityRate",
    }.intersection(columns)


def test_shipment_has_no_direct_product_relationship(
    connection,
):

    count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.columns

        WHERE object_id =
            OBJECT_ID('fact.Shipment')

        AND name = 'ProductKey';
        """,
    )

    assert count == 0


# ======================================================
# FACT INSERTION HELPERS
# ======================================================

def insert_test_invoice(
    connection,
    batch_id,
    invoice_id="__TEST_INV__",
    customer_key=-1,
    invoice_date_key=20251201,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.SalesInvoice
        (
            InvoiceDateKey,
            PaymentDueDateKey,
            CustomerKey,
            ProductKey,
            WarehouseKey,
            FactoryKey,
            CurrencyKey,
            InvoiceID,
            SalesOrderID,
            OutboundDeliveryID,
            InvoicedQuantity,
            InvoiceAmount,
            RevenueLKR,
            COGSLKR,
            GrossProfitLKR,
            ExchangeRate,
            InvoiceStatus,
            BatchID
        )

        OUTPUT INSERTED.SalesInvoiceKey

        VALUES
        (
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?, ?, ?,
            ?, ?
        );
        """,
        invoice_date_key,
        20251231,
        customer_key,
        -1,
        -1,
        -1,
        -1,
        invoice_id,
        "__TEST_SO__",
        "__TEST_OBD__",
        10,
        Decimal("10000.00"),
        Decimal("10000.00"),
        Decimal("6000.00"),
        Decimal("4000.00"),
        Decimal("1.00000000"),
        "Issued",
        batch_id,
    )

    return cursor.fetchone()[0]


def insert_test_inventory_snapshot(
    connection,
    batch_id,
    snapshot_id,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.InventorySnapshot
        (
            SnapshotDateKey,
            WarehouseKey,
            FactoryKey,
            ItemKey,
            SnapshotID,
            WarehouseID,
            ItemType,
            ItemID,
            StockQuantity,
            AverageUnitCostLKR,
            InventoryValueLKR,
            UnitOfMeasure,
            BatchID
        )

        OUTPUT INSERTED.InventorySnapshotKey

        VALUES
        (
            ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?
        );
        """,
        20251231,
        -1,
        -1,
        -1,
        snapshot_id,
        "__TEST_WH__",
        "MATERIAL",
        "__TEST_MAT__",
        Decimal("100.000"),
        Decimal("25.000000"),
        Decimal("2500.00"),
        "PCS",
        batch_id,
    )

    return cursor.fetchone()[0]


# ======================================================
# FACT BEHAVIOR TESTS
# ======================================================

def test_valid_fact_insertion(connection):

    batch_id = create_test_batch(connection)

    invoice_key = insert_test_invoice(
        connection,
        batch_id,
    )

    assert invoice_key > 0

    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            RevenueLKR,
            COGSLKR,
            GrossProfitLKR,
            BatchID

        FROM fact.SalesInvoice

        WHERE SalesInvoiceKey = ?;
        """,
        invoice_key,
    )

    assert tuple(cursor.fetchone()) == (
        Decimal("10000.00"),
        Decimal("6000.00"),
        Decimal("4000.00"),
        batch_id,
    )


def test_duplicate_fact_business_grain_rejected(
    connection,
):

    batch_id = create_test_batch(connection)

    insert_test_invoice(
        connection,
        batch_id,
    )

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_invoice(
            connection,
            batch_id,
        )


def test_orphan_dimension_key_rejected(connection):

    batch_id = create_test_batch(connection)

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_invoice(
            connection,
            batch_id,
            customer_key=-999999,
        )


def test_orphan_date_key_rejected(connection):

    batch_id = create_test_batch(connection)

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_invoice(
            connection,
            batch_id,
            invoice_date_key=99999999,
        )


def test_orphan_batch_key_rejected(connection):

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_invoice(
            connection,
            batch_id=-999999,
        )


def test_duplicate_inventory_snapshot_grain_rejected(
    connection,
):

    batch_id = create_test_batch(connection)

    insert_test_inventory_snapshot(
        connection,
        batch_id,
        "__TEST_SNAPSHOT_1__",
    )

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_inventory_snapshot(
            connection,
            batch_id,
            "__TEST_SNAPSHOT_2__",
        )


def test_pending_shipment_date_is_supported(
    connection,
):

    batch_id = create_test_batch(connection)

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.Shipment
        (
            ShipmentDateKey,
            ExpectedArrivalDateKey,
            ActualArrivalDateKey,
            CustomerKey,
            WarehouseKey,
            FactoryKey,
            TransportModeKey,
            DestinationGeographyKey,
            ShipmentID,
            OutboundDeliveryID,
            SalesOrderID,
            FreightCostLKR,
            ShipmentLeadTimeDays,
            ShipmentDelayDays,
            IsDelivered,
            IsOnTime,
            ShipmentStatus,
            BatchID
        )

        OUTPUT INSERTED.ShipmentKey

        VALUES
        (
            20251225,
            20260105,
            -3,
            -1,
            -1,
            -1,
            -1,
            -1,
            '__TEST_SHIPMENT__',
            '__TEST_OBD__',
            '__TEST_SO__',
            5000.00,
            NULL,
            NULL,
            0,
            NULL,
            'In Transit',
            ?
        );
        """,
        batch_id,
    )

    shipment_key = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT
            ActualArrivalDateKey,
            ShipmentLeadTimeDays,
            ShipmentDelayDays,
            IsDelivered,
            IsOnTime

        FROM fact.Shipment

        WHERE ShipmentKey = ?;
        """,
        shipment_key,
    )

    assert tuple(cursor.fetchone()) == (
        -3,
        None,
        None,
        False,
        None,
    )


# ======================================================
# REFERENCE BEHAVIOR TESTS
# ======================================================

def insert_test_exchange_rate(
    connection,
    batch_id,
    exchange_rate_id="__TEST_FX__",
):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO ref.ExchangeRate
        (
            ExchangeRateID,
            RateDateKey,
            CurrencyKey,
            BaseCurrencyKey,
            ExchangeRate,
            RateType,
            BatchID
        )

        OUTPUT INSERTED.ExchangeRateKey

        VALUES (?, ?, ?, ?, ?, ?, ?);
        """,
        exchange_rate_id,
        20251201,
        -1,
        -2,
        Decimal("300.12345678"),
        "TEST",
        batch_id,
    )

    return cursor.fetchone()[0]


def test_valid_reference_insertion(connection):

    batch_id = create_test_batch(connection)

    exchange_rate_key = insert_test_exchange_rate(
        connection,
        batch_id,
    )

    assert exchange_rate_key > 0

    rate = fetch_scalar(
        connection,
        """
        SELECT ExchangeRate
        FROM ref.ExchangeRate
        WHERE ExchangeRateKey = ?;
        """,
        exchange_rate_key,
    )

    assert rate == Decimal("300.12345678")


def test_duplicate_exchange_rate_grain_rejected(
    connection,
):

    batch_id = create_test_batch(connection)

    insert_test_exchange_rate(
        connection,
        batch_id,
        "__TEST_FX_1__",
    )

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_exchange_rate(
            connection,
            batch_id,
            "__TEST_FX_2__",
        )


def test_orphan_reference_batch_rejected(
    connection,
):

    with pytest.raises(pyodbc.IntegrityError):

        insert_test_exchange_rate(
            connection,
            batch_id=-999999,
        )