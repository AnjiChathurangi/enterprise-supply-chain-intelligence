"""Integration tests for operational SQL reporting views."""

from decimal import Decimal

import pytest

from src.database.connection import database_connection


EXPECTED_VIEWS = {
    "vw_purchase_order_details",
    "vw_supplier_performance",
    "vw_open_purchase_orders",
    "vw_inventory_position",
    "vw_inventory_replenishment",
    "vw_production_details",
    "vw_factory_performance",
    "vw_quality_performance",
    "vw_defect_pareto",
    "vw_sales_invoice_details",
    "vw_customer_performance",
    "vw_product_demand",
    "vw_order_fulfillment",
    "vw_shipment_performance",
    "vw_budget_variance",
    "vw_monthly_financials",
}


@pytest.fixture(scope="module")
def connection():

    with database_connection() as conn:
        yield conn


def fetch_rows(connection, query):

    cursor = connection.cursor()

    try:

        cursor.execute(query)

        return [
            tuple(row)
            for row in cursor.fetchall()
        ]

    finally:
        cursor.close()


def scalar(connection, query):

    return fetch_rows(
        connection,
        query,
    )[0][0]


def test_reporting_view_registry(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT v.name
        FROM sys.views AS v
        INNER JOIN sys.schemas AS s
            ON v.schema_id = s.schema_id
        WHERE s.name = 'reporting';
        """,
    )

    actual_views = {
        row[0]
        for row in rows
    }

    assert actual_views == EXPECTED_VIEWS


@pytest.mark.parametrize(
    "view_name",
    sorted(EXPECTED_VIEWS),
)
def test_view_is_queryable(connection, view_name):

    count = scalar(
        connection,
        f"""
        SELECT COUNT_BIG(*)
        FROM reporting.[{view_name}];
        """,
    )

    assert count >= 0


@pytest.mark.parametrize(
    "view_name,expected_rows",
    [
        ("vw_purchase_order_details", 9519),
        ("vw_supplier_performance", 40),
        ("vw_inventory_position", 405),
        ("vw_inventory_replenishment", 225),
        ("vw_production_details", 11745),
        ("vw_factory_performance", 3),
        ("vw_sales_invoice_details", 23464),
        ("vw_customer_performance", 100),
        ("vw_product_demand", 60),
        ("vw_order_fulfillment", 17038),
        ("vw_shipment_performance", 4),
        ("vw_budget_variance", 1296),
        ("vw_monthly_financials", 36),
    ],
)
def test_view_record_count(
    connection,
    view_name,
    expected_rows,
):

    actual = scalar(
        connection,
        f"""
        SELECT COUNT_BIG(*)
        FROM reporting.[{view_name}];
        """,
    )

    assert actual == expected_rows


@pytest.mark.parametrize(
    "view_name,key_columns",
    [
        (
            "vw_purchase_order_details",
            "po_item_id",
        ),
        (
            "vw_supplier_performance",
            "supplier_id",
        ),
        (
            "vw_open_purchase_orders",
            "po_item_id",
        ),
        (
            "vw_inventory_position",
            "warehouse_id, item_type, item_id",
        ),
        (
            "vw_inventory_replenishment",
            "policy_id",
        ),
        (
            "vw_production_details",
            "production_order_id",
        ),
        (
            "vw_factory_performance",
            "factory_id",
        ),
        (
            "vw_quality_performance",
            "factory_id, inspection_type, unit_of_measure",
        ),
        (
            "vw_defect_pareto",
            "inspection_type, unit_of_measure, defect_category",
        ),
        (
            "vw_sales_invoice_details",
            "invoice_id",
        ),
        (
            "vw_customer_performance",
            "customer_id",
        ),
        (
            "vw_product_demand",
            "product_id",
        ),
        (
            "vw_order_fulfillment",
            "so_id",
        ),
        (
            "vw_shipment_performance",
            "transport_mode",
        ),
        (
            "vw_budget_variance",
            "budget_id",
        ),
        (
            "vw_monthly_financials",
            "month_start",
        ),
    ],
)
def test_view_grain(
    connection,
    view_name,
    key_columns,
):

    duplicates = scalar(
        connection,
        f"""
        SELECT COUNT_BIG(*)
        FROM (
            SELECT {key_columns}
            FROM reporting.[{view_name}]
            GROUP BY {key_columns}
            HAVING COUNT_BIG(*) > 1
        ) AS duplicates;
        """,
    )

    assert duplicates == 0


@pytest.mark.parametrize(
    "view_name,view_column,source_table,source_column",
    [
        (
            "vw_purchase_order_details",
            "line_amount_lkr",
            "procurement.purchase_order_items",
            "line_amount_lkr",
        ),
        (
            "vw_supplier_performance",
            "procurement_value_lkr",
            "procurement.purchase_order_items",
            "line_amount_lkr",
        ),
        (
            "vw_production_details",
            "total_production_cost_lkr",
            "production.production_orders",
            "total_production_cost_lkr",
        ),
        (
            "vw_factory_performance",
            "accepted_quantity",
            "production.production_orders",
            "accepted_quantity",
        ),
        (
            "vw_sales_invoice_details",
            "revenue_lkr",
            "sales.sales_invoices",
            "revenue_lkr",
        ),
        (
            "vw_customer_performance",
            "gross_profit_lkr",
            "sales.sales_invoices",
            "gross_profit_lkr",
        ),
        (
            "vw_product_demand",
            "ordered_quantity",
            "sales.sales_order_items",
            "ordered_quantity",
        ),
        (
            "vw_order_fulfillment",
            "outstanding_quantity",
            "sales.sales_order_items",
            "outstanding_quantity",
        ),
        (
            "vw_shipment_performance",
            "freight_cost_lkr",
            "logistics.shipments",
            "freight_cost_lkr",
        ),
        (
            "vw_budget_variance",
            "budget_amount_lkr",
            "finance.department_budgets",
            "budget_amount_lkr",
        ),
        (
            "vw_budget_variance",
            "actual_expense_lkr",
            "finance.operating_expenses",
            "expense_amount_lkr",
        ),
        (
            "vw_monthly_financials",
            "revenue_lkr",
            "sales.sales_invoices",
            "revenue_lkr",
        ),
        (
            "vw_monthly_financials",
            "cogs_lkr",
            "sales.sales_invoices",
            "cogs_lkr",
        ),
        (
            "vw_monthly_financials",
            "gross_profit_lkr",
            "sales.sales_invoices",
            "gross_profit_lkr",
        ),
        (
            "vw_monthly_financials",
            "production_loss_lkr",
            "production.production_orders",
            "production_loss_lkr",
        ),
    ],
)
def test_business_total_reconciliation(
    connection,
    view_name,
    view_column,
    source_table,
    source_column,
):

    view_total = scalar(
        connection,
        f"""
        SELECT SUM({view_column})
        FROM reporting.[{view_name}];
        """,
    )

    source_total = scalar(
        connection,
        f"""
        SELECT SUM({source_column})
        FROM {source_table};
        """,
    )

    assert view_total == source_total


def test_inventory_latest_snapshot(connection):

    invalid = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM reporting.vw_inventory_position
        WHERE snapshot_date <> '2025-12-31';
        """,
    )

    assert invalid == 0


def test_inventory_valuation(connection):

    actual = scalar(
        connection,
        """
        SELECT SUM(inventory_value_lkr)
        FROM reporting.vw_inventory_position;
        """,
    )

    expected = scalar(
        connection,
        """
        SELECT SUM(inventory_value_lkr)
        FROM inventory.inventory_snapshots
        WHERE snapshot_date = '2025-12-31';
        """,
    )

    assert actual == expected


def test_replenishment_policy(connection):

    invalid = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM reporting.vw_inventory_replenishment

        WHERE recommended_order_quantity < 0

           OR (
                inventory_position > reorder_point
                AND recommended_order_quantity <> 0
           )

           OR (
                inventory_position <= reorder_point
                AND recommended_order_quantity
                    < minimum_order_quantity
           );
        """,
    )

    assert invalid == 0


def test_open_purchase_order_coverage(connection):

    actual = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM reporting.vw_open_purchase_orders;
        """,
    )

    expected = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM procurement.purchase_order_items
        WHERE outstanding_quantity > 0;
        """,
    )

    assert actual == expected


def test_factory_oee_bounds(connection):

    invalid = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM reporting.vw_factory_performance
        WHERE oee_pct < 0
           OR oee_pct > 100
           OR oee_pct IS NULL;
        """,
    )

    assert invalid == 0


def test_weighted_factory_oee(connection):

    invalid = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)
        FROM reporting.vw_factory_performance

        WHERE ABS(
            oee_pct
            - availability_pct
              * performance_pct
              * quality_pct
              / 10000.0
        ) > 0.001;
        """,
    )

    assert invalid == 0


def test_pareto_final_percentage(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            inspection_type,
            unit_of_measure,
            MAX(cumulative_defect_pct)

        FROM reporting.vw_defect_pareto

        GROUP BY
            inspection_type,
            unit_of_measure;
        """,
    )

    assert rows

    for _, _, percentage in rows:

        assert percentage == Decimal("100.0000")


def test_otif_eligibility(connection):

    eligible = scalar(
        connection,
        """
        SELECT SUM(otif_eligible)
        FROM reporting.vw_order_fulfillment;
        """,
    )

    assert eligible == 16460


def test_otif_classification(connection):

    rows = fetch_rows(
        connection,
        """
        SELECT
            SUM(
                CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
            ),
            SUM(
                CASE WHEN otif_pass = 0 THEN 1 ELSE 0 END
            ),
            SUM(
                CASE WHEN otif_pass IS NULL THEN 1 ELSE 0 END
            )
        FROM reporting.vw_order_fulfillment;
        """,
    )

    assert rows[0] == (
        3616,
        12844,
        578,
    )


def test_monthly_operating_profit(connection):

    actual = scalar(
        connection,
        """
        SELECT SUM(operating_profit_lkr)
        FROM reporting.vw_monthly_financials;
        """,
    )

    assert actual == Decimal("6716038170.49")


def test_monthly_budget_variance(connection):

    actual = scalar(
        connection,
        """
        SELECT SUM(budget_variance_lkr)
        FROM reporting.vw_monthly_financials;
        """,
    )

    assert actual == Decimal("3760637.69")