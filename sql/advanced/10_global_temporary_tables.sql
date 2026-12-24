USE [IM_ERP];
GO

-- =============================================
-- Session A: Create the global temporary table
-- =============================================

IF OBJECT_ID(
    'tempdb..##IM_ProcurementDemo'
) IS NOT NULL

    THROW 50022,
        'Global demo table already exists.',
        1;


SELECT
    supplier_id,
    purchase_orders,
    procurement_value_lkr

INTO ##IM_ProcurementDemo

FROM reporting.fn_procurement_performance(
    '20250101',
    '20251231',
    NULL
);


SELECT
    @@SPID AS creator_session_id,

    COUNT_BIG(*) AS supplier_count,

    SUM(procurement_value_lkr)
        AS procurement_value_lkr

FROM ##IM_ProcurementDemo;
GO

-- =============================================
-- Session B: Execute in a separate query window
-- =============================================

/*

SELECT
    @@SPID AS reader_session_id,

    COUNT_BIG(*) AS supplier_count,

    SUM(procurement_value_lkr)
        AS procurement_value_lkr

FROM ##IM_ProcurementDemo;

*/

-- =============================================
-- Session A: Cleanup after demonstration
-- =============================================

/*

DROP TABLE IF EXISTS ##IM_ProcurementDemo;

*/

