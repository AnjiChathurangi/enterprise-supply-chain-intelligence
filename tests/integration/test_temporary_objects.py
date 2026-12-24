"""Integration tests for SQL Server temporary objects."""

from decimal import Decimal
from uuid import uuid4

import pyodbc
import pytest

from src.database.connection import database_connection


@pytest.fixture
def connection():

    with database_connection() as conn:

        yield conn


def fetch_rows(connection, query, parameters=()):

    cursor = connection.cursor()

    try:

        cursor.execute(query, parameters)

        return [
            tuple(row)
            for row in cursor.fetchall()
        ]

    finally:

        cursor.close()


def execute(connection, query):

    cursor = connection.cursor()

    try:

        cursor.execute(query)

    finally:

        cursor.close()


def scalar(connection, query):

    return fetch_rows(
        connection,
        query,
    )[0][0]


@pytest.fixture
def procurement_stage(connection):

    execute(
        connection,
        """
        DROP TABLE IF EXISTS #TestProcurement;

        SELECT
            po_id,
            supplier_id,
            warehouse_id,
            order_date,
            order_amount_lkr

        INTO #TestProcurement

        FROM procurement.purchase_orders

        WHERE order_date >= '20250101'
          AND order_date < '20260101';
        """,
    )

    yield connection

    execute(
        connection,
        """
        DROP TABLE IF EXISTS #TestProcurement;
        """,
    )


def test_select_into_creation(procurement_stage):

    assert scalar(
        procurement_stage,
        """
        SELECT OBJECT_ID(
            'tempdb..#TestProcurement'
        );
        """,
    ) is not None


def test_staged_record_count(procurement_stage):

    actual = scalar(
        procurement_stage,
        """
        SELECT COUNT_BIG(*)
        FROM #TestProcurement;
        """,
    )

    expected = scalar(
        procurement_stage,
        """
        SELECT COUNT_BIG(*)

        FROM procurement.purchase_orders

        WHERE order_date >= '20250101'
          AND order_date < '20260101';
        """,
    )

    assert actual == expected


def test_staged_financial_reconciliation(
    procurement_stage,
):

    actual = scalar(
        procurement_stage,
        """
        SELECT SUM(order_amount_lkr)
        FROM #TestProcurement;
        """,
    )

    expected = scalar(
        procurement_stage,
        """
        SELECT SUM(order_amount_lkr)

        FROM procurement.purchase_orders

        WHERE order_date >= '20250101'
          AND order_date < '20260101';
        """,
    )

    assert actual == expected


def test_staged_primary_key_uniqueness(
    procurement_stage,
):

    total, distinct_count = fetch_rows(
        procurement_stage,
        """
        SELECT
            COUNT_BIG(*),
            COUNT(DISTINCT po_id)

        FROM #TestProcurement;
        """,
    )[0]

    assert total == distinct_count


def test_staged_date_range(procurement_stage):

    invalid = scalar(
        procurement_stage,
        """
        SELECT COUNT_BIG(*)

        FROM #TestProcurement

        WHERE order_date < '20250101'
           OR order_date >= '20260101';
        """,
    )

    assert invalid == 0


def test_temporary_index_creation(procurement_stage):

    execute(
        procurement_stage,
        """
        CREATE UNIQUE CLUSTERED INDEX
            IX_TestProcurement_PO

        ON #TestProcurement (po_id);

        CREATE NONCLUSTERED INDEX
            IX_TestProcurement_Supplier

        ON #TestProcurement (
            supplier_id,
            order_date
        )

        INCLUDE (order_amount_lkr);
        """,
    )

    rows = fetch_rows(
        procurement_stage,
        """
        SELECT name

        FROM tempdb.sys.indexes

        WHERE object_id =
            OBJECT_ID('tempdb..#TestProcurement')

          AND index_id > 0;
        """,
    )

    assert {row[0] for row in rows} == {

        "IX_TestProcurement_PO",

        "IX_TestProcurement_Supplier",

    }


def test_monthly_staging_reconciliation(
    procurement_stage,
):

    rows = fetch_rows(
        procurement_stage,
        """
        SELECT
            MONTH(order_date),

            COUNT_BIG(*),

            SUM(order_amount_lkr)

        FROM #TestProcurement

        GROUP BY MONTH(order_date)

        ORDER BY MONTH(order_date);
        """,
    )

    assert len(rows) == 12

    assert sum(row[1] for row in rows) == scalar(
        procurement_stage,
        """
        SELECT COUNT_BIG(*)
        FROM #TestProcurement;
        """,
    )

    assert sum(row[2] for row in rows) == scalar(
        procurement_stage,
        """
        SELECT SUM(order_amount_lkr)
        FROM #TestProcurement;
        """,
    )


def test_supplier_staging_reconciliation(
    procurement_stage,
):

    actual = fetch_rows(
        procurement_stage,
        """
        SELECT
            supplier_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM #TestProcurement

        GROUP BY supplier_id

        ORDER BY supplier_id;
        """,
    )

    expected = fetch_rows(
        procurement_stage,
        """
        SELECT
            supplier_id,
            purchase_orders,
            procurement_value_lkr

        FROM reporting.fn_procurement_performance(
            '20250101',
            '20251231',
            NULL
        )

        ORDER BY supplier_id;
        """,
    )

    assert actual == expected


def test_warehouse_staging_reconciliation(
    procurement_stage,
):

    actual = fetch_rows(
        procurement_stage,
        """
        SELECT
            warehouse_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM #TestProcurement

        GROUP BY warehouse_id

        ORDER BY warehouse_id;
        """,
    )

    expected = fetch_rows(
        procurement_stage,
        """
        SELECT
            warehouse_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM procurement.purchase_orders

        WHERE order_date >= '20250101'
          AND order_date < '20260101'

        GROUP BY warehouse_id

        ORDER BY warehouse_id;
        """,
    )

    assert actual == expected


def test_insert_into_select(connection):

    execute(
        connection,
        """
        CREATE TABLE #TestSupplierStage
        (
            supplier_id VARCHAR(30)
                NOT NULL PRIMARY KEY,

            purchase_orders BIGINT NOT NULL,

            procurement_value_lkr
                DECIMAL(28, 2) NOT NULL
        );

        INSERT INTO #TestSupplierStage

        SELECT
            supplier_id,
            purchase_orders,
            procurement_value_lkr

        FROM reporting.fn_procurement_performance(
            '20250101',
            '20251231',
            NULL
        );
        """,
    )

    actual = fetch_rows(
        connection,
        """
        SELECT *

        FROM #TestSupplierStage

        ORDER BY supplier_id;
        """,
    )

    expected = fetch_rows(
        connection,
        """
        SELECT
            supplier_id,
            purchase_orders,
            procurement_value_lkr

        FROM reporting.fn_procurement_performance(
            '20250101',
            '20251231',
            NULL
        )

        ORDER BY supplier_id;
        """,
    )

    assert actual == expected


@pytest.mark.parametrize(
    "invalid_insert,error_number",
    [
        (
            """
            INSERT INTO #TestConstraints
            VALUES (1, 100);
            """,
            "2627",
        ),
        (
            """
            INSERT INTO #TestConstraints
            VALUES (2, -100);
            """,
            "547",
        ),
        (
            """
            INSERT INTO #TestConstraints
            VALUES (2, NULL);
            """,
            "515",
        ),
    ],
)
def test_temporary_table_constraints(
    connection,
    invalid_insert,
    error_number,
):

    execute(
        connection,
        """
        CREATE TABLE #TestConstraints
        (
            record_id INT NOT NULL PRIMARY KEY,

            amount DECIMAL(19, 2) NOT NULL
                CHECK (amount >= 0)
        );

        INSERT INTO #TestConstraints
        VALUES (1, 100);
        """,
    )

    with pytest.raises(
        pyodbc.Error,
        match=error_number,
    ):

        execute(
            connection,
            invalid_insert,
        )

    connection.rollback()


RULES_SQL = """
SET NOCOUNT ON;

DECLARE @Rules TABLE
(
    category VARCHAR(30) NOT NULL,

    minimum_pct DECIMAL(19, 6) NOT NULL,

    maximum_pct DECIMAL(19, 6) NOT NULL
);

INSERT INTO @Rules

VALUES
    ('Critical', 0, 70),
    ('Needs Improvement', 70, 85),
    ('Meeting Target', 85, 95),
    ('Excellent', 95, 101);

"""


@pytest.mark.parametrize(
    "percentage,expected",
    [
        (Decimal("0"), "Critical"),
        (Decimal("69.999999"), "Critical"),
        (Decimal("70"), "Needs Improvement"),
        (Decimal("84.999999"), "Needs Improvement"),
        (Decimal("85"), "Meeting Target"),
        (Decimal("94.999999"), "Meeting Target"),
        (Decimal("95"), "Excellent"),
        (Decimal("100"), "Excellent"),
        (None, "Insufficient Data"),
    ],
)
def test_table_variable_classification(
    connection,
    percentage,
    expected,
):

    rows = fetch_rows(
        connection,
        RULES_SQL
        + """
        SELECT COALESCE(
            r.category,
            'Insufficient Data'
        )

        FROM
        (
            SELECT CAST(
                ? AS DECIMAL(19, 6)
            ) AS percentage
        ) AS p

        LEFT JOIN @Rules AS r

            ON p.percentage >= r.minimum_pct

           AND p.percentage < r.maximum_pct;
        """,
        (percentage,),
    )

    assert rows == [(expected,)]


def test_table_variable_supplier_coverage(connection):

    rows = fetch_rows(
        connection,
        RULES_SQL
        + """
        SELECT
            p.supplier_id,

            COALESCE(
                r.category,
                'Insufficient Data'
            )

        FROM reporting.fn_procurement_performance(
            '20250101',
            '20251231',
            NULL
        ) AS p

        LEFT JOIN @Rules AS r

            ON p.on_time_delivery_pct
                >= r.minimum_pct

           AND p.on_time_delivery_pct
                < r.maximum_pct;
        """,
    )

    expected = scalar(
        connection,
        """
        SELECT COUNT_BIG(*)

        FROM reporting.fn_procurement_performance(
            '20250101',
            '20251231',
            NULL
        );
        """,
    )

    assert len(rows) == expected

    assert len({
        row[0] for row in rows
    }) == expected

    assert all(
        row[1] is not None
        for row in rows
    )


def test_local_temporary_table_batch_scope(
    connection,
):

    execute(
        connection,
        """
        CREATE TABLE #TestBatchScope
        (
            value INT NOT NULL
        );

        INSERT INTO #TestBatchScope
        VALUES (100);
        """,
    )

    assert scalar(
        connection,
        """
        SELECT value
        FROM #TestBatchScope;
        """,
    ) == 100


def test_table_variable_batch_scope(connection):

    execute(
        connection,
        """
        DECLARE @TestScope TABLE
        (
            value INT
        );

        INSERT INTO @TestScope
        VALUES (100);
        """,
    )

    with pytest.raises(
        pyodbc.Error,
        match="1087",
    ):

        fetch_rows(
            connection,
            """
            SELECT *
            FROM @TestScope;
            """,
        )

    connection.rollback()


def test_local_temporary_table_session_isolation(
    connection,
):

    execute(
        connection,
        """
        CREATE TABLE #TestSessionIsolation
        (
            value INT NOT NULL
        );

        INSERT INTO #TestSessionIsolation
        VALUES (100);
        """,
    )

    connection.commit()

    with database_connection() as other:

        assert scalar(
            connection,
            "SELECT @@SPID;",
        ) != scalar(
            other,
            "SELECT @@SPID;",
        )

        assert scalar(
            other,
            """
            SELECT OBJECT_ID(
                'tempdb..#TestSessionIsolation'
            );
            """,
        ) is None

        execute(
            other,
            """
            CREATE TABLE #TestSessionIsolation
            (
                value INT NOT NULL
            );

            INSERT INTO #TestSessionIsolation
            VALUES (200);
            """,
        )

        assert scalar(
            other,
            """
            SELECT value
            FROM #TestSessionIsolation;
            """,
        ) == 200

        assert scalar(
            connection,
            """
            SELECT value
            FROM #TestSessionIsolation;
            """,
        ) == 100


def test_global_temporary_table_visibility(
    connection,
):

    table_name = (
        "##IM_Test_" + uuid4().hex
    )

    try:

        execute(
            connection,
            f"""
            CREATE TABLE {table_name}
            (
                value INT NOT NULL
            );

            INSERT INTO {table_name}
            VALUES (100);
            """,
        )

        connection.commit()

        with database_connection() as other:

            assert scalar(
                connection,
                "SELECT @@SPID;",
            ) != scalar(
                other,
                "SELECT @@SPID;",
            )

            assert scalar(
                other,
                f"""
                SELECT value
                FROM {table_name};
                """,
            ) == 100

    finally:

        connection.rollback()

        execute(
            connection,
            f"""
            DROP TABLE IF EXISTS {table_name};
            """,
        )

        connection.commit()


def test_temporary_table_cleanup(connection):

    execute(
        connection,
        """
        CREATE TABLE #TestCleanup
        (
            value INT
        );

        DROP TABLE #TestCleanup;
        """,
    )

    assert scalar(
        connection,
        """
        SELECT OBJECT_ID(
            'tempdb..#TestCleanup'
        );
        """,
    ) is None


def test_cte_temp_table_equivalence(
    procurement_stage,
):

    cte_result = fetch_rows(
        procurement_stage,
        """
        WITH ProcurementStage AS
        (
            SELECT
                supplier_id,
                order_amount_lkr

            FROM procurement.purchase_orders

            WHERE order_date >= '20250101'
              AND order_date < '20260101'
        )

        SELECT
            supplier_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM ProcurementStage

        GROUP BY supplier_id

        HAVING COUNT_BIG(*) >= 10

        ORDER BY supplier_id;
        """,
    )

    temp_result = fetch_rows(
        procurement_stage,
        """
        SELECT
            supplier_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM #TestProcurement

        GROUP BY supplier_id

        HAVING COUNT_BIG(*) >= 10

        ORDER BY supplier_id;
        """,
    )

    assert cte_result == temp_result


def test_table_variable_temp_table_equivalence(
    procurement_stage,
):

    variable_result = fetch_rows(
        procurement_stage,
        """
        SET NOCOUNT ON;

        DECLARE @Procurement TABLE
        (
            supplier_id VARCHAR(30) NOT NULL,

            order_amount_lkr
                DECIMAL(19, 2) NOT NULL
        );

        INSERT INTO @Procurement

        SELECT
            supplier_id,
            order_amount_lkr

        FROM procurement.purchase_orders

        WHERE order_date >= '20250101'
          AND order_date < '20260101';

        SELECT
            supplier_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM @Procurement

        GROUP BY supplier_id

        HAVING COUNT_BIG(*) >= 10

        ORDER BY supplier_id;
        """,
    )

    temp_result = fetch_rows(
        procurement_stage,
        """
        SELECT
            supplier_id,
            COUNT_BIG(*),
            SUM(order_amount_lkr)

        FROM #TestProcurement

        GROUP BY supplier_id

        HAVING COUNT_BIG(*) >= 10

        ORDER BY supplier_id;
        """,
    )

    assert variable_result == temp_result