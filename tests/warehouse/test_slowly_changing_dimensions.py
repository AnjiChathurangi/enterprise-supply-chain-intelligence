"""Integration tests for warehouse slowly changing dimensions."""

import json

import pyodbc
import pytest

from src.config.settings import WAREHOUSE_DATABASE
from src.database.connection import get_connection


BASELINE = "2023-01-01T00:00:00.000"
CHANGE_DATE = "2025-07-01T00:00:00.000"
SECOND_CHANGE = "2025-10-01T00:00:00.000"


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
        "SCD integration test",
        "INCREMENTAL",
    )

    return cursor.fetchone()[0]


def upsert(
    connection,
    batch_id,
    dimension,
    record,
    effective_from=BASELINE,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        DECLARE @Key INT;
        DECLARE @Action VARCHAR(30);

        EXEC etl.usp_UpsertDimension
            @Dimension = ?,
            @Record = ?,
            @EffectiveFrom = ?,
            @BatchID = ?,
            @DimensionKey = @Key OUTPUT,
            @Action = @Action OUTPUT;

        SELECT @Key, @Action;
        """,
        dimension,
        json.dumps(record),
        effective_from,
        batch_id,
    )

    return tuple(cursor.fetchone())


def resolve(
    connection,
    dimension,
    business_id,
    as_of,
    item_type=None,
):

    cursor = connection.cursor()

    cursor.execute(
        """
        DECLARE @Key INT;

        EXEC etl.usp_ResolveDimensionKey
            @Dimension = ?,
            @BusinessID = ?,
            @AsOfDate = ?,
            @DimensionKey = @Key OUTPUT,
            @ItemType = ?;

        SELECT @Key;
        """,
        dimension,
        business_id,
        as_of,
        item_type,
    )

    return cursor.fetchone()[0]


def fetch_rows(connection, query, *parameters):

    cursor = connection.cursor()
    cursor.execute(query, *parameters)

    return [
        tuple(row)
        for row in cursor.fetchall()
    ]


# =====================================================
# TEST RECORDS
# =====================================================

def supplier_record():

    return {
        "SupplierID": "__TEST_SUP__",
        "SupplierName": "Test Supplier",
        "Country": "Sri Lanka",
        "SupplierType": "Domestic",
        "CurrencyCode": "LKR",
        "StandardLeadTimeDays": 7,
        "PaymentTermsDays": 30,
        "DeliveryReliability": 0.95,
        "BaselineRejectionRate": 0.02,
        "SupplierRating": "A",
        "SupplierStatus": "Active",
    }


def customer_record():

    return {
        "CustomerID": "__TEST_CUS__",
        "CustomerName": "Test Customer",
        "Country": "Sri Lanka",
        "MarketType": "Domestic",
        "CustomerSegment": "Retail",
        "CurrencyCode": "LKR",
        "PaymentTermsDays": 30,
        "DemandWeight": 1.0,
        "CustomerStatus": "Active",
    }


def product_record():

    return {
        "ProductID": "__TEST_PRD__",
        "SKU": "TEST-SKU",
        "ProductName": "Test T-Shirt",
        "ProductCategory": "T-Shirts",
        "UnitOfMeasure": "PCS",
        "StandardSellingPriceLKR": 1500,
        "StandardUnitCostLKR": 1000,
        "StandardMaterialCostLKR": 800,
        "StandardLabourCostLKR": 120,
        "StandardOverheadCostLKR": 80,
        "IdealCycleTimeMinutes": 2.0,
        "DemandWeight": 1.0,
        "ProductStatus": "Active",
    }


def material_record():

    return {
        "MaterialID": "__TEST_MAT__",
        "MaterialCode": "TEST-FABRIC",
        "MaterialName": "Test Fabric",
        "MaterialCategory": "Fabric",
        "UnitOfMeasure": "M",
        "StandardUnitCostLKR": 250,
        "MinimumOrderQuantity": 100,
        "StandardLeadTimeDays": 7,
        "MaterialStatus": "Active",
    }


def factory_record():

    return {
        "FactoryID": "__TEST_FAC__",
        "FactoryName": "Test Factory",
        "Location": "Biyagama",
        "Country": "Sri Lanka",
        "NumberOfLines": 5,
        "OperatingStatus": "Active",
    }


def warehouse_record():

    return {
        "WarehouseID": "__TEST_WH__",
        "WarehouseName": "Test Warehouse",
        "WarehouseType": "Raw Materials",
        "FactoryID": "__TEST_FAC__",
        "FactoryName": "Test Factory",
        "FactoryLocation": "Biyagama",
        "StorageCapacityM3": 1000,
        "OperatingStatus": "Active",
    }


def production_line_record():

    return {
        "LineID": "__TEST_LINE__",
        "LineName": "Test Line",
        "FactoryID": "__TEST_FAC__",
        "FactoryName": "Test Factory",
        "WorkersPerShift": 30,
        "ShiftsPerDay": 2,
        "ShiftDurationMinutes": 480,
        "TargetEfficiency": 0.85,
        "BaselineDowntimeRate": 0.10,
        "OperatingStatus": "Active",
    }


TYPE1_CASES = [
    ("Factory", factory_record, "FactoryName", "Renamed Factory"),
    ("Warehouse", warehouse_record, "StorageCapacityM3", 1500),
    (
        "ProductionLine",
        production_line_record,
        "WorkersPerShift",
        40,
    ),
]


HYBRID_CASES = [
    (
        "Supplier",
        supplier_record,
        "SupplierName",
        "Corrected Supplier",
        "StandardLeadTimeDays",
        14,
    ),
    (
        "Customer",
        customer_record,
        "CustomerName",
        "Corrected Customer",
        "PaymentTermsDays",
        60,
    ),
    (
        "Product",
        product_record,
        "ProductName",
        "Corrected Product",
        "StandardUnitCostLKR",
        1100,
    ),
    (
        "Material",
        material_record,
        "MaterialName",
        "Corrected Material",
        "StandardUnitCostLKR",
        300,
    ),
]


# =====================================================
# PROCEDURE REGISTRY
# =====================================================

@pytest.mark.parametrize(
    "procedure",
    [
        "usp_UpsertDimension",
        "usp_ResolveDimensionKey",
        "usp_ValidateDimensionHistory",
    ],
)
def test_procedure_exists(connection, procedure):

    rows = fetch_rows(
        connection,
        """
        SELECT OBJECT_ID(?, 'P');
        """,
        f"etl.{procedure}",
    )

    assert rows[0][0] is not None


# =====================================================
# TYPE 1 DIMENSIONS
# =====================================================

@pytest.mark.parametrize(
    "dimension,factory,attribute,new_value",
    TYPE1_CASES,
)
def test_type1_insert(
    connection,
    batch_id,
    dimension,
    factory,
    attribute,
    new_value,
):

    key, action = upsert(
        connection,
        batch_id,
        dimension,
        factory(),
    )

    assert key > 0
    assert action == "INSERTED"


@pytest.mark.parametrize(
    "dimension,factory,attribute,new_value",
    TYPE1_CASES,
)
def test_type1_unchanged(
    connection,
    batch_id,
    dimension,
    factory,
    attribute,
    new_value,
):

    record = factory()

    key, _ = upsert(
        connection, batch_id, dimension, record
    )

    assert upsert(
        connection, batch_id, dimension, record
    ) == (key, "UNCHANGED")


@pytest.mark.parametrize(
    "dimension,factory,attribute,new_value",
    TYPE1_CASES,
)
def test_type1_overwrite(
    connection,
    batch_id,
    dimension,
    factory,
    attribute,
    new_value,
):

    record = factory()

    key, _ = upsert(
        connection, batch_id, dimension, record
    )

    record[attribute] = new_value

    assert upsert(
        connection,
        batch_id,
        dimension,
        record,
        CHANGE_DATE,
    ) == (key, "TYPE1_UPDATED")

    rows = fetch_rows(
        connection,
        f"""
        SELECT [{attribute}]
        FROM dim.[{dimension}]
        WHERE [{dimension}Key] = ?;
        """,
        key,
    )

    assert rows[0][0] == new_value


# =====================================================
# HYBRID DIMENSIONS
# =====================================================

@pytest.mark.parametrize(
    "dimension,factory,t1,v1,t2,v2",
    HYBRID_CASES,
)
def test_hybrid_initial_version(
    connection,
    batch_id,
    dimension,
    factory,
    t1,
    v1,
    t2,
    v2,
):

    key, action = upsert(
        connection,
        batch_id,
        dimension,
        factory(),
    )

    assert action == "INSERTED"

    rows = fetch_rows(
        connection,
        f"""
        SELECT
            VersionNumber,
            IsCurrent,
            DATALENGTH(RowHash)
        FROM dim.[{dimension}]
        WHERE [{dimension}Key] = ?;
        """,
        key,
    )

    assert rows == [(1, True, 32)]


@pytest.mark.parametrize(
    "dimension,factory,t1,v1,t2,v2",
    HYBRID_CASES,
)
def test_hybrid_unchanged(
    connection,
    batch_id,
    dimension,
    factory,
    t1,
    v1,
    t2,
    v2,
):

    record = factory()

    key, _ = upsert(
        connection, batch_id, dimension, record
    )

    assert upsert(
        connection, batch_id, dimension, record
    ) == (key, "UNCHANGED")


@pytest.mark.parametrize(
    "dimension,factory,t1,v1,t2,v2",
    HYBRID_CASES,
)
def test_hybrid_type1_change(
    connection,
    batch_id,
    dimension,
    factory,
    t1,
    v1,
    t2,
    v2,
):

    record = factory()

    key, _ = upsert(
        connection, batch_id, dimension, record
    )

    record[t1] = v1

    assert upsert(
        connection,
        batch_id,
        dimension,
        record,
        CHANGE_DATE,
    ) == (key, "TYPE1_UPDATED")

    rows = fetch_rows(
        connection,
        f"""
        SELECT [{t1}], VersionNumber
        FROM dim.[{dimension}]
        WHERE [{dimension}Key] = ?;
        """,
        key,
    )

    assert rows == [(v1, 1)]


@pytest.mark.parametrize(
    "dimension,factory,t1,v1,t2,v2",
    HYBRID_CASES,
)
def test_hybrid_type2_change(
    connection,
    batch_id,
    dimension,
    factory,
    t1,
    v1,
    t2,
    v2,
):

    record = factory()

    old_key, _ = upsert(
        connection, batch_id, dimension, record
    )

    original_value = record[t2]
    record[t2] = v2

    new_key, action = upsert(
        connection,
        batch_id,
        dimension,
        record,
        CHANGE_DATE,
    )

    assert action == "TYPE2_UPDATED"
    assert new_key != old_key

    rows = fetch_rows(
        connection,
        f"""
        SELECT
            [{t2}],
            VersionNumber,
            IsCurrent
        FROM dim.[{dimension}]
        WHERE [{dimension}Key] IN (?, ?)
        ORDER BY VersionNumber;
        """,
        old_key,
        new_key,
    )

    assert rows == [
        (original_value, 1, False),
        (v2, 2, True),
    ]


@pytest.mark.parametrize(
    "dimension,factory,t1,v1,t2,v2",
    HYBRID_CASES,
)
def test_combined_type1_type2_change(
    connection,
    batch_id,
    dimension,
    factory,
    t1,
    v1,
    t2,
    v2,
):

    record = factory()

    old_key, _ = upsert(
        connection, batch_id, dimension, record
    )

    record[t1] = v1
    record[t2] = v2

    new_key, action = upsert(
        connection,
        batch_id,
        dimension,
        record,
        CHANGE_DATE,
    )

    assert action == "TYPE1_TYPE2_UPDATED"

    rows = fetch_rows(
        connection,
        f"""
        SELECT [{t1}], VersionNumber
        FROM dim.[{dimension}]
        WHERE [{dimension}Key] IN (?, ?)
        ORDER BY VersionNumber;
        """,
        old_key,
        new_key,
    )

    assert rows == [
        (v1, 1),
        (v1, 2),
    ]


# =====================================================
# HISTORICAL LOOKUPS
# =====================================================

def test_effective_date_boundary(connection, batch_id):

    record = supplier_record()

    old_key, _ = upsert(
        connection, batch_id, "Supplier", record
    )

    record["StandardLeadTimeDays"] = 14

    new_key, _ = upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        CHANGE_DATE,
    )

    assert resolve(
        connection,
        "Supplier",
        record["SupplierID"],
        "2025-06-30T23:59:59.999",
    ) == old_key

    assert resolve(
        connection,
        "Supplier",
        record["SupplierID"],
        CHANGE_DATE,
    ) == new_key


def test_unknown_business_key(connection):

    assert resolve(
        connection,
        "Supplier",
        "__NONEXISTENT__",
        CHANGE_DATE,
    ) == -1


def test_lookup_before_first_version(connection, batch_id):

    record = supplier_record()

    upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        CHANGE_DATE,
    )

    assert resolve(
        connection,
        "Supplier",
        record["SupplierID"],
        BASELINE,
    ) == -1


def test_multiple_historical_versions(connection, batch_id):

    record = supplier_record()

    key1, _ = upsert(
        connection, batch_id, "Supplier", record
    )

    record["StandardLeadTimeDays"] = 14

    key2, _ = upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        CHANGE_DATE,
    )

    record["StandardLeadTimeDays"] = 21

    key3, _ = upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        SECOND_CHANGE,
    )

    assert len({key1, key2, key3}) == 3

    rows = fetch_rows(
        connection,
        """
        SELECT VersionNumber, IsCurrent
        FROM dim.Supplier
        WHERE SupplierID = ?
        ORDER BY VersionNumber;
        """,
        record["SupplierID"],
    )

    assert rows == [
        (1, False),
        (2, False),
        (3, True),
    ]


# =====================================================
# ITEM SYNCHRONIZATION
# =====================================================

@pytest.mark.parametrize(
    "dimension,factory,item_type,id_column",
    [
        ("Product", product_record, "PRODUCT", "ProductID"),
        ("Material", material_record, "MATERIAL", "MaterialID"),
    ],
)
def test_item_initial_synchronization(
    connection,
    batch_id,
    dimension,
    factory,
    item_type,
    id_column,
):

    record = factory()

    upsert(connection, batch_id, dimension, record)

    item_key = resolve(
        connection,
        "Item",
        record[id_column],
        BASELINE,
        item_type,
    )

    assert item_key > 0


@pytest.mark.parametrize(
    "dimension,factory,item_type,id_column",
    [
        ("Product", product_record, "PRODUCT", "ProductID"),
        ("Material", material_record, "MATERIAL", "MaterialID"),
    ],
)
def test_item_type2_synchronization(
    connection,
    batch_id,
    dimension,
    factory,
    item_type,
    id_column,
):

    record = factory()

    upsert(connection, batch_id, dimension, record)

    old_item_key = resolve(
        connection,
        "Item",
        record[id_column],
        BASELINE,
        item_type,
    )

    record["StandardUnitCostLKR"] += 100

    upsert(
        connection,
        batch_id,
        dimension,
        record,
        CHANGE_DATE,
    )

    new_item_key = resolve(
        connection,
        "Item",
        record[id_column],
        CHANGE_DATE,
        item_type,
    )

    assert new_item_key > 0
    assert old_item_key != new_item_key


def test_product_only_change_does_not_version_item(
    connection,
    batch_id,
):

    record = product_record()

    upsert(connection, batch_id, "Product", record)

    old_item_key = resolve(
        connection,
        "Item",
        record["ProductID"],
        BASELINE,
        "PRODUCT",
    )

    record["StandardSellingPriceLKR"] += 200

    _, action = upsert(
        connection,
        batch_id,
        "Product",
        record,
        CHANGE_DATE,
    )

    assert action == "TYPE2_UPDATED"

    assert resolve(
        connection,
        "Item",
        record["ProductID"],
        CHANGE_DATE,
        "PRODUCT",
    ) == old_item_key


# =====================================================
# INPUT VALIDATION
# =====================================================

def test_unsupported_dimension(connection, batch_id):

    with pytest.raises(pyodbc.Error):

        upsert(
            connection,
            batch_id,
            "InvalidDimension",
            supplier_record(),
        )


def test_missing_attribute(connection, batch_id):

    record = supplier_record()
    del record["SupplierName"]

    with pytest.raises(pyodbc.Error):

        upsert(connection, batch_id, "Supplier", record)


def test_unexpected_attribute(connection, batch_id):

    record = supplier_record()
    record["InvalidAttribute"] = "Invalid"

    with pytest.raises(pyodbc.Error):

        upsert(connection, batch_id, "Supplier", record)


def test_invalid_batch(connection):

    with pytest.raises(pyodbc.Error):

        upsert(
            connection,
            -999999,
            "Supplier",
            supplier_record(),
        )


def test_retroactive_change_rejected(connection, batch_id):

    record = supplier_record()

    upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        CHANGE_DATE,
    )

    record["StandardLeadTimeDays"] = 14

    with pytest.raises(pyodbc.Error):

        upsert(
            connection,
            batch_id,
            "Supplier",
            record,
            BASELINE,
        )


def test_same_timestamp_type2_change_rejected(
    connection,
    batch_id,
):

    record = supplier_record()

    upsert(connection, batch_id, "Supplier", record)

    record["StandardLeadTimeDays"] = 14

    with pytest.raises(pyodbc.Error):

        upsert(
            connection,
            batch_id,
            "Supplier",
            record,
            BASELINE,
        )


def test_oversized_attribute_rejected(connection, batch_id):

    record = supplier_record()
    record["SupplierName"] = "X" * 201

    with pytest.raises(pyodbc.Error):

        upsert(connection, batch_id, "Supplier", record)


# =====================================================
# HISTORICAL INTEGRITY
# =====================================================

def test_dimension_history_validation(connection, batch_id):

    record = supplier_record()

    upsert(connection, batch_id, "Supplier", record)

    record["StandardLeadTimeDays"] = 14

    upsert(
        connection,
        batch_id,
        "Supplier",
        record,
        CHANGE_DATE,
    )

    rows = fetch_rows(
        connection,
        "EXEC etl.usp_ValidateDimensionHistory;",
    )

    assert len(rows) == 25

    assert all(
        row[2] == 0 and row[3] == "PASS"
        for row in rows
    )