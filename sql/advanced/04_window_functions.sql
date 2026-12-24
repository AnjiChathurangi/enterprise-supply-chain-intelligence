USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- Q22: Supplier price ranking
-- =============================================

WITH SupplierRanking AS (

    SELECT
        sm.material_id,
        sm.supplier_id,
        sm.unit_price_lkr,
        sm.lead_time_days,
        sm.is_preferred_supplier,
        s.delivery_reliability,

        DENSE_RANK() OVER (
            PARTITION BY sm.material_id
            ORDER BY sm.unit_price_lkr
        ) AS price_rank,

        ROW_NUMBER() OVER (
            PARTITION BY sm.material_id

            ORDER BY
                sm.unit_price_lkr,
                sm.lead_time_days,
                s.delivery_reliability DESC,
                sm.supplier_id

        ) AS selection_rank

    FROM master.supplier_materials AS sm

    INNER JOIN master.suppliers AS s
        ON sm.supplier_id = s.supplier_id

    WHERE sm.supplier_material_status = 'Active'
      AND s.supplier_status = 'Active'

)

SELECT
    sr.material_id,
    m.material_name,

    sr.supplier_id,
    s.supplier_name,

    sr.unit_price_lkr,
    sr.lead_time_days,
    sr.delivery_reliability,
    sr.is_preferred_supplier,

    sr.price_rank,
    sr.selection_rank,

    CASE
        WHEN sr.selection_rank = 1
            THEN 'Lowest Price Candidate'
        ELSE 'Alternative Supplier'
    END AS supplier_selection_status

FROM SupplierRanking AS sr

INNER JOIN master.materials AS m
    ON sr.material_id = m.material_id

INNER JOIN master.suppliers AS s
    ON sr.supplier_id = s.supplier_id

ORDER BY
    sr.material_id,
    sr.selection_rank;
GO

-- =============================================
-- Q23: Production line OEE ranking
-- =============================================

WITH LineMetrics AS
(
    SELECT
        po.factory_id,
        po.line_id,

        SUM(op.planned_minutes)
            AS total_planned_minutes,

        SUM(op.operating_minutes)
            AS total_operating_minutes,

        SUM(
            op.ideal_cycle_time_minutes
            * op.produced_quantity
        ) AS ideal_production_minutes,

        SUM(
            op.ideal_cycle_time_minutes
            * op.accepted_quantity
        ) AS productive_ideal_minutes,

        SUM(
            CAST(op.produced_quantity AS BIGINT)
        ) AS total_produced_quantity,

        SUM(
            CAST(op.accepted_quantity AS BIGINT)
        ) AS total_accepted_quantity

    FROM production.production_operations AS op

    INNER JOIN production.production_orders AS po
        ON op.production_order_id
           = po.production_order_id

    GROUP BY
        po.factory_id,
        po.line_id
),

LinePerformance AS
(
    SELECT
        lm.*,

        CAST(
            CAST(lm.total_operating_minutes AS FLOAT)
            / NULLIF(lm.total_planned_minutes, 0)
            * 100.0

            AS DECIMAL(19, 6)
        ) AS availability_pct,

        CAST(
            CAST(lm.ideal_production_minutes AS FLOAT)
            / NULLIF(lm.total_operating_minutes, 0)
            * 100.0

            AS DECIMAL(19, 6)
        ) AS performance_pct,

        CAST(
            CAST(lm.total_accepted_quantity AS FLOAT)
            / NULLIF(lm.total_produced_quantity, 0)
            * 100.0

            AS DECIMAL(19, 6)
        ) AS quality_pct,

        CAST(
            (
                CAST(
                    lm.ideal_production_minutes
                    AS FLOAT
                )
                / NULLIF(
                    lm.total_planned_minutes,
                    0
                )
            )
            *
            (
                CAST(
                    lm.total_accepted_quantity
                    AS FLOAT
                )
                / NULLIF(
                    lm.total_produced_quantity,
                    0
                )
            )
            * 100.0

            AS DECIMAL(19, 6)
        ) AS oee_pct

    FROM LineMetrics AS lm
)

SELECT
    lp.factory_id,
    f.factory_name,

    lp.line_id,
    pl.line_name,

    lp.total_planned_minutes,
    lp.total_operating_minutes,
    lp.ideal_production_minutes,
    lp.productive_ideal_minutes,
    lp.total_produced_quantity,
    lp.total_accepted_quantity,

    lp.availability_pct,
    lp.performance_pct,
    lp.quality_pct,
    lp.oee_pct,

    DENSE_RANK() OVER (
        PARTITION BY lp.factory_id
        ORDER BY lp.oee_pct DESC
    ) AS factory_rank

FROM LinePerformance AS lp

INNER JOIN master.factories AS f
    ON lp.factory_id = f.factory_id

INNER JOIN master.production_lines AS pl
    ON lp.line_id = pl.line_id

ORDER BY
    lp.factory_id,
    factory_rank,
    lp.line_id;
GO

-- =============================================
-- Q24: Consecutive late supplier deliveries
-- =============================================

WITH DeliveryPerformance AS (

    SELECT
        ibd_id,
        supplier_id,
        actual_delivery_date,
        expected_delivery_date,

        DATEDIFF(
            DAY,
            expected_delivery_date,
            actual_delivery_date
        ) AS delay_days,

        CASE
            WHEN actual_delivery_date > expected_delivery_date
                THEN 1
            ELSE 0
        END AS is_late

    FROM procurement.inbound_deliveries

    WHERE actual_delivery_date IS NOT NULL

),

PreviousDelivery AS (

    SELECT
        *,

        LAG(is_late) OVER (
            PARTITION BY supplier_id

            ORDER BY
                actual_delivery_date,
                ibd_id

        ) AS previous_is_late

    FROM DeliveryPerformance

),

StreakGroups AS (

    SELECT
        *,

        SUM(
            CASE
                WHEN is_late = 1
                 AND COALESCE(previous_is_late, 0) = 0
                    THEN 1
                ELSE 0
            END
        ) OVER (

            PARTITION BY supplier_id

            ORDER BY
                actual_delivery_date,
                ibd_id

            ROWS UNBOUNDED PRECEDING

        ) AS streak_group

    FROM PreviousDelivery

)

SELECT
    sg.supplier_id,
    s.supplier_name,

    MIN(sg.actual_delivery_date)
        AS streak_start_date,

    MAX(sg.actual_delivery_date)
        AS streak_end_date,

    COUNT(*) AS consecutive_late_deliveries,

    CAST(
        AVG(CAST(sg.delay_days AS DECIMAL(12, 4)))
        AS DECIMAL(12, 4)
    ) AS average_delay_days,

    MAX(sg.delay_days) AS maximum_delay_days

FROM StreakGroups AS sg

INNER JOIN master.suppliers AS s
    ON sg.supplier_id = s.supplier_id

WHERE sg.is_late = 1

GROUP BY
    sg.supplier_id,
    s.supplier_name,
    sg.streak_group

HAVING COUNT(*) >= 3

ORDER BY
    consecutive_late_deliveries DESC,
    maximum_delay_days DESC,
    sg.supplier_id;
GO


-- =============================================
-- Q25: Monthly procurement expenditure growth
-- =============================================

WITH MonthlyProcurement AS (

    SELECT
        DATEFROMPARTS(
            YEAR(order_date),
            MONTH(order_date),
            1
        ) AS order_month,

        COUNT(*) AS purchase_orders,

        CAST(
            SUM(order_amount_lkr)
            AS DECIMAL(28, 2)
        ) AS procurement_amount_lkr

    FROM procurement.purchase_orders

    GROUP BY
        DATEFROMPARTS(
            YEAR(order_date),
            MONTH(order_date),
            1
        )

),

MonthlyComparison AS (

    SELECT
        *,

        LAG(procurement_amount_lkr) OVER (
            ORDER BY order_month
        ) AS previous_month_amount_lkr,

        LAG(order_month) OVER (
            ORDER BY order_month
        ) AS previous_month

    FROM MonthlyProcurement

)

SELECT
    order_month,
    purchase_orders,
    procurement_amount_lkr,
    previous_month_amount_lkr,

    CASE
        WHEN DATEDIFF(MONTH, previous_month, order_month) = 1

        THEN procurement_amount_lkr
             - previous_month_amount_lkr

    END AS monthly_change_lkr,

    CASE
        WHEN DATEDIFF(MONTH, previous_month, order_month) = 1

        THEN CAST(
            (
                procurement_amount_lkr
                - previous_month_amount_lkr
            ) * 100.0
            / NULLIF(previous_month_amount_lkr, 0)
            AS DECIMAL(19, 4)
        )

    END AS monthly_growth_pct

FROM MonthlyComparison

ORDER BY order_month;
GO


-- =============================================
-- Q26: Supplier expenditure concentration
-- =============================================

WITH SupplierSpend AS (

    SELECT
        supplier_id,

        COUNT(*) AS purchase_orders,

        CAST(
            SUM(order_amount_lkr)
            AS DECIMAL(28, 2)
        ) AS supplier_spend_lkr

    FROM procurement.purchase_orders

    GROUP BY supplier_id

),

SpendDistribution AS (

    SELECT
        *,

        SUM(supplier_spend_lkr) OVER ()
            AS total_spend_lkr,

        SUM(supplier_spend_lkr) OVER (

            ORDER BY
                supplier_spend_lkr DESC,
                supplier_id

            ROWS UNBOUNDED PRECEDING

        ) AS cumulative_spend_lkr

    FROM SupplierSpend

)

SELECT
    sd.supplier_id,
    s.supplier_name,

    sd.purchase_orders,
    sd.supplier_spend_lkr,

    CAST(
        sd.supplier_spend_lkr * 100.0
        / NULLIF(sd.total_spend_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS spend_share_pct,

    CAST(
        sd.cumulative_spend_lkr * 100.0
        / NULLIF(sd.total_spend_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS cumulative_spend_pct,

    CASE

        WHEN CAST(
            sd.cumulative_spend_lkr
            AS DECIMAL(28, 2)
        ) - sd.supplier_spend_lkr

        < CAST(
            sd.total_spend_lkr
            AS DECIMAL(28, 2)
        ) * 0.80

            THEN 'Core Spend Supplier'

        ELSE 'Other Supplier'

    END AS supplier_spend_segment

FROM SpendDistribution AS sd

INNER JOIN master.suppliers AS s
    ON sd.supplier_id = s.supplier_id

ORDER BY
    sd.supplier_spend_lkr DESC,
    sd.supplier_id;
GO


-- =============================================
-- Q27: Rolling 30-day material consumption
-- =============================================

WITH Calendar AS (

    SELECT CAST('2024-12-03' AS DATE) AS consumption_date

    UNION ALL

    SELECT DATEADD(DAY, 1, consumption_date)

    FROM Calendar

    WHERE consumption_date < '2025-12-31'

),

MaterialPositions AS (

    SELECT DISTINCT
        warehouse_id,
        material_id

    FROM inventory.inventory_policies

    WHERE policy_status = 'Active'
      AND effective_date <= '2025-01-01'

),

DailyConsumption AS (

    SELECT
        warehouse_id,
        material_id,
        consumption_date,

        SUM(consumed_quantity)
            AS daily_consumption

    FROM production.material_consumption

    WHERE consumption_date >= '2024-12-03'
      AND consumption_date < '2026-01-01'

    GROUP BY
        warehouse_id,
        material_id,
        consumption_date

),

CompleteDailySeries AS (

    SELECT
        mp.warehouse_id,
        mp.material_id,
        c.consumption_date,

        COALESCE(dc.daily_consumption, 0)
            AS daily_consumption

    FROM MaterialPositions AS mp

    CROSS JOIN Calendar AS c

    LEFT JOIN DailyConsumption AS dc
        ON mp.warehouse_id = dc.warehouse_id
       AND mp.material_id = dc.material_id
       AND c.consumption_date = dc.consumption_date

),

RollingConsumption AS (

    SELECT
        *,

        SUM(daily_consumption) OVER (

            PARTITION BY
                warehouse_id,
                material_id

            ORDER BY consumption_date

            ROWS BETWEEN 29 PRECEDING
                     AND CURRENT ROW

        ) AS rolling_30_day_consumption,

        COUNT(*) OVER (

            PARTITION BY
                warehouse_id,
                material_id

            ORDER BY consumption_date

            ROWS BETWEEN 29 PRECEDING
                     AND CURRENT ROW

        ) AS window_days

    FROM CompleteDailySeries

)

SELECT
    rc.warehouse_id,
    rc.material_id,
    m.material_name,
    m.unit_of_measure,

    rc.consumption_date,
    rc.daily_consumption,
    rc.rolling_30_day_consumption,
    rc.window_days,

    CAST(
        rc.rolling_30_day_consumption / 30.0
        AS DECIMAL(19, 4)
    ) AS average_daily_consumption

FROM RollingConsumption AS rc

INNER JOIN master.materials AS m
    ON rc.material_id = m.material_id

WHERE rc.consumption_date >= '2025-01-01'

ORDER BY
    rc.warehouse_id,
    rc.material_id,
    rc.consumption_date

OPTION (MAXRECURSION 400);
GO


-- =============================================
-- Q28: Rolling factory OEE performance
-- =============================================

WITH MonthlyProduction AS
(
    SELECT
        po.factory_id,

        DATEFROMPARTS(
            YEAR(op.operation_date),
            MONTH(op.operation_date),
            1
        ) AS production_month,

        SUM(op.planned_minutes)
            AS planned_minutes,

        SUM(op.operating_minutes)
            AS operating_minutes,

        SUM(
            op.ideal_cycle_time_minutes
            * op.produced_quantity
        ) AS ideal_production_minutes,

        SUM(
            op.ideal_cycle_time_minutes
            * op.accepted_quantity
        ) AS productive_ideal_minutes,

        SUM(CAST(op.produced_quantity AS BIGINT))
            AS produced_quantity,

        SUM(CAST(op.accepted_quantity AS BIGINT))
            AS accepted_quantity

    FROM production.production_operations AS op

    INNER JOIN production.production_orders AS po
        ON op.production_order_id
           = po.production_order_id

    GROUP BY
        po.factory_id,

        DATEFROMPARTS(
            YEAR(op.operation_date),
            MONTH(op.operation_date),
            1
        )
),

RollingMetrics AS
(
    SELECT
        *,

        COUNT(*) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS window_months,

        SUM(planned_minutes) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_planned_minutes,

        SUM(operating_minutes) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_operating_minutes,

        SUM(ideal_production_minutes) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_ideal_production_minutes,

        SUM(produced_quantity) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_produced_quantity,

        SUM(accepted_quantity) OVER (
            PARTITION BY factory_id
            ORDER BY production_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS rolling_accepted_quantity

    FROM MonthlyProduction
)

SELECT
    rm.factory_id,
    f.factory_name,
    rm.production_month,

    rm.planned_minutes,
    rm.operating_minutes,
    rm.ideal_production_minutes,
    rm.productive_ideal_minutes,
    rm.produced_quantity,
    rm.accepted_quantity,

    CAST(
        CAST(rm.operating_minutes AS FLOAT)
        / NULLIF(rm.planned_minutes, 0)
        * 100.0

        AS DECIMAL(19, 6)
    ) AS availability_pct,

    CAST(
        CAST(rm.ideal_production_minutes AS FLOAT)
        / NULLIF(rm.operating_minutes, 0)
        * 100.0

        AS DECIMAL(19, 6)
    ) AS performance_pct,

    CAST(
        CAST(rm.accepted_quantity AS FLOAT)
        / NULLIF(rm.produced_quantity, 0)
        * 100.0

        AS DECIMAL(19, 6)
    ) AS quality_pct,

    CAST(
        (
            CAST(rm.ideal_production_minutes AS FLOAT)
            / NULLIF(rm.planned_minutes, 0)
        )
        *
        (
            CAST(rm.accepted_quantity AS FLOAT)
            / NULLIF(rm.produced_quantity, 0)
        )
        * 100.0

        AS DECIMAL(19, 6)
    ) AS monthly_oee_pct,

    CASE

        WHEN rm.window_months = 3

        THEN CAST(
            (
                CAST(
                    rm.rolling_ideal_production_minutes
                    AS FLOAT
                )
                / NULLIF(rm.rolling_planned_minutes, 0)
            )
            *
            (
                CAST(
                    rm.rolling_accepted_quantity
                    AS FLOAT
                )
                / NULLIF(rm.rolling_produced_quantity, 0)
            )
            * 100.0

            AS DECIMAL(19, 6)
        )

        ELSE NULL

    END AS rolling_3_month_oee_pct

FROM RollingMetrics AS rm

INNER JOIN master.factories AS f
    ON rm.factory_id = f.factory_id

ORDER BY
    rm.factory_id,
    rm.production_month;
GO


-- =============================================
-- Q29: Customer purchasing intervals
-- =============================================

WITH OrderSequence AS (

    SELECT
        so_id,
        customer_id,
        order_date,
        order_amount_lkr,

        ROW_NUMBER() OVER (

            PARTITION BY customer_id

            ORDER BY
                order_date,
                so_id

        ) AS customer_order_number,

        LAG(order_date) OVER (

            PARTITION BY customer_id

            ORDER BY
                order_date,
                so_id

        ) AS previous_order_date,

        LEAD(order_date) OVER (

            PARTITION BY customer_id

            ORDER BY
                order_date,
                so_id

        ) AS next_order_date

    FROM sales.sales_orders

)

SELECT
    os.customer_id,
    c.customer_name,

    os.so_id,
    os.customer_order_number,
    os.order_date,
    os.order_amount_lkr,

    os.previous_order_date,
    os.next_order_date,

    DATEDIFF(
        DAY,
        os.previous_order_date,
        os.order_date
    ) AS days_since_previous_order,

    DATEDIFF(
        DAY,
        os.order_date,
        os.next_order_date
    ) AS days_until_next_order

FROM OrderSequence AS os

INNER JOIN master.customers AS c
    ON os.customer_id = c.customer_id

ORDER BY
    os.customer_id,
    os.customer_order_number;
GO


-- =============================================
-- Q30: Revenue trends and year-over-year growth
-- =============================================

WITH MonthlyRevenue AS (

    SELECT
        DATEFROMPARTS(
            YEAR(invoice_date),
            MONTH(invoice_date),
            1
        ) AS revenue_month,

        CAST(
            SUM(revenue_lkr)
            AS DECIMAL(28, 2)
        ) AS revenue_lkr

    FROM sales.sales_invoices

    GROUP BY
        DATEFROMPARTS(
            YEAR(invoice_date),
            MONTH(invoice_date),
            1
        )

),

RevenueTrends AS (

    SELECT
        *,

        SUM(revenue_lkr) OVER (

            ORDER BY revenue_month

            ROWS BETWEEN 2 PRECEDING
                     AND CURRENT ROW

        ) AS rolling_3_month_revenue_lkr,

        COUNT(*) OVER (

            ORDER BY revenue_month

            ROWS BETWEEN 2 PRECEDING
                     AND CURRENT ROW

        ) AS window_months,

        LAG(revenue_month, 2) OVER (
            ORDER BY revenue_month
        ) AS window_start_month,

        LAG(revenue_lkr, 12) OVER (
            ORDER BY revenue_month
        ) AS previous_year_revenue_lkr,

        LAG(revenue_month, 12) OVER (
            ORDER BY revenue_month
        ) AS previous_year_month

    FROM MonthlyRevenue

)

SELECT
    revenue_month,
    revenue_lkr,

    CASE
        WHEN window_months = 3
         AND DATEDIFF(
             MONTH,
             window_start_month,
             revenue_month
         ) = 2

        THEN rolling_3_month_revenue_lkr

    END AS rolling_3_month_revenue_lkr,

    previous_year_revenue_lkr,

    CASE

        WHEN DATEDIFF(
            MONTH,
            previous_year_month,
            revenue_month
        ) = 12

        THEN revenue_lkr - previous_year_revenue_lkr

    END AS yoy_revenue_change_lkr,

    CASE

        WHEN DATEDIFF(
            MONTH,
            previous_year_month,
            revenue_month
        ) = 12

        THEN CAST(
            (
                revenue_lkr
                - previous_year_revenue_lkr
            ) * 100.0
            / NULLIF(previous_year_revenue_lkr, 0)
            AS DECIMAL(19, 4)
        )

    END AS yoy_growth_pct

FROM RevenueTrends

ORDER BY revenue_month;
GO


-- =============================================
-- Q31: Cumulative annual financial performance
-- =============================================

WITH MonthlyFinancials AS (

    SELECT
        YEAR(invoice_date) AS fiscal_year,

        DATEFROMPARTS(
            YEAR(invoice_date),
            MONTH(invoice_date),
            1
        ) AS revenue_month,

        CAST(
            SUM(revenue_lkr)
            AS DECIMAL(28, 2)
        ) AS revenue_lkr,

        CAST(
            SUM(cogs_lkr)
            AS DECIMAL(28, 2)
        ) AS cogs_lkr,

        CAST(
            SUM(gross_profit_lkr)
            AS DECIMAL(28, 2)
        ) AS gross_profit_lkr

    FROM sales.sales_invoices

    GROUP BY
        YEAR(invoice_date),
        DATEFROMPARTS(
            YEAR(invoice_date),
            MONTH(invoice_date),
            1
        )

),

CumulativeFinancials AS (

    SELECT
        *,

        SUM(revenue_lkr) OVER (

            PARTITION BY fiscal_year
            ORDER BY revenue_month

            ROWS UNBOUNDED PRECEDING

        ) AS ytd_revenue_lkr,

        SUM(cogs_lkr) OVER (

            PARTITION BY fiscal_year
            ORDER BY revenue_month

            ROWS UNBOUNDED PRECEDING

        ) AS ytd_cogs_lkr,

        SUM(gross_profit_lkr) OVER (

            PARTITION BY fiscal_year
            ORDER BY revenue_month

            ROWS UNBOUNDED PRECEDING

        ) AS ytd_gross_profit_lkr

    FROM MonthlyFinancials

)

SELECT
    fiscal_year,
    revenue_month,

    revenue_lkr,
    cogs_lkr,
    gross_profit_lkr,

    ytd_revenue_lkr,
    ytd_cogs_lkr,
    ytd_gross_profit_lkr,

    CAST(
        ytd_gross_profit_lkr * 100.0
        / NULLIF(ytd_revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS ytd_gross_margin_pct

FROM CumulativeFinancials

ORDER BY
    fiscal_year,
    revenue_month;
GO

PRINT 'Advanced window function analytics completed.';
GO


