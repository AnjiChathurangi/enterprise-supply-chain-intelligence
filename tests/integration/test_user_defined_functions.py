"""Integration tests for SQL Server user-defined functions."""

from datetime import date
from decimal import Decimal

import pytest

from src.database.connection import database_connection
from src.database.procedure_service import (
    ReportingProcedureService,
)


START = date(2023, 1, 1)
END = date(2025, 12, 31)

START_2025 = date(2025, 1, 1)

TOLERANCE = Decimal("0.0001")


EXPECTED_FUNCTIONS = {
    "fn_safe_percentage": "FN",
    "fn_reorder_quantity": "FN",
    "fn_delivery_status": "FN",
    "fn_procurement_performance": "IF",
    "fn_production_performance": "IF",
}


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


def scalar(connection, query, parameters=()):

    rows = fetch_rows(
        connection,
        query,
        parameters,
    )

    return next(iter(rows[0].values()))


def assert_close(actual, expected):

    assert abs(
        Decimal(str(actual))
        - Decimal(str(expected))
    ) <= TOLERANCE


@pytest.fixture(scope="module")
def procurement_results(connection):

    return fetch_rows(
        connection,
        """
        SELECT *

        FROM reporting.fn_procurement_performance(
            ?, ?, NULL
        );
        """,
        (START, END),
    )


@pytest.fixture(scope="module")
def production_results(connection):

    return fetch_rows(
        connection,
        """
        SELECT *

        FROM reporting.fn_production_performance(
            ?, ?, NULL, NULL
        );
        """,
        (START, END),
    )


def test_function_registry(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            o.name AS function_name,
            o.type AS function_type

        FROM sys.objects AS o

        INNER JOIN sys.schemas AS s
            ON o.schema_id = s.schema_id

        WHERE s.name = 'reporting'
          AND o.type IN ('FN', 'IF', 'TF');
        """,
    )

    actual = {
        row["function_name"]:
            row["function_type"].strip()

        for row in rows
    }

    for name, function_type in EXPECTED_FUNCTIONS.items():

        assert actual[name] == function_type


@pytest.mark.parametrize(
    "numerator,denominator,expected",
    [
        (850, 1000, Decimal("85")),
        (0, 1000, Decimal("0")),
        (100, 0, None),
        (-50, 1000, Decimal("-5")),
        (None, 1000, None),
        (100, None, None),
        (1, 3, Decimal("33.333333")),
        (150, 100, Decimal("150")),
    ],
)
def test_safe_percentage(
    connection,
    numerator,
    denominator,
    expected,
):

    actual = scalar(
        connection,
        """
        SELECT reporting.fn_safe_percentage(
            ?, ?
        );
        """,
        (numerator, denominator),
    )

    assert actual == expected


@pytest.mark.parametrize(
    "position,rop,target,moq,expected",
    [
        (500, 600, 1200, 250, 700),
        (800, 600, 1200, 250, 0),
        (550, 600, 700, 250, 250),
        (600, 600, 1200, 250, 600),
        (0, 600, 1200, 250, 1200),
        (-1, 600, 1200, 250, None),
        (500, -1, 1200, 250, None),
        (500, 600, 400, 250, None),
        (500, 600, 1200, -1, None),
        (None, 600, 1200, 250, None),
    ],
)
def test_reorder_quantity(
    connection,
    position,
    rop,
    target,
    moq,
    expected,
):

    actual = scalar(
        connection,
        """
        SELECT reporting.fn_reorder_quantity(
            ?, ?, ?, ?
        );
        """,
        (position, rop, target, moq),
    )

    assert actual == expected


@pytest.mark.parametrize(
    "expected_date,actual_date,as_of,expected",
    [
        (
            date(2025, 12, 20),
            date(2025, 12, 18),
            END,
            "On Time",
        ),
        (
            date(2025, 12, 20),
            date(2025, 12, 20),
            END,
            "On Time",
        ),
        (
            date(2025, 12, 20),
            date(2025, 12, 24),
            END,
            "Late",
        ),
        (
            date(2025, 12, 20),
            None,
            END,
            "Overdue",
        ),
        (
            date(2026, 1, 5),
            None,
            END,
            "Pending",
        ),
        (
            END,
            None,
            END,
            "Pending",
        ),
        (
            None,
            None,
            END,
            None,
        ),
        (
            END,
            None,
            None,
            None,
        ),
        (
            END,
            date(2026, 1, 5),
            END,
            None,
        ),
    ],
)
def test_delivery_status(
    connection,
    expected_date,
    actual_date,
    as_of,
    expected,
):

    actual = scalar(
        connection,
        """
        SELECT reporting.fn_delivery_status(
            ?, ?, ?
        );
        """,
        (expected_date, actual_date, as_of),
    )

    assert actual == expected


def test_inventory_recommendation_reconciliation(
    connection,
):

    row = fetch_rows(
        connection,
        """
        SELECT
            COUNT(*) AS positions,

            SUM(
                CASE

                    WHEN reporting.fn_reorder_quantity(
                        inventory_position,
                        reorder_point,
                        target_stock,
                        minimum_order_quantity
                    ) = recommended_order_quantity

                    THEN 0
                    ELSE 1

                END
            ) AS mismatches

        FROM reporting.vw_inventory_replenishment;
        """,
    )[0]

    assert row["positions"] == 225

    assert row["mismatches"] == 0


def test_delivery_classification_reconciliation(
    connection,
):

    rows = fetch_rows(
        connection,
        """
        SELECT

            reporting.fn_delivery_status(
                expected_delivery_date,
                actual_delivery_date,
                '20251231'
            ) AS delivery_status,

            COUNT_BIG(*) AS deliveries

        FROM procurement.inbound_deliveries

        GROUP BY
            reporting.fn_delivery_status(
                expected_delivery_date,
                actual_delivery_date,
                '20251231'
            );
        """,
    )

    actual = {
        row["delivery_status"]: row["deliveries"]

        for row in rows
    }

    assert sum(actual.values()) == 11211

    assert None not in actual

    expected_on_time = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)

        FROM procurement.inbound_deliveries

        WHERE actual_delivery_date
              <= expected_delivery_date;
        """,
    )

    assert actual.get("On Time", 0) == expected_on_time


def test_procurement_grain(procurement_results):

    supplier_ids = [
        row["supplier_id"]

        for row in procurement_results
    ]

    assert len(supplier_ids) == 40

    assert len(set(supplier_ids)) == 40


def test_procurement_value_reconciliation(
    connection,
    procurement_results,
):

    expected = scalar(
        connection,
        """
        SELECT SUM(order_amount_lkr)

        FROM procurement.purchase_orders;
        """,
    )

    actual = sum(
        row["procurement_value_lkr"]

        for row in procurement_results
    )

    assert actual == expected

    assert sum(
        row["purchase_orders"]

        for row in procurement_results

    ) == 9519


def test_procurement_delivery_rates(
    procurement_results,
):

    for row in procurement_results:

        completed = row["completed_deliveries"]

        if completed == 0:

            assert row["on_time_delivery_pct"] is None

        else:

            assert_close(
                row["on_time_delivery_pct"],

                Decimal(row["on_time_deliveries"])
                * 100
                / Decimal(completed),
            )


def test_procurement_supplier_filter(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT *

        FROM reporting.fn_procurement_performance(
            ?, ?, ?
        );
        """,
        (START, END, "SUP001"),
    )

    assert len(rows) == 1

    assert rows[0]["supplier_id"] == "SUP001"


def test_procurement_date_filter(connection):

    actual = scalar(
        connection,
        """
        SELECT SUM(procurement_value_lkr)

        FROM reporting.fn_procurement_performance(
            ?, ?, NULL
        );
        """,
        (START_2025, END),
    )

    expected = scalar(
        connection,
        """
        SELECT SUM(order_amount_lkr)

        FROM procurement.purchase_orders

        WHERE order_date BETWEEN ? AND ?;
        """,
        (START_2025, END),
    )

    assert actual == expected


def test_procurement_procedure_consistency(
    procurement_results,
):

    service = ReportingProcedureService()

    procedure_rows = {

        row["supplier_id"]: row

        for row in service.supplier_performance()
            .to_dict("records")
    }

    for row in procurement_results:

        expected = procedure_rows[row["supplier_id"]]

        for column in (
            "purchase_orders",
            "procurement_value_lkr",
            "completed_deliveries",
            "on_time_deliveries",
        ):

            assert row[column] == expected[column]

        if row["on_time_delivery_pct"] is None:

            assert expected["on_time_delivery_pct"] is None

        else:

            assert_close(
                row["on_time_delivery_pct"],
                expected["on_time_delivery_pct"],
            )


def test_production_grain(production_results):

    line_ids = [
        row["line_id"]

        for row in production_results
    ]

    assert len(line_ids) == 15

    assert len(set(line_ids)) == 15

    assert len({
        row["factory_id"]

        for row in production_results

    }) == 3


def test_production_quantity_reconciliation(
    production_results,
):

    expected = {
        "production_orders": 11745,
        "planned_quantity": 5937216,
        "produced_quantity": 4256818,
        "accepted_quantity": 4107813,
        "rejected_quantity": 149005,
    }

    for column, value in expected.items():

        assert sum(
            row[column]

            for row in production_results

        ) == value


def test_production_cost_reconciliation(
    connection,
    production_results,
):

    expected = scalar(
        connection,
        """
        SELECT SUM(total_production_cost_lkr)

        FROM production.production_orders;
        """,
    )

    assert sum(
        row["total_production_cost_lkr"]

        for row in production_results

    ) == expected


def test_production_oee_reconciliation(
    production_results,
):
    """Validate the standardized enterprise OEE formula."""

    for row in production_results:

        assert 0 <= row["oee_pct"] <= 100

        expected = (
            Decimal(str(row["ideal_production_minutes"]))
            / Decimal(str(row["planned_minutes"]))
            * Decimal(str(row["accepted_quantity"]))
            / Decimal(str(row["produced_quantity"]))
            * Decimal("100")
        )

        assert_close(
            row["oee_pct"],
            expected,
        )

        component_oee = (
            Decimal(str(row["availability_pct"]))
            * Decimal(str(row["performance_pct"]))
            * Decimal(str(row["quality_pct"]))
            / Decimal("10000")
        )

        assert_close(
            row["oee_pct"],
            component_oee,
        )


def test_production_factory_filter(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT *

        FROM reporting.fn_production_performance(
            ?, ?, ?, NULL
        );
        """,
        (START_2025, END, "FAC001"),
    )

    assert len(rows) == 6

    assert {
        row["factory_id"]

        for row in rows

    } == {"FAC001"}


def test_production_line_filter(
    connection,
    production_results,
):

    line = production_results[0]

    rows = fetch_rows(
        connection,
        """
        SELECT *

        FROM reporting.fn_production_performance(
            ?, ?, ?, ?
        );
        """,
        (
            START,
            END,
            line["factory_id"],
            line["line_id"],
        ),
    )

    assert len(rows) == 1

    assert rows[0]["line_id"] == line["line_id"]


def test_production_date_filter(connection):

    actual = scalar(
        connection,
        """
        SELECT SUM(accepted_quantity)

        FROM reporting.fn_production_performance(
            ?, ?, NULL, NULL
        );
        """,
        (START_2025, END),
    )

    expected = scalar(
        connection,
        """
        SELECT SUM(accepted_quantity)

        FROM production.production_orders

        WHERE production_date BETWEEN ? AND ?;
        """,
        (START_2025, END),
    )

    assert actual == expected == 1404514


def test_production_procedure_consistency(
    production_results,
):

    service = ReportingProcedureService()

    procedure_rows = {

        row["line_id"]: row

        for row in service.production_performance()
            .to_dict("records")
    }

    for row in production_results:

        expected = procedure_rows[row["line_id"]]

        for column in (
            "production_orders",
            "accepted_quantity",
            "total_production_cost_lkr",
        ):

            assert row[column] == expected[column]

        assert_close(
            row["oee_pct"],
            expected["oee_pct"],
        )


@pytest.mark.parametrize(
    "function_call",
    [
        """
        reporting.fn_procurement_performance(
            '20251231', '20250101', NULL
        )
        """,
        """
        reporting.fn_production_performance(
            '20251231', '20250101', NULL, NULL
        )
        """,
        """
        reporting.fn_procurement_performance(
            '20230101', '20251231', 'INVALID'
        )
        """,
        """
        reporting.fn_production_performance(
            '20230101', '20251231', 'INVALID', NULL
        )
        """,
    ],
)
def test_invalid_tvf_filters(
    connection,
    function_call,
):

    count = scalar(
        connection,
        f"""
        SELECT COUNT(*)

        FROM {function_call};
        """,
    )

    assert count == 0


def test_cross_apply_production(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            f.factory_id,
            p.line_id,
            p.accepted_quantity

        FROM master.factories AS f

        CROSS APPLY reporting.fn_production_performance(
            '20250101',
            '20251231',
            f.factory_id,
            NULL
        ) AS p;
        """,
    )

    assert len(rows) == 15

    assert len({
        row["line_id"]

        for row in rows

    }) == 15

    assert sum(
        row["accepted_quantity"]

        for row in rows

    ) == 1404514