"""Integration tests for advanced operational SQL analytics."""

import re

import pytest

from src.config.settings import PROJECT_ROOT
from src.database.connection import database_connection


SQL_DIR = PROJECT_ROOT / "sql" / "advanced"


QUERY_FILES = {
    "01_joins_subqueries.sql": 11,
    "02_set_operations.sql": 5,
}


def load_queries():

    queries = {}

    for filename, expected_count in QUERY_FILES.items():

        script = (SQL_DIR / filename).read_text(
            encoding="utf-8-sig"
        )

        batches = re.split(
            r"(?im)^\s*GO\s*$",
            script,
        )

        file_queries = {}

        for batch in batches:

            match = re.search(
                r"--\s*(Q\d{2}):",
                batch,
            )

            if match:

                query_id = match.group(1)

                if query_id in queries or query_id in file_queries:

                    raise ValueError(
                        f"Duplicate query ID: {query_id}"
                    )

                file_queries[query_id] = batch.strip()

        if len(file_queries) != expected_count:

            raise ValueError(
                f"{filename}: expected {expected_count} "
                f"queries, found {len(file_queries)}"
            )

        queries.update(file_queries)

    return queries


@pytest.fixture(scope="module")
def connection():

    with database_connection() as conn:
        yield conn


def fetch_rows(connection, query):

    cursor = connection.cursor()

    try:

        cursor.execute(query)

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


@pytest.fixture(scope="module")
def query_results(connection):

    queries = load_queries()

    return {
        query_id: fetch_rows(connection, query)
        for query_id, query in queries.items()
    }


def get_column_values(rows, column):

    return {
        row[column]
        for row in rows
    }


def assert_unique(rows, *columns):

    keys = [
        tuple(row[column] for column in columns)
        for row in rows
    ]

    assert len(keys) == len(set(keys))


def test_query_registry():

    queries = load_queries()

    expected = {
        f"Q{number:02d}"
        for number in range(1, 17)
    }

    assert set(queries) == expected


@pytest.mark.parametrize(
    "query_id",
    [f"Q{number:02d}" for number in range(1, 17)],
)
def test_query_execution(query_results, query_id):

    assert isinstance(
        query_results[query_id],
        list,
    )


def test_alternative_supplier_savings(query_results):

    rows = query_results["Q01"]

    assert_unique(
        rows,
        "material_id",
        "preferred_supplier_id",
        "alternative_supplier_id",
    )

    for row in rows:

        assert (
            row["preferred_supplier_id"]
            != row["alternative_supplier_id"]
        )

        assert (
            row["alternative_unit_price_lkr"]
            < row["preferred_unit_price_lkr"]
        )

        assert row["potential_saving_per_unit_lkr"] > 0


def test_single_source_materials(
    connection,
    query_results,
):

    relationships = fetch_rows(
        connection,
        """
        SELECT
            sm.material_id,
            sm.supplier_id,
            sm.is_preferred_supplier

        FROM master.supplier_materials AS sm

        INNER JOIN master.suppliers AS s
            ON sm.supplier_id = s.supplier_id

        WHERE sm.supplier_material_status = 'Active'
          AND s.supplier_status = 'Active';
        """,
    )

    suppliers_by_material = {}
    preferred_materials = set()

    for row in relationships:

        material = row["material_id"]

        suppliers_by_material.setdefault(
            material,
            set(),
        ).add(row["supplier_id"])

        if row["is_preferred_supplier"]:

            preferred_materials.add(material)

    expected = {
        material
        for material in preferred_materials
        if len(suppliers_by_material[material]) == 1
    }

    actual = get_column_values(
        query_results["Q02"],
        "material_id",
    )

    assert actual == expected


def test_supplier_price_premium(query_results):

    for row in query_results["Q03"]:

        assert (
            row["unit_price_lkr"]
            > row["peer_average_price_lkr"]
        )

        assert row["price_difference_lkr"] > 0


def test_high_value_purchase_orders(
    connection,
    query_results,
):

    rows = fetch_rows(
        connection,
        """
        SELECT AVG(order_amount_lkr) AS average_value
        FROM procurement.purchase_orders
        WHERE order_date >= '2025-01-01'
          AND order_date < '2026-01-01';
        """,
    )

    average = rows[0]["average_value"]

    for row in query_results["Q04"]:

        assert row["order_amount_lkr"] > average


def test_materials_without_consumption(
    connection,
    query_results,
):

    materials = fetch_rows(
        connection,
        """
        SELECT material_id
        FROM master.materials
        WHERE material_status = 'Active';
        """,
    )

    consumed = fetch_rows(
        connection,
        """
        SELECT DISTINCT material_id
        FROM production.material_consumption
        WHERE consumption_date >= '2025-01-01'
          AND consumption_date < '2026-01-01';
        """,
    )

    expected = (
        get_column_values(materials, "material_id")
        - get_column_values(consumed, "material_id")
    )

    actual = get_column_values(
        query_results["Q05"],
        "material_id",
    )

    assert actual == expected


def test_export_customer_uniqueness(query_results):

    assert_unique(
        query_results["Q06"],
        "customer_id",
    )


def test_above_average_production_cost(query_results):

    rows = query_results["Q07"]

    assert_unique(
        rows,
        "production_order_id",
    )

    for row in rows:

        assert row["accepted_quantity"] > 0

        assert (
            row["actual_unit_cost_lkr"]
            > row["average_unit_cost_lkr"]
        )


def test_highest_customer_order(
    connection,
    query_results,
):

    expected_rows = fetch_rows(
        connection,
        """
        SELECT
            customer_id,
            MAX(order_amount_lkr) AS maximum_value
        FROM sales.sales_orders
        GROUP BY customer_id;
        """,
    )

    expected = {
        row["customer_id"]: row["maximum_value"]
        for row in expected_rows
    }

    rows = query_results["Q08"]

    assert_unique(rows, "customer_id")

    actual = {
        row["customer_id"]: row["order_amount_lkr"]
        for row in rows
    }

    assert actual == expected


def test_latest_inventory_movement(
    connection,
    query_results,
):

    expected_rows = fetch_rows(
        connection,
        """
        SELECT
            warehouse_id,
            item_type,
            item_id,
            MAX(movement_date) AS latest_date

        FROM inventory.inventory_movements

        WHERE movement_date <= '2025-12-31'

        GROUP BY
            warehouse_id,
            item_type,
            item_id;
        """,
    )

    expected = {
        (
            row["warehouse_id"],
            row["item_type"],
            row["item_id"],
        ): row["latest_date"]

        for row in expected_rows
    }

    rows = query_results["Q09"]

    assert len(rows) == 405

    assert_unique(
        rows,
        "warehouse_id",
        "item_type",
        "item_id",
    )

    for row in rows:

        key = (
            row["warehouse_id"],
            row["item_type"],
            row["item_id"],
        )

        assert row["movement_date"] == expected.get(key)


def test_latest_shipment_order_coverage(
    connection,
    query_results,
):

    rows = query_results["Q10"]

    assert len(rows) == 17038

    assert_unique(rows, "so_id")

    expected_rows = fetch_rows(
        connection,
        """
        SELECT
            obd.so_id,
            MAX(sh.shipment_date) AS latest_date

        FROM logistics.outbound_deliveries AS obd

        INNER JOIN logistics.shipments AS sh
            ON obd.obd_id = sh.obd_id

        GROUP BY obd.so_id;
        """,
    )

    expected = {
        row["so_id"]: row["latest_date"]
        for row in expected_rows
    }

    for row in rows:

        assert (
            row["shipment_date"]
            == expected.get(row["so_id"])
        )


def test_orders_without_deliveries(
    connection,
    query_results,
):

    orders = fetch_rows(
        connection,
        """
        SELECT so_id
        FROM sales.sales_orders;
        """,
    )

    deliveries = fetch_rows(
        connection,
        """
        SELECT DISTINCT so_id
        FROM logistics.outbound_deliveries;
        """,
    )

    expected = (
        get_column_values(orders, "so_id")
        - get_column_values(deliveries, "so_id")
    )

    actual = get_column_values(
        query_results["Q11"],
        "so_id",
    )

    assert actual == expected


@pytest.fixture(scope="module")
def annual_customer_sets(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT DISTINCT
            YEAR(order_date) AS order_year,
            customer_id

        FROM sales.sales_orders

        WHERE order_date >= '2024-01-01'
          AND order_date < '2026-01-01';
        """,
    )

    customers_2024 = {
        row["customer_id"]
        for row in rows
        if row["order_year"] == 2024
    }

    customers_2025 = {
        row["customer_id"]
        for row in rows
        if row["order_year"] == 2025
    }

    return customers_2024, customers_2025


@pytest.mark.parametrize(
    "query_id,operation",
    [
        ("Q12", "union"),
        ("Q14", "intersection"),
        ("Q15", "difference"),
    ],
)
def test_customer_set_operations(
    query_results,
    annual_customer_sets,
    query_id,
    operation,
):

    customers_2024, customers_2025 = annual_customer_sets

    operations = {
        "union": customers_2024 | customers_2025,
        "intersection": customers_2024 & customers_2025,
        "difference": customers_2024 - customers_2025,
    }

    rows = query_results[query_id]

    assert_unique(rows, "customer_id")

    actual = get_column_values(
        rows,
        "customer_id",
    )

    assert actual == operations[operation]


def test_operational_event_timeline(query_results):

    rows = query_results["Q13"]

    assert len(rows) == 100

    assert_unique(
        rows,
        "event_type",
        "reference_id",
    )

    dates = [
        row["event_date"]
        for row in rows
    ]

    assert dates == sorted(
        dates,
        reverse=True,
    )


def test_operational_event_source_count(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            (
                SELECT COUNT_BIG(*)
                FROM procurement.purchase_orders
            )
            +
            (
                SELECT COUNT_BIG(*)
                FROM production.production_orders
            )
            +
            (
                SELECT COUNT_BIG(*)
                FROM sales.sales_orders
            )
            +
            (
                SELECT COUNT_BIG(*)
                FROM logistics.shipments
            )
            AS total_events;
        """,
    )

    assert rows[0]["total_events"] == 61766


def test_shared_materials(
    connection,
    query_results,
):

    rows = fetch_rows(
        connection,
        """
        SELECT DISTINCT
            p.product_category,
            bom.material_id

        FROM master.bill_of_materials AS bom

        INNER JOIN master.products AS p
            ON bom.product_id = p.product_id

        WHERE bom.bom_status = 'Active'
          AND p.product_category IN (
              'T-Shirts',
              'Polo Shirts'
          );
        """,
    )

    tshirt_materials = {
        row["material_id"]
        for row in rows
        if row["product_category"] == "T-Shirts"
    }

    polo_materials = {
        row["material_id"]
        for row in rows
        if row["product_category"] == "Polo Shirts"
    }

    expected = tshirt_materials & polo_materials

    actual = get_column_values(
        query_results["Q16"],
        "material_id",
    )

    assert actual == expected