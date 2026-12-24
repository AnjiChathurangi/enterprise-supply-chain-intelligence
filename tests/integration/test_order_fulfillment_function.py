"""Integration tests for historical order fulfillment."""

from datetime import date
from decimal import Decimal

import pytest

from src.database.connection import database_connection


FUNCTION_QUERY = """
SELECT *
FROM reporting.fn_order_fulfillment(?, ?, ?, ?)
"""


@pytest.fixture(scope="module")
def connection():

    with database_connection() as conn:
        yield conn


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


def get_fulfillment(
    connection,
    start_date="2023-01-01",
    end_date="2025-12-31",
    as_of_date="2025-12-31",
    customer_id=None,
):

    return fetch_rows(
        connection,
        FUNCTION_QUERY,
        (
            start_date,
            end_date,
            as_of_date,
            customer_id,
        ),
    )


@pytest.fixture(scope="module")
def full_results(connection):

    return get_fulfillment(connection)


@pytest.fixture(scope="module")
def historical_results(connection):

    return get_fulfillment(
        connection,
        start_date="2025-01-01",
        end_date="2025-03-31",
        as_of_date="2025-03-31",
    )


# =============================================
# Database structure and grain
# =============================================

def test_function_exists(connection):

    result = fetch_rows(
        connection,
        """
        SELECT OBJECT_ID(
            'reporting.fn_order_fulfillment',
            'IF'
        ) AS object_id
        """,
    )

    assert result[0]["object_id"] is not None


def test_one_shipment_per_outbound_delivery(connection):

    result = fetch_rows(
        connection,
        """
        SELECT obd.obd_id

        FROM logistics.outbound_deliveries AS obd

        LEFT JOIN logistics.shipments AS sh
            ON obd.obd_id = sh.obd_id

        GROUP BY obd.obd_id

        HAVING COUNT(sh.shipment_id) <> 1
        """,
    )

    assert result == []


def test_order_grain(full_results):

    order_ids = [
        row["so_id"]
        for row in full_results
    ]

    assert len(order_ids) == len(set(order_ids))

    assert len(order_ids) == 17038


# =============================================
# Enterprise baseline reconciliation
# =============================================

@pytest.mark.parametrize(
    "column,expected",
    [
        ("ordered_quantity", 4957466),
        ("dispatched_quantity", 4119900),
        ("delivered_quantity", 4061610),
        ("outstanding_quantity", 837566),
        ("undelivered_quantity", 895856),
        ("in_transit_quantity", 58290),
    ],
)
def test_enterprise_quantity_totals(
    full_results,
    column,
    expected,
):

    assert sum(
        row[column]
        for row in full_results
    ) == expected


def test_enterprise_order_value(full_results):

    total = sum(
        row["order_value_lkr"]
        for row in full_results
    )

    assert total == Decimal("20109981775.91")


# =============================================
# Quantity integrity
# =============================================

def test_quantity_hierarchy(full_results):

    for row in full_results:

        assert (
            0
            <= row["on_time_delivered_quantity"]
            <= row["delivered_quantity"]
            <= row["dispatched_quantity"]
            <= row["ordered_quantity"]
        )


def test_outstanding_quantity(full_results):

    for row in full_results:

        assert row["outstanding_quantity"] == (

            row["ordered_quantity"]

            - row["dispatched_quantity"]

        )


def test_undelivered_quantity(full_results):

    for row in full_results:

        assert row["undelivered_quantity"] == (

            row["ordered_quantity"]

            - row["delivered_quantity"]

        )


def test_in_transit_quantity(full_results):

    for row in full_results:

        assert row["in_transit_quantity"] == (

            row["dispatched_quantity"]

            - row["delivered_quantity"]

        )


def test_undelivered_quantity_reconciliation(
    full_results,
):

    for row in full_results:

        assert row["undelivered_quantity"] == (

            row["outstanding_quantity"]

            + row["in_transit_quantity"]

        )


# =============================================
# OTIF reconciliation
# =============================================

def test_otif_eligible_count(full_results):

    assert sum(
        row["otif_eligible"]
        for row in full_results
    ) == 16460


def test_otif_passed_count(full_results):

    assert sum(
        row["otif_pass"] == 1
        for row in full_results
    ) == 3616


def test_otif_failed_count(full_results):

    assert sum(
        row["otif_pass"] == 0
        for row in full_results
    ) == 12844


def test_not_due_orders(full_results):

    assert sum(
        row["otif_pass"] is None
        for row in full_results
    ) == 578


def test_otif_business_rule(full_results):

    for row in full_results:

        if not row["otif_eligible"]:

            assert row["otif_pass"] is None

        else:

            expected = (
                row["on_time_delivered_quantity"]
                >= row["ordered_quantity"]
            )

            assert row["otif_pass"] == expected


def test_otif_percentage(full_results):

    eligible = sum(
        row["otif_eligible"]
        for row in full_results
    )

    passed = sum(
        row["otif_pass"] == 1
        for row in full_results
    )

    assert round(
        passed / eligible * 100,
        2,
    ) == 21.97


# =============================================
# Historical reporting
# =============================================

def test_historical_date_boundaries(
    historical_results,
):

    assert historical_results

    for row in historical_results:

        assert (
            date(2025, 1, 1)
            <= row["order_date"]
            <= date(2025, 3, 31)
        )

        assert row["as_of_date"] == date(
            2025, 3, 31
        )


def test_historical_dispatch_reconciliation(
    connection,
    historical_results,
):

    expected = fetch_rows(
        connection,
        """
        SELECT
            so.so_id,

            SUM(
                CAST(odi.dispatched_quantity AS BIGINT)
            ) AS quantity

        FROM sales.sales_orders AS so

        INNER JOIN logistics.outbound_deliveries AS obd
            ON so.so_id = obd.so_id

        INNER JOIN logistics.outbound_delivery_items AS odi
            ON obd.obd_id = odi.obd_id

        WHERE so.order_date BETWEEN
              '20250101' AND '20250331'

          AND obd.dispatch_date <= '20250331'

        GROUP BY so.so_id
        """,
    )

    expected_map = {
        row["so_id"]: row["quantity"]
        for row in expected
    }

    for row in historical_results:

        assert row["dispatched_quantity"] == (
            expected_map.get(row["so_id"], 0)
        )


def test_historical_delivery_reconciliation(
    connection,
    historical_results,
):

    expected = fetch_rows(
        connection,
        """
        SELECT
            so.so_id,

            SUM(
                CAST(odi.dispatched_quantity AS BIGINT)
            ) AS quantity

        FROM sales.sales_orders AS so

        INNER JOIN logistics.outbound_deliveries AS obd
            ON so.so_id = obd.so_id

        INNER JOIN logistics.outbound_delivery_items AS odi
            ON obd.obd_id = odi.obd_id

        INNER JOIN logistics.shipments AS sh
            ON obd.obd_id = sh.obd_id

        WHERE so.order_date BETWEEN
              '20250101' AND '20250331'

          AND obd.dispatch_date <= '20250331'

          AND sh.actual_arrival_date <= '20250331'

        GROUP BY so.so_id
        """,
    )

    expected_map = {
        row["so_id"]: row["quantity"]
        for row in expected
    }

    for row in historical_results:

        assert row["delivered_quantity"] == (
            expected_map.get(row["so_id"], 0)
        )


def test_historical_fulfillment_progression(
    connection,
    historical_results,
):

    later = get_fulfillment(
        connection,
        start_date="2025-01-01",
        end_date="2025-03-31",
        as_of_date="2025-12-31",
    )

    later_map = {
        row["so_id"]: row
        for row in later
    }

    assert len(later_map) == len(
        historical_results
    )

    for earlier in historical_results:

        current = later_map[earlier["so_id"]]

        assert (
            current["ordered_quantity"]
            == earlier["ordered_quantity"]
        )

        assert (
            current["dispatched_quantity"]
            >= earlier["dispatched_quantity"]
        )

        assert (
            current["delivered_quantity"]
            >= earlier["delivered_quantity"]
        )


def test_historical_otif_outcome_stability(
    connection,
    historical_results,
):

    later = get_fulfillment(
        connection,
        start_date="2025-01-01",
        end_date="2025-03-31",
        as_of_date="2025-12-31",
    )

    later_map = {
        row["so_id"]: row
        for row in later
    }

    for earlier in historical_results:

        if earlier["otif_eligible"]:

            assert (
                later_map[earlier["so_id"]]["otif_pass"]
                == earlier["otif_pass"]
            )


# =============================================
# Customer and date filtering
# =============================================

def test_customer_filter(connection):

    result = get_fulfillment(
        connection,
        customer_id="CUS001",
    )

    assert result

    assert all(
        row["customer_id"] == "CUS001"
        for row in result
    )


def test_unknown_customer(connection):

    assert get_fulfillment(
        connection,
        customer_id="INVALID_CUSTOMER",
    ) == []


@pytest.mark.parametrize(
    "start_date,end_date,as_of_date",
    [
        ("2025-12-31", "2025-01-01", "2025-12-31"),
        ("2025-01-01", "2025-12-31", "2025-06-30"),
        (None, "2025-12-31", "2025-12-31"),
        ("2025-01-01", None, "2025-12-31"),
        ("2025-01-01", "2025-12-31", None),
    ],
)
def test_invalid_date_parameters(
    connection,
    start_date,
    end_date,
    as_of_date,
):

    assert get_fulfillment(
        connection,
        start_date=start_date,
        end_date=end_date,
        as_of_date=as_of_date,
    ) == []


# =============================================
# Reporting KPI validation
# =============================================

def test_fulfillment_percentages(full_results):

    tolerance = Decimal("0.000001")

    for row in full_results:

        ordered = Decimal(
            row["ordered_quantity"]
        )

        if ordered == 0:

            assert (
                row["dispatch_fulfillment_pct"]
                is None
            )

            assert (
                row["delivery_fulfillment_pct"]
                is None
            )

            continue

        expected_dispatch = (

            Decimal(row["dispatched_quantity"])

            / ordered * 100

        )

        expected_delivery = (

            Decimal(row["delivered_quantity"])

            / ordered * 100

        )

        assert abs(

            row["dispatch_fulfillment_pct"]

            - expected_dispatch

        ) <= tolerance

        assert abs(

            row["delivery_fulfillment_pct"]

            - expected_delivery

        ) <= tolerance


def test_overdue_quantity_rule(full_results):

    for row in full_results:

        expected = (

            row["undelivered_quantity"]

            if row["requested_delivery_date"]
               < row["as_of_date"]

            else 0

        )

        assert row["overdue_quantity"] == expected


def test_fulfillment_status(full_results):

    for row in full_results:

        if (
            row["delivered_quantity"]
            >= row["ordered_quantity"]
        ):

            expected = "Delivered"

        elif (
            row["requested_delivery_date"]
            < row["as_of_date"]
        ):

            expected = "Overdue"

        elif (
            row["dispatched_quantity"]
            >= row["ordered_quantity"]
        ):

            expected = "In Transit"

        elif row["dispatched_quantity"] > 0:

            expected = "Partially Dispatched"

        else:

            expected = "Pending"

        assert row["fulfillment_status"] == expected