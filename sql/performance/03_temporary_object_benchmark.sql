USE [IM_ERP];
GO

SET NOCOUNT ON;

-- Warm the relevant source data.

DECLARE @Warmup BIGINT;

SELECT @Warmup = COUNT_BIG(*)

FROM procurement.purchase_orders

WHERE order_date >= '20250101'
  AND order_date < '20260101';
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;
GO

-- =============================================
-- B01: Common table expression
-- =============================================

PRINT 'B01: CTE';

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

    COUNT_BIG(*) AS purchase_orders,

    SUM(order_amount_lkr)
        AS procurement_value_lkr

FROM ProcurementStage

GROUP BY supplier_id

HAVING COUNT_BIG(*) >= 10

ORDER BY supplier_id;
GO

-- =============================================
-- B02: Temporary table creation and indexing
-- =============================================

PRINT 'B02: Temporary table preparation';

DROP TABLE IF EXISTS #BenchmarkProcurement;

SELECT
    supplier_id,
    order_amount_lkr

INTO #BenchmarkProcurement

FROM procurement.purchase_orders

WHERE order_date >= '20250101'
  AND order_date < '20260101';

CREATE CLUSTERED INDEX
    IX_BenchmarkProcurement_Supplier

ON #BenchmarkProcurement (
    supplier_id
);

PRINT 'B02: Temporary table aggregation';

SELECT
    supplier_id,

    COUNT_BIG(*) AS purchase_orders,

    SUM(order_amount_lkr)
        AS procurement_value_lkr

FROM #BenchmarkProcurement

GROUP BY supplier_id

HAVING COUNT_BIG(*) >= 10

ORDER BY supplier_id;
GO

-- =============================================
-- B03: Table variable
-- =============================================

PRINT 'B03: Table variable preparation';

DECLARE @BenchmarkProcurement TABLE
(
    supplier_id VARCHAR(30) NOT NULL,

    order_amount_lkr DECIMAL(19, 2) NOT NULL
);

INSERT INTO @BenchmarkProcurement
(
    supplier_id,
    order_amount_lkr
)

SELECT
    supplier_id,
    order_amount_lkr

FROM procurement.purchase_orders

WHERE order_date >= '20250101'
  AND order_date < '20260101';


PRINT 'B03: Table variable aggregation';

SELECT
    supplier_id,

    COUNT_BIG(*) AS purchase_orders,

    SUM(order_amount_lkr)
        AS procurement_value_lkr

FROM @BenchmarkProcurement

GROUP BY supplier_id

HAVING COUNT_BIG(*) >= 10

ORDER BY supplier_id;
GO

DROP TABLE IF EXISTS #BenchmarkProcurement;
GO

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
GO

PRINT 'Temporary object benchmark completed.';
GO