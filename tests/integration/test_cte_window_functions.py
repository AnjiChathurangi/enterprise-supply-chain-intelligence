"""Integration tests for advanced CTE and window function analytics."""

import re

from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest

from src.config.settings import PROJECT_ROOT
from src.database.connection import database_connection


SQL_DIR = PROJECT_ROOT / "sql" / "advanced"

QUERY_FILES = {
    "03_cte_analytics.sql": 5,
    "04_window_functions.sql": 10,
}

TOLERANCE = Decimal("0.0002")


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

        count = 0

        for batch in batches:

            match = re.search(
                r"--\s*(Q\d{2}):",
                batch,
            )

            if match:

                query_id = match.group(1)

                if query_id in queries:

                    raise ValueError(
                        f"Duplicate query: {query_id}"
                    )

                queries[query_id] = batch.strip()

                count += 1

        if count != expected_count:

            raise ValueError(
                f"{filename}: expected "
                f"{expected_count} queries, found {count}"
            )

    return queries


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


@pytest.fixture(scope="module")
def query_results(connection):

    return {
        query_id: fetch_rows(connection, query)
        for query_id, query in load_queries().items()
    }


def assert_unique(rows, *columns):

    keys = [
        tuple(row[column] for column in columns)
        for row in rows
    ]

    assert len(keys) == len(set(keys))


def assert_close(actual, expected, tolerance=TOLERANCE):

    assert actual is not None

    assert abs(
        Decimal(str(actual))
        - Decimal(str(expected))
    ) <= tolerance


def calculate_expected_oee(
    ideal_production_minutes,
    planned_minutes,
    accepted_quantity,
    produced_quantity,
):
    """Calculate enterprise OEE from additive metrics."""

    if planned_minutes == 0 or produced_quantity == 0:
        return None

    return (
        Decimal(str(ideal_production_minutes))
        / Decimal(str(planned_minutes))
        * Decimal(str(accepted_quantity))
        / Decimal(str(produced_quantity))
        * Decimal("100")
    )

def group_rows(rows, *columns):

    groups = defaultdict(list)

    for row in rows:

        key = tuple(
            row[column]
            for column in columns
        )

        groups[key].append(row)

    return groups


def test_query_registry():

    assert set(load_queries()) == {
        f"Q{number:02d}"
        for number in range(17, 32)
    }


@pytest.mark.parametrize(
    "query_id",
    [f"Q{number:02d}" for number in range(17, 32)],
)
def test_query_execution(query_results, query_id):

    assert isinstance(
        query_results[query_id],
        list,
    )


def test_calendar_coverage(query_results):

    rows = query_results["Q17"]

    assert len(rows) == 1096

    assert rows[0]["calendar_date"] == date(2023, 1, 1)

    assert rows[-1]["calendar_date"] == date(2025, 12, 31)

    assert_unique(rows, "calendar_date")

    assert Counter(
        row["calendar_year"]
        for row in rows
    ) == {
        2023: 365,
        2024: 366,
        2025: 365,
    }


def test_calendar_continuity_and_weekends(query_results):

    rows = query_results["Q17"]

    for index, row in enumerate(rows):

        assert row["is_weekend"] == int(
            row["calendar_date"].weekday() >= 5
        )

        if index > 0:

            assert (
                row["calendar_date"]
                - rows[index - 1]["calendar_date"]
            ).days == 1


def test_recurring_quality_issues(
    connection,
    query_results,
):

    source = fetch_rows(
        connection,
        """
        SELECT
            factory_id,
            product_id,

            DATEFROMPARTS(
                YEAR(production_date),
                MONTH(production_date),
                1
            ) AS production_month,

            SUM(produced_quantity) AS produced,
            SUM(rejected_quantity) AS rejected

        FROM production.production_orders

        GROUP BY
            factory_id,
            product_id,
            DATEFROMPARTS(
                YEAR(production_date),
                MONTH(production_date),
                1
            );
        """,
    )

    groups = group_rows(
        source,
        "factory_id",
        "product_id",
    )

    expected = {}

    for key, records in groups.items():

        problem_months = sum(
            1
            for row in records
            if row["produced"] > 0
            and row["rejected"] * 100
            > row["produced"] * 3
        )

        if problem_months >= 3:

            expected[key] = problem_months

    rows = query_results["Q18"]

    assert_unique(
        rows,
        "factory_id",
        "product_id",
    )

    actual = {
        (row["factory_id"], row["product_id"]):
        row["months_above_target"]
        for row in rows
    }

    assert actual == expected

    for row in rows:

        assert_close(
            row["weighted_rejection_pct"],
            Decimal(row["total_rejected_quantity"])
            * 100
            / Decimal(row["total_produced_quantity"]),
        )


def test_stockout_period_reconciliation(
    connection,
    query_results,
):

    positions = fetch_rows(
        connection,
        """
        SELECT DISTINCT
            warehouse_id,
            material_id

        FROM inventory.inventory_policies

        WHERE policy_status = 'Active'
          AND effective_date <= '2025-01-01';
        """,
    )

    movements = fetch_rows(
        connection,
        """
        SELECT
            warehouse_id,
            item_id,
            movement_date,

            SUM(
                CASE
                    WHEN direction = 'IN'
                        THEN quantity
                    ELSE -quantity
                END
            ) AS net_quantity

        FROM inventory.inventory_movements

        WHERE item_type = 'MATERIAL'
          AND movement_date < '2026-01-01'

        GROUP BY
            warehouse_id,
            item_id,
            movement_date;
        """,
    )

    movement_groups = group_rows(
        movements,
        "warehouse_id",
        "item_id",
    )

    start = date(2025, 1, 1)
    end = date(2025, 12, 31)

    expected = set()

    for position in positions:

        key = (
            position["warehouse_id"],
            position["material_id"],
        )

        records = movement_groups.get(key, [])

        balance = sum(
            (
                row["net_quantity"]
                for row in records
                if row["movement_date"] < start
            ),
            Decimal("0"),
        )

        daily = {
            row["movement_date"]: row["net_quantity"]
            for row in records
            if row["movement_date"] >= start
        }

        streak_start = None

        for offset in range(365):

            current = start + timedelta(days=offset)

            balance += daily.get(
                current,
                Decimal("0"),
            )

            if balance == 0:

                if streak_start is None:

                    streak_start = current

            elif streak_start is not None:

                streak_end = current - timedelta(days=1)

                expected.add(
                    (*key, streak_start, streak_end)
                )

                streak_start = None

        if streak_start is not None:

            expected.add(
                (*key, streak_start, end)
            )

    rows = query_results["Q19"]

    actual = {
        (
            row["warehouse_id"],
            row["material_id"],
            row["stockout_start_date"],
            row["stockout_end_date"],
        )
        for row in rows
    }

    assert len(actual) == len(rows)

    assert actual == expected

    for row in rows:

        assert row["stockout_days"] == (
            row["stockout_end_date"]
            - row["stockout_start_date"]
        ).days + 1


def test_rfm_customer_reconciliation(
    connection,
    query_results,
):

    source = fetch_rows(
        connection,
        """
        SELECT
            customer_id,
            MAX(invoice_date) AS last_purchase_date,
            COUNT(DISTINCT so_id) AS frequency,
            SUM(revenue_lkr) AS monetary_lkr

        FROM sales.sales_invoices

        WHERE invoice_date < '2026-01-01'

        GROUP BY customer_id;
        """,
    )

    expected = {
        row["customer_id"]: row
        for row in source
    }

    rows = query_results["Q20"]

    assert_unique(rows, "customer_id")

    assert len(rows) == len(expected)

    for row in rows:

        reference = expected[row["customer_id"]]

        assert (
            row["last_purchase_date"]
            == reference["last_purchase_date"]
        )

        assert row["frequency"] == reference["frequency"]

        assert (
            row["monetary_lkr"]
            == reference["monetary_lkr"]
        )

        assert row["recency_days"] == (
            date(2026, 1, 1)
            - row["last_purchase_date"]
        ).days


def test_rfm_score_distribution(query_results):

    rows = query_results["Q20"]

    assert rows

    for column in (
        "recency_score",
        "frequency_score",
        "monetary_score",
    ):

        distribution = Counter(
            row[column]
            for row in rows
        )

        assert set(distribution) == {1, 2, 3, 4, 5}

        assert (
            max(distribution.values())
            - min(distribution.values())
        ) <= 1

    for row in rows:

        assert row["rfm_code"] == (
            f'{row["recency_score"]}'
            f'{row["frequency_score"]}'
            f'{row["monetary_score"]}'
        )


def test_recurring_budget_overruns(query_results):

    rows = query_results["Q21"]

    assert_unique(
        rows,
        "factory_id",
        "department",
        "budget_month",
    )

    for row in rows:

        assert row["variance_lkr"] > 0

        assert row["previous_variance_lkr"] > 0

        assert row["variance_lkr"] == (
            row["actual_lkr"] - row["budget_lkr"]
        )


def test_supplier_price_ranking(query_results):

    groups = group_rows(
        query_results["Q22"],
        "material_id",
    )

    assert len(groups) == 80

    for records in groups.values():

        records.sort(
            key=lambda row: row["selection_rank"]
        )

        assert [
            row["selection_rank"]
            for row in records
        ] == list(range(1, len(records) + 1))

        prices = sorted({
            row["unit_price_lkr"]
            for row in records
        })

        for row in records:

            assert row["price_rank"] == (
                prices.index(row["unit_price_lkr"]) + 1
            )

        assert records[0]["unit_price_lkr"] == prices[0]


def test_production_line_ranking(query_results):

    rows = query_results["Q23"]

    assert len(rows) == 15

    assert_unique(rows, "line_id")

    groups = group_rows(rows, "factory_id")

    assert len(groups) == 3

    for records in groups.values():

        scores = sorted(
            [row["oee_pct"] for row in records],
            reverse=True,
        )

        for row in records:

            assert row["factory_rank"] == (
                scores.index(row["oee_pct"]) + 1
            )

            expected = calculate_expected_oee(
                row["ideal_production_minutes"],
                row["total_planned_minutes"],
                row["total_accepted_quantity"],
                row["total_produced_quantity"],
            )

            assert_close(
                row["oee_pct"],
                expected,
            )


def test_late_delivery_streaks(
    connection,
    query_results,
):

    deliveries = fetch_rows(
        connection,
        """
        SELECT
            supplier_id,
            ibd_id,
            actual_delivery_date,
            expected_delivery_date

        FROM procurement.inbound_deliveries

        WHERE actual_delivery_date IS NOT NULL

        ORDER BY
            supplier_id,
            actual_delivery_date,
            ibd_id;
        """,
    )

    expected = Counter()

    groups = group_rows(
        deliveries,
        "supplier_id",
    )

    for key, records in groups.items():

        streak = []

        def record_streak():

            if len(streak) >= 3:

                expected[
                    (
                        key[0],
                        streak[0]["actual_delivery_date"],
                        streak[-1]["actual_delivery_date"],
                        len(streak),
                    )
                ] += 1

        for row in records:

            if (
                row["actual_delivery_date"]
                > row["expected_delivery_date"]
            ):

                streak.append(row)

            else:

                record_streak()

                streak = []

        record_streak()

    actual = Counter(
        (
            row["supplier_id"],
            row["streak_start_date"],
            row["streak_end_date"],
            row["consecutive_late_deliveries"],
        )
        for row in query_results["Q24"]
    )

    assert actual == expected


def test_monthly_procurement_growth(
    connection,
    query_results,
):

    rows = query_results["Q25"]

    assert len(rows) == 36

    assert rows[0]["monthly_growth_pct"] is None

    for previous, current in zip(rows, rows[1:]):

        assert (
            current["previous_month_amount_lkr"]
            == previous["procurement_amount_lkr"]
        )

        assert_close(
            current["monthly_growth_pct"],
            (
                current["procurement_amount_lkr"]
                - previous["procurement_amount_lkr"]
            ) * 100
            / previous["procurement_amount_lkr"],
        )

    source = fetch_rows(
        connection,
        """
        SELECT
            SUM(order_amount_lkr) AS total_amount

        FROM procurement.purchase_orders;
        """,
    )

    assert sum(
        row["procurement_amount_lkr"]
        for row in rows
    ) == source[0]["total_amount"]


def test_supplier_spend_concentration(query_results):

    rows = query_results["Q26"]

    assert len(rows) == 40

    assert_unique(rows, "supplier_id")

    total = sum(
        row["supplier_spend_lkr"]
        for row in rows
    )

    cumulative = Decimal("0")

    for row in rows:

        expected_segment = (
            "Core Spend Supplier"
            if cumulative < total * Decimal("0.80")
            else "Other Supplier"
        )

        assert (
            row["supplier_spend_segment"]
            == expected_segment
        )

        cumulative += row["supplier_spend_lkr"]

        assert_close(
            row["cumulative_spend_pct"],
            cumulative * 100 / total,
        )

    assert_close(
        rows[-1]["cumulative_spend_pct"],
        Decimal("100"),
    )


def test_rolling_consumption_coverage(query_results):

    rows = query_results["Q27"]

    assert len(rows) == 82125

    assert_unique(
        rows,
        "warehouse_id",
        "material_id",
        "consumption_date",
    )

    assert all(
        row["window_days"] == 30
        for row in rows
    )

    assert all(
        row["daily_consumption"] >= 0
        for row in rows
    )


def test_rolling_consumption_reconciliation(
    connection,
    query_results,
):

    source = fetch_rows(
        connection,
        """
        SELECT
            warehouse_id,
            material_id,
            consumption_date,

            SUM(consumed_quantity) AS daily_quantity

        FROM production.material_consumption

        WHERE consumption_date >= '2024-12-03'
          AND consumption_date < '2026-01-01'

        GROUP BY
            warehouse_id,
            material_id,
            consumption_date;
        """,
    )

    quantities = {
        (
            row["warehouse_id"],
            row["material_id"],
            row["consumption_date"],
        ): row["daily_quantity"]
        for row in source
    }

    groups = group_rows(
        query_results["Q27"],
        "warehouse_id",
        "material_id",
    )

    for key, records in groups.items():

        records.sort(
            key=lambda row: row["consumption_date"]
        )

        assert len(records) == 365

        first_date = records[0]["consumption_date"]

        rolling_total = sum(
            (
                quantities.get(
                    (
                        *key,
                        first_date - timedelta(days=offset),
                    ),
                    Decimal("0"),
                )
                for offset in range(30)
            ),
            Decimal("0"),
        )

        for index, row in enumerate(records):

            current = row["consumption_date"]

            assert current == (
                date(2025, 1, 1)
                + timedelta(days=index)
            )

            daily = quantities.get(
                (*key, current),
                Decimal("0"),
            )

            if index > 0:

                rolling_total += daily

                rolling_total -= quantities.get(
                    (
                        *key,
                        current - timedelta(days=30),
                    ),
                    Decimal("0"),
                )

            assert row["daily_consumption"] == daily

            assert (
                row["rolling_30_day_consumption"]
                == rolling_total
            )

            assert_close(
                row["average_daily_consumption"],
                rolling_total / 30,
            )


def test_rolling_factory_oee(query_results):

    rows = query_results["Q28"]

    assert len(rows) == 108

    groups = group_rows(rows, "factory_id")

    assert len(groups) == 3

    for records in groups.values():

        records.sort(
            key=lambda row: row["production_month"]
        )

        assert len(records) == 36

        for index, row in enumerate(records):

            expected_monthly = calculate_expected_oee(
                row["ideal_production_minutes"],
                row["planned_minutes"],
                row["accepted_quantity"],
                row["produced_quantity"],
            )

            assert_close(
                row["monthly_oee_pct"],
                expected_monthly,
            )

            if index < 2:

                assert (
                    row["rolling_3_month_oee_pct"]
                    is None
                )

            else:

                window = records[index - 2:index + 1]

                expected_rolling = calculate_expected_oee(
                    sum(
                        r["ideal_production_minutes"]
                        for r in window
                    ),
                    sum(
                        r["planned_minutes"]
                        for r in window
                    ),
                    sum(
                        r["accepted_quantity"]
                        for r in window
                    ),
                    sum(
                        r["produced_quantity"]
                        for r in window
                    ),
                )

                assert_close(
                    row["rolling_3_month_oee_pct"],
                    expected_rolling,
                )


def test_customer_order_intervals(query_results):

    rows = query_results["Q29"]

    assert len(rows) == 17038

    assert_unique(rows, "so_id")

    groups = group_rows(rows, "customer_id")

    for records in groups.values():

        records.sort(
            key=lambda row: row["customer_order_number"]
        )

        for index, row in enumerate(records):

            assert row["customer_order_number"] == index + 1

            if index == 0:

                assert row["previous_order_date"] is None

                assert (
                    row["days_since_previous_order"]
                    is None
                )

            else:

                previous = records[index - 1]["order_date"]

                assert row["previous_order_date"] == previous

                assert row["days_since_previous_order"] == (
                    row["order_date"] - previous
                ).days

            if index == len(records) - 1:

                assert row["next_order_date"] is None

                assert row["days_until_next_order"] is None

            else:

                following = records[index + 1]["order_date"]

                assert row["next_order_date"] == following

                assert row["days_until_next_order"] == (
                    following - row["order_date"]
                ).days


def test_revenue_rolling_and_yoy(query_results):

    rows = query_results["Q30"]

    assert len(rows) == 36

    for index, row in enumerate(rows):

        expected_year = 2023 + index // 12

        expected_month = index % 12 + 1

        assert row["revenue_month"] == date(
            expected_year,
            expected_month,
            1,
        )

        if index < 2:

            assert (
                row["rolling_3_month_revenue_lkr"]
                is None
            )

        else:

            assert row["rolling_3_month_revenue_lkr"] == sum(
                record["revenue_lkr"]
                for record in rows[index - 2:index + 1]
            )

        if index < 12:

            assert row["yoy_growth_pct"] is None

        else:

            previous = rows[index - 12]["revenue_lkr"]

            assert row["previous_year_revenue_lkr"] == previous

            assert_close(
                row["yoy_growth_pct"],
                (row["revenue_lkr"] - previous)
                * 100 / previous,
            )


def test_ytd_financial_reconciliation(
    connection,
    query_results,
):

    rows = query_results["Q31"]

    assert len(rows) == 36

    groups = group_rows(rows, "fiscal_year")

    assert len(groups) == 3

    source = fetch_rows(
        connection,
        """
        SELECT
            YEAR(invoice_date) AS fiscal_year,
            SUM(revenue_lkr) AS revenue_lkr,
            SUM(cogs_lkr) AS cogs_lkr,
            SUM(gross_profit_lkr) AS gross_profit_lkr

        FROM sales.sales_invoices

        GROUP BY YEAR(invoice_date);
        """,
    )

    expected = {
        row["fiscal_year"]: row
        for row in source
    }

    for key, records in groups.items():

        records.sort(
            key=lambda row: row["revenue_month"]
        )

        assert len(records) == 12

        revenue = Decimal("0")
        cogs = Decimal("0")
        gross_profit = Decimal("0")

        for row in records:

            revenue += row["revenue_lkr"]
            cogs += row["cogs_lkr"]
            gross_profit += row["gross_profit_lkr"]

            assert row["ytd_revenue_lkr"] == revenue

            assert row["ytd_cogs_lkr"] == cogs

            assert row["ytd_gross_profit_lkr"] == gross_profit

            assert gross_profit == revenue - cogs

            assert_close(
                row["ytd_gross_margin_pct"],
                gross_profit * 100 / revenue,
            )

        reference = expected[key[0]]

        assert revenue == reference["revenue_lkr"]

        assert cogs == reference["cogs_lkr"]

        assert gross_profit == reference["gross_profit_lkr"]

    assert sum(
        row["revenue_lkr"]
        for row in rows
    ) == Decimal("16326805208.01")