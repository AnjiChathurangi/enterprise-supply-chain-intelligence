"""Integration tests for operational reporting procedures."""

from datetime import date
from decimal import Decimal

import pyodbc
import pytest

from src.database.connection import database_connection

from src.database.procedure_service import (
    ReportingProcedureService,
    execute_procedure,
)


START = date(2025, 1, 1)
END = date(2025, 12, 31)

TOLERANCE = Decimal("0.0002")

EXPECTED_PROCEDURES = {

    "usp_supplier_performance",

    "usp_material_replenishment",

    "usp_production_performance",

    "usp_customer_performance",

    "usp_financial_performance",

}


@pytest.fixture(scope="module")
def service():

    return ReportingProcedureService()


@pytest.fixture(scope="module")
def default_results(service):

    return {

        "supplier":
            service.supplier_performance(),

        "inventory":
            service.material_replenishment(),

        "production":
            service.production_performance(),

        "customer":
            service.customer_performance(),

        "finance":
            service.financial_performance(),

    }


def fetch_rows(query, parameters=()):

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(query, parameters)

            return [
                tuple(row)
                for row in cursor.fetchall()
            ]

        finally:

            cursor.close()


def scalar(query, parameters=()):

    return fetch_rows(
        query,
        parameters,
    )[0][0]


def assert_close(actual, expected):

    assert abs(
        Decimal(str(actual))
        - Decimal(str(expected))
    ) <= TOLERANCE


def test_procedure_registry():

    rows = fetch_rows(
        """
        SELECT p.name

        FROM sys.procedures AS p

        INNER JOIN sys.schemas AS s
            ON p.schema_id = s.schema_id

        WHERE s.name = 'reporting';
        """
    )

    assert EXPECTED_PROCEDURES.issubset(
        {row[0] for row in rows}
    )


@pytest.mark.parametrize(
    "procedure_key,expected_count",
    [
        ("supplier", 40),
        ("inventory", 225),
        ("production", 15),
        ("customer", 100),
        ("finance", 1),
    ],
)
def test_default_result_counts(
    default_results,
    procedure_key,
    expected_count,
):

    assert len(
        default_results[procedure_key]
    ) == expected_count


@pytest.mark.parametrize(
    "procedure_name",
    sorted(EXPECTED_PROCEDURES),
)
def test_sql_default_parameters(procedure_name):

    rows = fetch_rows(
        f"EXEC reporting.{procedure_name};"
    )

    assert rows


def test_supplier_filter(service):

    result = service.supplier_performance(
        supplier_id="SUP001",
    )

    assert len(result) == 1

    assert result.iloc[0]["supplier_id"] == "SUP001"


def test_supplier_date_reconciliation(service):

    result = service.supplier_performance(
        start_date=START,
        end_date=END,
    )

    expected_count, expected_value = fetch_rows(
        """
        SELECT
            COUNT(*),
            SUM(order_amount_lkr)

        FROM procurement.purchase_orders

        WHERE order_date BETWEEN ? AND ?;
        """,
        (START, END),
    )[0]

    assert (
        result["purchase_orders"].sum()
        == expected_count
    )

    assert (
        result["procurement_value_lkr"].sum()
        == expected_value
    )


def test_supplier_delivery_reconciliation(service):

    result = service.supplier_performance(
        start_date=START,
        end_date=END,
    )

    expected_completed, expected_on_time = fetch_rows(
        """
        SELECT
            COUNT(*),

            SUM(
                CASE
                    WHEN actual_delivery_date
                         <= expected_delivery_date
                    THEN 1
                    ELSE 0
                END
            )

        FROM procurement.inbound_deliveries

        WHERE actual_delivery_date BETWEEN ? AND ?;
        """,
        (START, END),
    )[0]

    assert (
        result["completed_deliveries"].sum()
        == expected_completed
    )

    assert (
        result["on_time_deliveries"].sum()
        == expected_on_time
    )


def test_inventory_warehouse_filter(service):

    result = service.material_replenishment(
        warehouse_id="WH001",
    )

    assert not result.empty

    assert set(result["warehouse_id"]) == {"WH001"}

    expected = scalar(
        """
        SELECT COUNT(*)

        FROM reporting.vw_inventory_replenishment

        WHERE warehouse_id = 'WH001';
        """
    )

    assert len(result) == expected


def test_inventory_material_filter(
    service,
    default_results,
):

    material_id = default_results[
        "inventory"
    ].iloc[0]["material_id"]

    result = service.material_replenishment(
        material_id=material_id,
    )

    assert not result.empty

    assert set(result["material_id"]) == {
        material_id
    }


def test_inventory_reorder_filter(service):

    result = service.material_replenishment(
        only_reorder_required=True,
    )

    assert (
        result["recommended_order_quantity"] > 0
    ).all()

    expected = scalar(
        """
        SELECT COUNT(*)

        FROM reporting.vw_inventory_replenishment

        WHERE recommended_order_quantity > 0;
        """
    )

    assert len(result) == expected


def test_inventory_output_parameter():

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                DECLARE @Count INT;

                EXEC reporting.usp_material_replenishment

                    @WarehouseID = 'WH001',
                    @RecordCount = @Count OUTPUT;

                SELECT @Count AS record_count;
                """
            )

            records = cursor.fetchall()

            assert cursor.nextset()

            output_count = cursor.fetchone()[0]

            assert output_count == len(records)

        finally:

            cursor.close()


def test_production_factory_filter(service):

    result = service.production_performance(
        start_date=START,
        end_date=END,
        factory_id="FAC001",
    )

    assert len(result) == 6

    assert set(result["factory_id"]) == {"FAC001"}


def test_production_line_filter(service):

    factory_id, line_id = fetch_rows(
        """
        SELECT TOP (1)
            factory_id,
            line_id

        FROM master.production_lines

        ORDER BY line_id;
        """
    )[0]

    result = service.production_performance(
        factory_id=factory_id,
        line_id=line_id,
    )

    assert len(result) == 1

    assert result.iloc[0]["line_id"] == line_id


def test_production_quantity_reconciliation(
    default_results,
):

    result = default_results["production"]

    assert result["production_orders"].sum() == 11745

    assert result["planned_quantity"].sum() == 5937216

    assert result["produced_quantity"].sum() == 4256818

    assert result["accepted_quantity"].sum() == 4107813

    assert result["rejected_quantity"].sum() == 149005


def test_production_cost_reconciliation(
    default_results,
):

    result = default_results["production"]

    expected = scalar(
        """
        SELECT SUM(total_production_cost_lkr)

        FROM production.production_orders;
        """
    )

    assert (
        result["total_production_cost_lkr"].sum()
        == expected
    )


def test_production_oee_calculation(
    default_results,
):
    """Validate production OEE and rejection calculations."""

    result = default_results["production"]

    for row in result.itertuples(index=False):

        assert 0 <= row.oee_pct <= 100

        expected_oee = (
            Decimal(str(row.ideal_production_minutes))
            / Decimal(str(row.planned_minutes))
            * Decimal(str(row.accepted_quantity))
            / Decimal(str(row.produced_quantity))
            * Decimal("100")
        )

        assert_close(
            row.oee_pct,
            expected_oee,
        )

        component_oee = (
            Decimal(str(row.availability_pct))
            * Decimal(str(row.performance_pct))
            * Decimal(str(row.quality_pct))
            / Decimal("10000")
        )

        assert_close(
            row.oee_pct,
            component_oee,
        )

        assert_close(
            row.rejection_pct,
            Decimal(str(row.rejected_quantity))
            * Decimal("100")
            / Decimal(str(row.produced_quantity)),
        )


def test_customer_filter(service):

    result = service.customer_performance(
        customer_id="CUS001",
    )

    assert len(result) == 1

    assert result.iloc[0]["customer_id"] == "CUS001"


def test_customer_country_filter(service):

    result = service.customer_performance(
        country="United States",
    )

    assert not result.empty

    assert set(result["country"]) == {
        "United States"
    }

    expected = scalar(
        """
        SELECT COUNT(*)

        FROM master.customers

        WHERE country = 'United States';
        """
    )

    assert len(result) == expected


def test_customer_financial_reconciliation(
    default_results,
):

    result = default_results["customer"]

    assert result["sales_orders"].sum() == 17038

    assert result["invoices"].sum() == 23464

    assert result["revenue_lkr"].sum() == Decimal(
        "16326805208.01"
    )

    assert result["cogs_lkr"].sum() == Decimal(
        "9000559643.81"
    )

    assert result["gross_profit_lkr"].sum() == Decimal(
        "7326245564.20"
    )


def test_customer_date_reconciliation(service):

    result = service.customer_performance(
        start_date=START,
        end_date=END,
    )

    expected = scalar(
        """
        SELECT SUM(revenue_lkr)

        FROM sales.sales_invoices

        WHERE invoice_date BETWEEN ? AND ?;
        """,
        (START, END),
    )

    assert result["revenue_lkr"].sum() == expected


def test_full_financial_reconciliation(
    default_results,
):

    row = default_results["finance"].iloc[0]

    expected = {

        "revenue_lkr":
            Decimal("16326805208.01"),

        "cogs_lkr":
            Decimal("9000559643.81"),

        "gross_profit_lkr":
            Decimal("7326245564.20"),

        "freight_cost_lkr":
            Decimal("360917260.84"),

        "operating_expenses_lkr":
            Decimal("249284637.77"),

        "production_loss_lkr":
            Decimal("5495.10"),

        "operating_profit_lkr":
            Decimal("6716038170.49"),

        "budget_lkr":
            Decimal("245524000.08"),

        "budget_variance_lkr":
            Decimal("3760637.69"),

    }

    for column, value in expected.items():

        assert row[column] == value


def test_financial_date_reconciliation(service):

    row = service.financial_performance(
        start_date=START,
        end_date=END,
    ).iloc[0]

    expected = scalar(
        """
        SELECT SUM(revenue_lkr)

        FROM sales.sales_invoices

        WHERE invoice_date BETWEEN ? AND ?;
        """,
        (START, END),
    )

    assert row["revenue_lkr"] == expected

    assert row["operating_profit_lkr"] == (

        row["gross_profit_lkr"]

        - row["freight_cost_lkr"]

        - row["operating_expenses_lkr"]

        - row["production_loss_lkr"]

    )


def test_financial_partial_month_budget(service):

    row = service.financial_performance(

        start_date=date(2025, 1, 1),

        end_date=date(2025, 1, 10),

    ).iloc[0]

    monthly_budget = scalar(
        """
        SELECT SUM(budget_amount_lkr)

        FROM finance.department_budgets

        WHERE budget_month = '20250101';
        """
    )

    expected = (
        monthly_budget * 10 / 31
    ).quantize(Decimal("0.01"))

    assert abs(
        row["budget_lkr"] - expected
    ) <= Decimal("0.01")


def test_financial_output_parameter():

    with database_connection() as connection:

        cursor = connection.cursor()

        try:

            cursor.execute(
                """
                DECLARE @Profit DECIMAL(28, 2);

                EXEC reporting.usp_financial_performance

                    @OperatingProfit = @Profit OUTPUT;

                SELECT @Profit AS output_profit;
                """
            )

            columns = [
                column[0]
                for column in cursor.description
            ]

            result = dict(
                zip(columns, cursor.fetchone())
            )

            assert cursor.nextset()

            output_profit = cursor.fetchone()[0]

            assert output_profit == (
                result["operating_profit_lkr"]
            )

            assert output_profit == Decimal(
                "6716038170.49"
            )

        finally:

            cursor.close()


@pytest.mark.parametrize(
    "method_name",
    [
        "supplier_performance",
        "production_performance",
        "customer_performance",
        "financial_performance",
    ],
)
def test_invalid_date_ranges(service, method_name):

    method = getattr(service, method_name)

    with pytest.raises(
        pyodbc.Error,
        match="50001",
    ):

        method(
            start_date=END,
            end_date=START,
        )


@pytest.mark.parametrize(
    "method_name,parameters,error_number",
    [

        (
            "supplier_performance",
            {"supplier_id": "INVALID"},
            "50002",
        ),

        (
            "material_replenishment",
            {"warehouse_id": "INVALID"},
            "50003",
        ),

        (
            "material_replenishment",
            {"material_id": "INVALID"},
            "50004",
        ),

        (
            "material_replenishment",
            {"only_reorder_required": None},
            "50005",
        ),

        (
            "production_performance",
            {"factory_id": "INVALID"},
            "50006",
        ),

        (
            "production_performance",
            {"line_id": "INVALID"},
            "50007",
        ),

        (
            "customer_performance",
            {"customer_id": "INVALID"},
            "50008",
        ),

    ],
)
def test_invalid_parameters(
    service,
    method_name,
    parameters,
    error_number,
):

    method = getattr(service, method_name)

    with pytest.raises(
        pyodbc.Error,
        match=error_number,
    ):

        method(**parameters)


def test_incompatible_factory_and_line(service):

    factory_id, line_id = fetch_rows(
        """
        SELECT TOP (1)
            f.factory_id,
            pl.line_id

        FROM master.factories AS f

        CROSS JOIN master.production_lines AS pl

        WHERE f.factory_id <> pl.factory_id;
        """
    )[0]

    with pytest.raises(
        pyodbc.Error,
        match="50007",
    ):

        service.production_performance(
            factory_id=factory_id,
            line_id=line_id,
        )


def test_empty_financial_period(service):

    row = service.financial_performance(

        start_date=date(2027, 1, 1),

        end_date=date(2027, 1, 31),

    ).iloc[0]

    assert row["revenue_lkr"] == 0

    assert row["operating_profit_lkr"] == 0

    assert row["budget_lkr"] == 0

    assert row["gross_margin_pct"] is None

    assert row["operating_margin_pct"] is None


def test_parameterized_input(service):

    result = service.customer_performance(

        country="' OR 1=1 --",

    )

    assert result.empty


def test_unregistered_procedure():

    with pytest.raises(
        ValueError,
        match="Unsupported procedure",
    ):

        execute_procedure(
            "unregistered",
            (),
        )


def test_invalid_parameter_count():

    with pytest.raises(
        ValueError,
        match="requires",
    ):

        execute_procedure(
            "supplier",
            (),
        )