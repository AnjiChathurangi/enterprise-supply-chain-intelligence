USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- Q17: Recursive reporting calendar
-- =============================================

WITH ReportingCalendar AS (

    -- Anchor member
    SELECT CAST('2023-01-01' AS DATE) AS calendar_date

    UNION ALL

    -- Recursive member
    SELECT DATEADD(DAY, 1, calendar_date)

    FROM ReportingCalendar

    WHERE calendar_date < '2025-12-31'

)

SELECT
    calendar_date,

    YEAR(calendar_date) AS calendar_year,

    MONTH(calendar_date) AS month_number,

    DATENAME(MONTH, calendar_date) AS month_name,

    DATEPART(QUARTER, calendar_date) AS quarter_number,

    DAY(calendar_date) AS day_of_month,

    DATENAME(WEEKDAY, calendar_date) AS day_name,

    CASE
        WHEN DATEDIFF(
            DAY,
            CAST('1900-01-01' AS DATE),
            calendar_date
        ) % 7 IN (5, 6)
            THEN 1
        ELSE 0
    END AS is_weekend,

    EOMONTH(calendar_date) AS month_end_date

FROM ReportingCalendar

ORDER BY calendar_date

OPTION (MAXRECURSION 2000);
GO


-- =============================================
-- Q18: Recurring production quality issues
-- =============================================

WITH MonthlyQuality AS (

    SELECT
        factory_id,
        product_id,

        DATEFROMPARTS(
            YEAR(production_date),
            MONTH(production_date),
            1
        ) AS production_month,

        SUM(CAST(produced_quantity AS BIGINT))
            AS produced_quantity,

        SUM(CAST(rejected_quantity AS BIGINT))
            AS rejected_quantity

    FROM production.production_orders

    GROUP BY
        factory_id,
        product_id,
        DATEFROMPARTS(
            YEAR(production_date),
            MONTH(production_date),
            1
        )

),

MonthlyRates AS (

    SELECT
        *,

        rejected_quantity * 100.0
            / NULLIF(produced_quantity, 0)
            AS rejection_pct

    FROM MonthlyQuality

    WHERE produced_quantity > 0

),

QualitySummary AS (

    SELECT
        factory_id,
        product_id,

        COUNT(*) AS observed_months,

        SUM(
            CASE
                WHEN rejection_pct > 3.0 THEN 1
                ELSE 0
            END
        ) AS months_above_target,

        SUM(produced_quantity)
            AS total_produced_quantity,

        SUM(rejected_quantity)
            AS total_rejected_quantity,

        MAX(rejection_pct)
            AS worst_month_rejection_pct

    FROM MonthlyRates

    GROUP BY
        factory_id,
        product_id

)

SELECT
    qs.factory_id,
    f.factory_name,

    qs.product_id,
    p.product_name,

    qs.observed_months,
    qs.months_above_target,

    qs.total_produced_quantity,
    qs.total_rejected_quantity,

    CAST(
        qs.total_rejected_quantity * 100.0
        / NULLIF(qs.total_produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS weighted_rejection_pct,

    CAST(
        qs.months_above_target * 100.0
        / NULLIF(qs.observed_months, 0)
        AS DECIMAL(12, 4)
    ) AS problem_month_pct,

    CAST(
        qs.worst_month_rejection_pct
        AS DECIMAL(12, 4)
    ) AS worst_month_rejection_pct

FROM QualitySummary AS qs

INNER JOIN master.factories AS f
    ON qs.factory_id = f.factory_id

INNER JOIN master.products AS p
    ON qs.product_id = p.product_id

WHERE qs.months_above_target >= 3

ORDER BY
    problem_month_pct DESC,
    weighted_rejection_pct DESC;
GO


-- =============================================
-- Q19: Consecutive raw material stockouts
-- =============================================

WITH Calendar AS (

    SELECT CAST('2025-01-01' AS DATE) AS stock_date

    UNION ALL

    SELECT DATEADD(DAY, 1, stock_date)

    FROM Calendar

    WHERE stock_date < '2025-12-31'

),

ActivePositions AS (

    SELECT DISTINCT
        warehouse_id,
        material_id AS item_id

    FROM inventory.inventory_policies

    WHERE policy_status = 'Active'
      AND effective_date <= '2025-01-01'

),

OpeningBalances AS (

    SELECT
        warehouse_id,
        item_id,

        SUM(
            CASE
                WHEN direction = 'IN' THEN quantity
                ELSE -quantity
            END
        ) AS opening_quantity

    FROM inventory.inventory_movements

    WHERE item_type = 'MATERIAL'
      AND movement_date < '2025-01-01'

    GROUP BY
        warehouse_id,
        item_id

),

DailyMovements AS (

    SELECT
        warehouse_id,
        item_id,
        movement_date,

        SUM(
            CASE
                WHEN direction = 'IN' THEN quantity
                ELSE -quantity
            END
        ) AS net_quantity

    FROM inventory.inventory_movements

    WHERE item_type = 'MATERIAL'
      AND movement_date >= '2025-01-01'
      AND movement_date < '2026-01-01'

    GROUP BY
        warehouse_id,
        item_id,
        movement_date

),

DailyInventory AS (

    SELECT
        ap.warehouse_id,
        ap.item_id,
        c.stock_date,

        CAST(
            COALESCE(ob.opening_quantity, 0)
            AS DECIMAL(28, 3)
        )

        +

        CAST(
            SUM(COALESCE(dm.net_quantity, 0)) OVER (
                PARTITION BY
                    ap.warehouse_id,
                    ap.item_id
                ORDER BY c.stock_date
                ROWS UNBOUNDED PRECEDING
            )
            AS DECIMAL(28, 3)
        ) AS closing_quantity

    FROM ActivePositions AS ap

    CROSS JOIN Calendar AS c

    LEFT JOIN OpeningBalances AS ob
        ON ap.warehouse_id = ob.warehouse_id
       AND ap.item_id = ob.item_id

    LEFT JOIN DailyMovements AS dm
        ON ap.warehouse_id = dm.warehouse_id
       AND ap.item_id = dm.item_id
       AND c.stock_date = dm.movement_date

),

StockoutDays AS (

    SELECT
        warehouse_id,
        item_id,
        stock_date,

        DATEADD(
            DAY,

            -CAST(
                ROW_NUMBER() OVER (
                    PARTITION BY warehouse_id, item_id
                    ORDER BY stock_date
                ) AS INT
            ),

            stock_date

        ) AS stockout_group

    FROM DailyInventory

    WHERE closing_quantity = 0

),

StockoutPeriods AS (

    SELECT
        warehouse_id,
        item_id,

        MIN(stock_date) AS stockout_start_date,

        MAX(stock_date) AS stockout_end_date,

        COUNT(*) AS stockout_days

    FROM StockoutDays

    GROUP BY
        warehouse_id,
        item_id,
        stockout_group

)

SELECT
    sp.warehouse_id,
    w.warehouse_name,

    sp.item_id AS material_id,
    m.material_name,

    sp.stockout_start_date,
    sp.stockout_end_date,
    sp.stockout_days,

    CASE
        WHEN sp.stockout_days >= 7 THEN 'Critical'
        WHEN sp.stockout_days >= 3 THEN 'High'
        ELSE 'Moderate'
    END AS stockout_severity,

    CASE
        WHEN sp.stockout_start_date = '2025-01-01'
            THEN 1
        ELSE 0
    END AS touches_period_start,

    CASE
        WHEN sp.stockout_end_date = '2025-12-31'
            THEN 1
        ELSE 0
    END AS touches_period_end

FROM StockoutPeriods AS sp

INNER JOIN master.warehouses AS w
    ON sp.warehouse_id = w.warehouse_id

INNER JOIN master.materials AS m
    ON sp.item_id = m.material_id

ORDER BY
    sp.stockout_days DESC,
    sp.warehouse_id,
    sp.item_id,
    sp.stockout_start_date

OPTION (MAXRECURSION 400);
GO


-- =============================================
-- Q20: RFM customer segmentation
-- =============================================

WITH CustomerMetrics AS (

    SELECT
        customer_id,

        MAX(invoice_date) AS last_purchase_date,

        DATEDIFF(
            DAY,
            MAX(invoice_date),
            CAST('2026-01-01' AS DATE)
        ) AS recency_days,

        COUNT(DISTINCT so_id) AS frequency,

        SUM(revenue_lkr) AS monetary_lkr

    FROM sales.sales_invoices

    WHERE invoice_date < '2026-01-01'

    GROUP BY customer_id

),

RFMScores AS (

    SELECT
        *,

        NTILE(5) OVER (
            ORDER BY recency_days DESC, customer_id
        ) AS recency_score,

        NTILE(5) OVER (
            ORDER BY frequency ASC, customer_id
        ) AS frequency_score,

        NTILE(5) OVER (
            ORDER BY monetary_lkr ASC, customer_id
        ) AS monetary_score

    FROM CustomerMetrics

),

RFMSegments AS (

    SELECT
        *,

        CONCAT(
            recency_score,
            frequency_score,
            monetary_score
        ) AS rfm_code,

        CASE

            WHEN recency_score >= 4
             AND frequency_score >= 4
             AND monetary_score >= 4
                THEN 'Champions'

            WHEN recency_score >= 3
             AND frequency_score >= 4
                THEN 'Loyal Customers'

            WHEN recency_score <= 2
             AND frequency_score >= 3
             AND monetary_score >= 3
                THEN 'At Risk'

            WHEN recency_score >= 4
             AND frequency_score <= 2
                THEN 'Promising Customers'

            WHEN recency_score <= 2
             AND frequency_score <= 2
                THEN 'Low Engagement'

            ELSE 'Regular Customers'

        END AS customer_rfm_segment

    FROM RFMScores

)

SELECT
    rfm.customer_id,
    c.customer_name,
    c.country,

    rfm.last_purchase_date,
    rfm.recency_days,
    rfm.frequency,
    rfm.monetary_lkr,

    rfm.recency_score,
    rfm.frequency_score,
    rfm.monetary_score,
    rfm.rfm_code,
    rfm.customer_rfm_segment

FROM RFMSegments AS rfm

INNER JOIN master.customers AS c
    ON rfm.customer_id = c.customer_id

ORDER BY
    rfm.monetary_lkr DESC,
    rfm.customer_id;
GO



-- =============================================
-- Q21: Recurring monthly budget overruns
-- =============================================

WITH MonthlyBudgets AS (

    SELECT
        factory_id,
        department,
        budget_month,

        CAST(
            SUM(budget_amount_lkr)
            AS DECIMAL(28, 2)
        ) AS budget_lkr

    FROM finance.department_budgets

    GROUP BY
        factory_id,
        department,
        budget_month

),

MonthlyExpenses AS (

    SELECT
        factory_id,
        department,

        DATEFROMPARTS(
            YEAR(expense_date),
            MONTH(expense_date),
            1
        ) AS expense_month,

        CAST(
            SUM(expense_amount_lkr)
            AS DECIMAL(28, 2)
        ) AS actual_lkr

    FROM finance.operating_expenses

    GROUP BY
        factory_id,
        department,
        DATEFROMPARTS(
            YEAR(expense_date),
            MONTH(expense_date),
            1
        )

),

BudgetPerformance AS (

    SELECT
        b.factory_id,
        b.department,
        b.budget_month,
        b.budget_lkr,

        COALESCE(e.actual_lkr, 0) AS actual_lkr,

        COALESCE(e.actual_lkr, 0) - b.budget_lkr
            AS variance_lkr

    FROM MonthlyBudgets AS b

    LEFT JOIN MonthlyExpenses AS e
        ON b.factory_id = e.factory_id
       AND b.department = e.department
       AND b.budget_month = e.expense_month

),

PreviousMonth AS (

    SELECT
        *,

        LAG(variance_lkr) OVER (
            PARTITION BY factory_id, department
            ORDER BY budget_month
        ) AS previous_variance_lkr,

        LAG(budget_month) OVER (
            PARTITION BY factory_id, department
            ORDER BY budget_month
        ) AS previous_budget_month

    FROM BudgetPerformance

)

SELECT
    pm.factory_id,
    f.factory_name,
    pm.department,
    pm.budget_month,

    pm.budget_lkr,
    pm.actual_lkr,
    pm.variance_lkr,
    pm.previous_variance_lkr,

    CAST(
        pm.variance_lkr * 100.0
        / NULLIF(pm.budget_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS budget_variance_pct

FROM PreviousMonth AS pm

INNER JOIN master.factories AS f
    ON pm.factory_id = f.factory_id

WHERE pm.variance_lkr > 0
  AND pm.previous_variance_lkr > 0

  AND DATEDIFF(
      MONTH,
      pm.previous_budget_month,
      pm.budget_month
  ) = 1

ORDER BY
    pm.variance_lkr DESC,
    pm.factory_id,
    pm.department,
    pm.budget_month;
GO

PRINT 'Advanced CTE analytics completed.';
GO


