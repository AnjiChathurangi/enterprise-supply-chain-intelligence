USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- OF01: Full historical order cohort
-- =============================================

SELECT TOP (20) *

FROM reporting.fn_order_fulfillment
(
    '20230101',
    '20251231',
    '20251231',
    NULL
)

ORDER BY order_date, so_id;


-- =============================================
-- OF02: Enterprise fulfillment reconciliation
-- =============================================

SELECT
    COUNT_BIG(*) AS sales_orders,

    SUM(ordered_quantity)
        AS ordered_quantity,

    SUM(dispatched_quantity)
        AS dispatched_quantity,

    SUM(delivered_quantity)
        AS delivered_quantity,

    SUM(outstanding_quantity)
        AS outstanding_quantity,

    SUM(undelivered_quantity)
        AS undelivered_quantity,

    SUM(in_transit_quantity)
        AS in_transit_quantity,

    SUM(overdue_quantity)
        AS overdue_quantity,

    SUM(CAST(otif_eligible AS BIGINT))
        AS otif_eligible_orders,

    SUM(CAST(otif_pass AS BIGINT))
        AS otif_passed_orders,

    reporting.fn_safe_percentage
    (
        SUM(CAST(otif_pass AS BIGINT)),

        SUM(CAST(otif_eligible AS BIGINT))

    ) AS otif_pct

FROM reporting.fn_order_fulfillment
(
    '20230101',
    '20251231',
    '20251231',
    NULL
);


-- =============================================
-- OF03: Selected customer
-- =============================================

SELECT *

FROM reporting.fn_order_fulfillment
(
    '20250101',
    '20251231',
    '20251231',
    'CUS001'
)

ORDER BY order_date, so_id;


-- =============================================
-- OF04: Historical cutoff comparison
-- =============================================

WITH ReportingDates AS
(
    SELECT CAST('20250331' AS DATE) AS cutoff_date

    UNION ALL

    SELECT CAST('20250630' AS DATE)

    UNION ALL

    SELECT CAST('20250930' AS DATE)

    UNION ALL

    SELECT CAST('20251231' AS DATE)
)

SELECT
    rd.cutoff_date,

    COUNT_BIG(*) AS sales_orders,

    SUM(f.ordered_quantity)
        AS ordered_quantity,

    SUM(f.dispatched_quantity)
        AS dispatched_quantity,

    SUM(f.delivered_quantity)
        AS delivered_quantity,

    SUM(f.undelivered_quantity)
        AS undelivered_quantity

FROM ReportingDates AS rd

CROSS APPLY reporting.fn_order_fulfillment
(
    '20250101',
    '20250331',
    rd.cutoff_date,
    NULL
) AS f

GROUP BY rd.cutoff_date

ORDER BY rd.cutoff_date;


-- =============================================
-- OF05: Customer-level OTIF performance
-- =============================================

SELECT
    customer_id,
    customer_name,

    COUNT_BIG(*) AS sales_orders,

    SUM(CAST(otif_eligible AS BIGINT))
        AS eligible_orders,

    SUM(
        CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
    ) AS passed_orders,

    reporting.fn_safe_percentage
    (
        SUM(
            CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
        ),

        SUM(CAST(otif_eligible AS BIGINT))

    ) AS otif_pct

FROM reporting.fn_order_fulfillment
(
    '20250101',
    '20251231',
    '20251231',
    NULL
)

GROUP BY
    customer_id,
    customer_name

ORDER BY otif_pct DESC;


-- =============================================
-- OF06: Invalid date range
-- =============================================

SELECT COUNT_BIG(*) AS invalid_range_records

FROM reporting.fn_order_fulfillment
(
    '20251231',
    '20250101',
    '20251231',
    NULL
);


PRINT 'All 6 order fulfillment demonstrations completed.';
GO