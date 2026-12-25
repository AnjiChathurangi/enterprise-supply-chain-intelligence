"""Warehouse business integrity and analytical index tests."""

from decimal import Decimal

import pyodbc
import pytest

from src.config.settings import WAREHOUSE_DATABASE
from src.database.connection import get_connection


# =====================================================
# EXPECTED BUSINESS CONSTRAINTS
# =====================================================

CONSTRAINTS = [

    ("fact", "PurchaseOrder",
     "CK_FactPurchaseOrder_Quantities"),

    ("fact", "PurchaseOrder",
     "CK_FactPurchaseOrder_Financials"),

    ("fact", "GoodsReceipt",
     "CK_FactGoodsReceipt_Quantities"),

    ("fact", "GoodsReceipt",
     "CK_FactGoodsReceipt_Financials"),

    ("fact", "InboundDelivery",
     "CK_FactInboundDelivery_Completion"),

    ("fact", "InventoryMovement",
     "CK_FactInventoryMovement_Quantities"),

    ("fact", "InventoryMovement",
     "CK_FactInventoryMovement_Values"),

    ("fact", "InventoryMovement",
     "CK_FactInventoryMovement_Balance"),

    ("fact", "InventorySnapshot",
     "CK_FactInventorySnapshot_Values"),

    ("fact", "InventoryPolicy",
     "CK_FactInventoryPolicy_Planning"),

    ("fact", "ProductionPlan",
     "CK_FactProductionPlan_Measures"),

    ("fact", "ProductionOrder",
     "CK_FactProductionOrder_Quantities"),

    ("fact", "ProductionOrder",
     "CK_FactProductionOrder_Costs"),

    ("fact", "ProductionOperation",
     "CK_FactProductionOperation_Time"),

    ("fact", "ProductionOperation",
     "CK_FactProductionOperation_Quantities"),

    ("fact", "MaterialConsumption",
     "CK_FactMaterialConsumption_Measures"),

    ("fact", "QualityInspection",
     "CK_FactQualityInspection_Quantities"),

    ("fact", "QualityDefect",
     "CK_FactQualityDefect_Quantity"),

    ("fact", "SalesOrder",
     "CK_FactSalesOrder_Quantities"),

    ("fact", "SalesOrder",
     "CK_FactSalesOrder_Financials"),

    ("fact", "SalesInvoice",
     "CK_FactSalesInvoice_Financials"),

    ("fact", "OutboundDelivery",
     "CK_FactOutboundDelivery_Measures"),

    ("fact", "Shipment",
     "CK_FactShipment_Freight"),

    ("fact", "Shipment",
     "CK_FactShipment_Completion"),

    ("fact", "OperatingExpense",
     "CK_FactOperatingExpense_Amount"),

    ("fact", "DepartmentBudget",
     "CK_FactDepartmentBudget_Amount"),

    ("ref", "SupplierMaterial",
     "CK_RefSupplierMaterial_Measures"),

    ("ref", "BillOfMaterials",
     "CK_RefBillOfMaterials_Measures"),

    ("ref", "ExchangeRate",
     "CK_RefExchangeRate_Positive"),

    ("dim", "Supplier",
     "CK_DimSupplier_BusinessMeasures"),

    ("dim", "Customer",
     "CK_DimCustomer_BusinessMeasures"),

    ("dim", "Product",
     "CK_DimProduct_BusinessMeasures"),

    ("dim", "Material",
     "CK_DimMaterial_BusinessMeasures"),

    ("dim", "Item",
     "CK_DimItem_StandardCost"),

    ("dim", "Factory",
     "CK_DimFactory_NumberOfLines"),

    ("dim", "Warehouse",
     "CK_DimWarehouse_Capacity"),

    ("dim", "ProductionLine",
     "CK_DimProductionLine_BusinessMeasures"),
]


# =====================================================
# EXPECTED ANALYTICAL INDEXES
# =====================================================

INDEXES = [

    (
        "PurchaseOrder",
        "IX_FactPurchaseOrder_DateSupplier",
        ["OrderDateKey", "SupplierKey"],
    ),

    (
        "PurchaseOrder",
        "IX_FactPurchaseOrder_SupplierDate",
        ["SupplierKey", "OrderDateKey"],
    ),

    (
        "InboundDelivery",
        "IX_FactInboundDelivery_SupplierDate",
        ["SupplierKey", "ExpectedDeliveryDateKey"],
    ),

    (
        "GoodsReceipt",
        "IX_FactGoodsReceipt_DateMaterial",
        ["ReceiptDateKey", "MaterialKey"],
    ),

    (
        "InventoryMovement",
        "IX_FactInventoryMovement_WarehouseItemDate",
        ["WarehouseKey", "ItemKey", "MovementDateKey"],
    ),

    (
        "InventoryMovement",
        "IX_FactInventoryMovement_DateType",
        ["MovementDateKey", "MovementTypeKey"],
    ),

    (
        "InventorySnapshot",
        "IX_FactInventorySnapshot_DateWarehouse",
        ["SnapshotDateKey", "WarehouseKey"],
    ),

    (
        "InventorySnapshot",
        "IX_FactInventorySnapshot_ItemDate",
        ["ItemKey", "SnapshotDateKey"],
    ),

    (
        "InventoryPolicy",
        "IX_FactInventoryPolicy_WarehouseMaterial",
        ["WarehouseKey", "MaterialKey", "EffectiveDateKey"],
    ),

    (
        "ProductionPlan",
        "IX_FactProductionPlan_DateFactory",
        ["PlanDateKey", "FactoryKey"],
    ),

    (
        "ProductionOrder",
        "IX_FactProductionOrder_DateFactory",
        ["ProductionDateKey", "FactoryKey"],
    ),

    (
        "ProductionOrder",
        "IX_FactProductionOrder_ProductDate",
        ["ProductKey", "ProductionDateKey"],
    ),

    (
        "ProductionOperation",
        "IX_FactProductionOperation_DateLine",
        ["OperationDateKey", "ProductionLineKey"],
    ),

    (
        "MaterialConsumption",
        "IX_FactMaterialConsumption_MaterialDate",
        ["MaterialKey", "ConsumptionDateKey"],
    ),

    (
        "QualityInspection",
        "IX_FactQualityInspection_DateFactory",
        ["InspectionDateKey", "FactoryKey"],
    ),

    (
        "QualityDefect",
        "IX_FactQualityDefect_DateCategory",
        ["InspectionDateKey", "DefectCategoryKey"],
    ),

    (
        "SalesOrder",
        "IX_FactSalesOrder_DateProduct",
        ["OrderDateKey", "ProductKey"],
    ),

    (
        "SalesOrder",
        "IX_FactSalesOrder_CustomerDate",
        ["CustomerKey", "OrderDateKey"],
    ),

    (
        "SalesInvoice",
        "IX_FactSalesInvoice_DateProduct",
        ["InvoiceDateKey", "ProductKey"],
    ),

    (
        "SalesInvoice",
        "IX_FactSalesInvoice_CustomerDate",
        ["CustomerKey", "InvoiceDateKey"],
    ),

    (
        "OutboundDelivery",
        "IX_FactOutboundDelivery_Order",
        ["SalesOrderID", "DispatchDateKey"],
    ),

    (
        "Shipment",
        "IX_FactShipment_DateMode",
        ["ShipmentDateKey", "TransportModeKey"],
    ),

    (
        "Shipment",
        "IX_FactShipment_OutboundDelivery",
        ["OutboundDeliveryID"],
    ),

    (
        "OperatingExpense",
        "IX_FactOperatingExpense_DateFactory",
        ["ExpenseDateKey", "FactoryKey"],
    ),

    (
        "DepartmentBudget",
        "IX_FactDepartmentBudget_DateFactory",
        ["BudgetMonthDateKey", "FactoryKey"],
    ),
]


# =====================================================
# CONNECTION AND HELPERS
# =====================================================

@pytest.fixture
def connection():

    conn = get_connection(
        database=WAREHOUSE_DATABASE,
        autocommit=False,
    )

    try:

        conn.cursor().execute(
            """
            SET QUOTED_IDENTIFIER ON;
            SET ANSI_NULLS ON;
            SET ANSI_PADDING ON;
            SET ANSI_WARNINGS ON;
            SET CONCAT_NULL_YIELDS_NULL ON;
            SET ARITHABORT ON;
            SET NUMERIC_ROUNDABORT OFF;
            SET XACT_ABORT OFF;
            """
        )

        yield conn

    finally:

        try:
            conn.rollback()
        finally:
            conn.close()


@pytest.fixture
def batch_id(connection):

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
        "Warehouse constraint integration test",
        "FULL",
    )

    return cursor.fetchone()[0]


def fetch_rows(connection, query, *parameters):

    cursor = connection.cursor()

    cursor.execute(query, *parameters)

    return [
        tuple(row)
        for row in cursor.fetchall()
    ]


def fetch_scalar(connection, query, *parameters):

    return fetch_rows(
        connection,
        query,
        *parameters,
    )[0][0]


def assert_constraint_violation(
    connection,
    constraint_name,
    query,
    *parameters,
):

    with pytest.raises(pyodbc.IntegrityError) as error:

        connection.cursor().execute(
            query,
            *parameters,
        )

    message = str(error.value)

    assert "547" in message
    assert constraint_name in message


# =====================================================
# CONSTRAINT STRUCTURAL VALIDATION
# =====================================================

@pytest.mark.parametrize(
    "schema,table,constraint",
    CONSTRAINTS,
)
def test_business_constraint(
    connection,
    schema,
    table,
    constraint,
):

    rows = fetch_rows(
        connection,
        """
        SELECT
            is_disabled,
            is_not_trusted
        FROM sys.check_constraints
        WHERE parent_object_id = OBJECT_ID(?)
          AND name = ?;
        """,
        f"{schema}.{table}",
        constraint,
    )

    assert rows == [(False, False)]


# =====================================================
# ANALYTICAL INDEX VALIDATION
# =====================================================

@pytest.mark.parametrize(
    "table,index_name,key_columns",
    INDEXES,
)
def test_analytical_index(
    connection,
    table,
    index_name,
    key_columns,
):

    rows = fetch_rows(
        connection,
        """
        SELECT
            i.type_desc,
            i.is_disabled,
            i.is_hypothetical
        FROM sys.indexes AS i
        WHERE i.object_id = OBJECT_ID(?)
          AND i.name = ?;
        """,
        f"fact.{table}",
        index_name,
    )

    assert rows == [
        ("NONCLUSTERED", False, False)
    ]

    actual_columns = fetch_rows(
        connection,
        """
        SELECT c.name
        FROM sys.indexes AS i

        INNER JOIN sys.index_columns AS ic
            ON i.object_id = ic.object_id
           AND i.index_id = ic.index_id

        INNER JOIN sys.columns AS c
            ON ic.object_id = c.object_id
           AND ic.column_id = c.column_id

        WHERE i.object_id = OBJECT_ID(?)
          AND i.name = ?
          AND ic.key_ordinal > 0

        ORDER BY ic.key_ordinal;
        """,
        f"fact.{table}",
        index_name,
    )

    assert [
        row[0]
        for row in actual_columns
    ] == key_columns

    included_count = fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.indexes AS i

        INNER JOIN sys.index_columns AS ic
            ON i.object_id = ic.object_id
           AND i.index_id = ic.index_id

        WHERE i.object_id = OBJECT_ID(?)
          AND i.name = ?
          AND ic.is_included_column = 1;
        """,
        f"fact.{table}",
        index_name,
    )

    assert included_count > 0


# =====================================================
# DATABASE HEALTH
# =====================================================

def test_all_check_constraints_trusted(connection):

    assert fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.check_constraints
        WHERE is_disabled = 1
           OR is_not_trusted = 1;
        """,
    ) == 0


def test_all_foreign_keys_trusted(connection):

    assert fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.foreign_keys
        WHERE is_disabled = 1
           OR is_not_trusted = 1;
        """,
    ) == 0


def test_no_disabled_indexes(connection):

    assert fetch_scalar(
        connection,
        """
        SELECT COUNT(*)
        FROM sys.indexes
        WHERE is_disabled = 1;
        """,
    ) == 0


def test_query_store_enabled(connection):

    assert fetch_scalar(
        connection,
        """
        SELECT is_query_store_on
        FROM sys.databases
        WHERE database_id = DB_ID();
        """,
    )


def test_automatic_statistics_enabled(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            is_auto_create_stats_on,
            is_auto_update_stats_on
        FROM sys.databases
        WHERE database_id = DB_ID();
        """,
    )

    assert rows == [(True, True)]


# =====================================================
# SALES INVOICE TEST FIXTURE
# =====================================================

@pytest.fixture
def invoice_key(connection, batch_id):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.SalesInvoice
        (
            InvoiceID,
            SalesOrderID,
            OutboundDeliveryID,
            InvoiceDateKey,
            PaymentDueDateKey,
            CustomerKey,
            ProductKey,
            WarehouseKey,
            FactoryKey,
            CurrencyKey,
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
            '__TEST_INV__',
            '__TEST_SO__',
            '__TEST_OBD__',
            20251201,
            20251231,
            -1, -1, -1, -1, -1,
            10,
            10000,
            10000,
            6000,
            4000,
            1,
            'Issued',
            ?
        );
        """,
        batch_id,
    )

    return cursor.fetchone()[0]


@pytest.mark.parametrize(
    "column,value",
    [
        ("InvoicedQuantity", 0),
        ("RevenueLKR", -100),
        ("COGSLKR", -100),
        ("ExchangeRate", 0),
        ("GrossProfitLKR", 9999),
    ],
)
def test_invalid_invoice_rejected(
    connection,
    invoice_key,
    column,
    value,
):

    assert_constraint_violation(
        connection,
        "CK_FactSalesInvoice_Financials",
        f"""
        UPDATE fact.SalesInvoice
        SET [{column}] = ?
        WHERE SalesInvoiceKey = ?;
        """,
        value,
        invoice_key,
    )


def test_negative_gross_profit_allowed(
    connection,
    invoice_key,
):

    connection.cursor().execute(
        """
        UPDATE fact.SalesInvoice
        SET
            COGSLKR = 12000,
            GrossProfitLKR = -2000
        WHERE SalesInvoiceKey = ?;
        """,
        invoice_key,
    )

    result = fetch_scalar(
        connection,
        """
        SELECT GrossProfitLKR
        FROM fact.SalesInvoice
        WHERE SalesInvoiceKey = ?;
        """,
        invoice_key,
    )

    assert result == Decimal("-2000.00")


# =====================================================
# INVENTORY SNAPSHOT TEST FIXTURE
# =====================================================

@pytest.fixture
def snapshot_key(connection, batch_id):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.InventorySnapshot
        (
            SnapshotID,
            SnapshotDateKey,
            WarehouseKey,
            FactoryKey,
            ItemKey,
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
            '__TEST_SNAP__',
            20251231,
            -1, -1, -1,
            '__TEST_WH__',
            'MATERIAL',
            '__TEST_MAT__',
            100,
            25,
            2500,
            'M',
            ?
        );
        """,
        batch_id,
    )

    return cursor.fetchone()[0]


@pytest.mark.parametrize(
    "column,value",
    [
        ("StockQuantity", -1),
        ("AverageUnitCostLKR", -1),
        ("InventoryValueLKR", -1),
        ("ItemType", "INVALID"),
    ],
)
def test_invalid_inventory_snapshot_rejected(
    connection,
    snapshot_key,
    column,
    value,
):

    assert_constraint_violation(
        connection,
        "CK_FactInventorySnapshot_Values",
        f"""
        UPDATE fact.InventorySnapshot
        SET [{column}] = ?
        WHERE InventorySnapshotKey = ?;
        """,
        value,
        snapshot_key,
    )


def test_zero_inventory_allowed(
    connection,
    snapshot_key,
):

    connection.cursor().execute(
        """
        UPDATE fact.InventorySnapshot
        SET
            StockQuantity = 0,
            InventoryValueLKR = 0
        WHERE InventorySnapshotKey = ?;
        """,
        snapshot_key,
    )

    assert fetch_scalar(
        connection,
        """
        SELECT StockQuantity
        FROM fact.InventorySnapshot
        WHERE InventorySnapshotKey = ?;
        """,
        snapshot_key,
    ) == 0


# =====================================================
# SHIPMENT TEST FIXTURE
# =====================================================

@pytest.fixture
def shipment_key(connection, batch_id):

    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO fact.Shipment
        (
            ShipmentID,
            OutboundDeliveryID,
            SalesOrderID,
            ShipmentDateKey,
            ExpectedArrivalDateKey,
            ActualArrivalDateKey,
            CustomerKey,
            WarehouseKey,
            FactoryKey,
            TransportModeKey,
            DestinationGeographyKey,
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
            '__TEST_SHIP__',
            '__TEST_OBD__',
            '__TEST_SO__',
            20251231,
            20260105,
            -3,
            -1, -1, -1, -1, -1,
            5000,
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

    return cursor.fetchone()[0]


@pytest.mark.parametrize(
    "column,value",
    [
        ("IsDelivered", 1),
        ("ActualArrivalDateKey", 20260105),
        ("ShipmentLeadTimeDays", 5),
        ("IsOnTime", 1),
    ],
)
def test_invalid_pending_shipment_rejected(
    connection,
    shipment_key,
    column,
    value,
):

    assert_constraint_violation(
        connection,
        "CK_FactShipment_Completion",
        f"""
        UPDATE fact.Shipment
        SET [{column}] = ?
        WHERE ShipmentKey = ?;
        """,
        value,
        shipment_key,
    )


def test_negative_freight_rejected(
    connection,
    shipment_key,
):

    assert_constraint_violation(
        connection,
        "CK_FactShipment_Freight",
        """
        UPDATE fact.Shipment
        SET FreightCostLKR = -1
        WHERE ShipmentKey = ?;
        """,
        shipment_key,
    )


def test_valid_completed_shipment(
    connection,
    shipment_key,
):

    connection.cursor().execute(
        """
        UPDATE fact.Shipment
        SET
            ActualArrivalDateKey = 20260104,
            ShipmentLeadTimeDays = 4,
            ShipmentDelayDays = -1,
            IsDelivered = 1,
            IsOnTime = 1,
            ShipmentStatus = 'Delivered'
        WHERE ShipmentKey = ?;
        """,
        shipment_key,
    )

    assert fetch_scalar(
        connection,
        """
        SELECT IsDelivered
        FROM fact.Shipment
        WHERE ShipmentKey = ?;
        """,
        shipment_key,
    )


# =====================================================
# EXCHANGE RATE CONSTRAINT
# =====================================================

@pytest.mark.parametrize("rate", [0, -1])
def test_nonpositive_exchange_rate_rejected(
    connection,
    batch_id,
    rate,
):

    assert_constraint_violation(
        connection,
        "CK_RefExchangeRate_Positive",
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
        VALUES
        (
            '__TEST_FX__',
            20251231,
            -1,
            -2,
            ?,
            'TEST',
            ?
        );
        """,
        rate,
        batch_id,
    )


# =====================================================
# DIMENSION CONSTRAINT ENFORCEMENT
# =====================================================

@pytest.mark.parametrize(
    "table,key_column,column,value,constraint",
    [
        (
            "Supplier",
            "SupplierKey",
            "StandardLeadTimeDays",
            -1,
            "CK_DimSupplier_BusinessMeasures",
        ),
        (
            "Customer",
            "CustomerKey",
            "PaymentTermsDays",
            -1,
            "CK_DimCustomer_BusinessMeasures",
        ),
        (
            "Product",
            "ProductKey",
            "StandardUnitCostLKR",
            -1,
            "CK_DimProduct_BusinessMeasures",
        ),
        (
            "Material",
            "MaterialKey",
            "MinimumOrderQuantity",
            -1,
            "CK_DimMaterial_BusinessMeasures",
        ),
        (
            "Item",
            "ItemKey",
            "StandardUnitCostLKR",
            -1,
            "CK_DimItem_StandardCost",
        ),
        (
            "Factory",
            "FactoryKey",
            "NumberOfLines",
            -1,
            "CK_DimFactory_NumberOfLines",
        ),
        (
            "Warehouse",
            "WarehouseKey",
            "StorageCapacityM3",
            -1,
            "CK_DimWarehouse_Capacity",
        ),
        (
            "ProductionLine",
            "ProductionLineKey",
            "TargetEfficiency",
            1.5,
            "CK_DimProductionLine_BusinessMeasures",
        ),
    ],
)
def test_invalid_dimension_measure_rejected(
    connection,
    table,
    key_column,
    column,
    value,
    constraint,
):

    assert_constraint_violation(
        connection,
        constraint,
        f"""
        UPDATE dim.[{table}]
        SET [{column}] = ?
        WHERE [{key_column}] = -1;
        """,
        value,
    )