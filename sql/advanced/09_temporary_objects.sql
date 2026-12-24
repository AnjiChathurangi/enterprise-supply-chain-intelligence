USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- T01: Procurement staging using SELECT INTO
-- =============================================

DROP TABLE IF EXISTS #ProcurementStage;

SELECT
    po.po_id,
    po.supplier_id,
    po.warehouse_id,
    po.order_date,
    po.expected_delivery_date,
    po.order_amount_lkr,
    po.po_status

INTO #ProcurementStage

FROM procurement.purchase_orders AS po

WHERE po.order_date >= '20250101'
  AND po.order_date < '20260101';

SELECT
    COUNT_BIG(*) AS staged_purchase_orders,

    COUNT(DISTINCT supplier_id)
        AS participating_suppliers,

    SUM(order_amount_lkr)
        AS staged_procurement_value_lkr

FROM #ProcurementStage;
GO


-- =============================================
-- T02: Index temporary procurement records
-- =============================================

CREATE UNIQUE CLUSTERED INDEX
    IX_ProcurementStage_PO

ON #ProcurementStage (
    po_id
);

CREATE NONCLUSTERED INDEX
    IX_ProcurementStage_Supplier_Date

ON #ProcurementStage (
    supplier_id,
    order_date
)

INCLUDE (
    order_amount_lkr,
    warehouse_id
);

SELECT
    i.name AS index_name,
    i.type_desc,
    i.is_unique

FROM tempdb.sys.indexes AS i

WHERE i.object_id =
    OBJECT_ID('tempdb..#ProcurementStage')

ORDER BY i.index_id;
GO


-- =============================================
-- T03: Reusable procurement staging analysis
-- =============================================

-- Supplier expenditure

SELECT
    p.supplier_id,
    s.supplier_name,

    COUNT_BIG(*) AS purchase_orders,

    SUM(p.order_amount_lkr)
        AS procurement_value_lkr,

    reporting.fn_safe_percentage(

        SUM(p.order_amount_lkr),

        (
            SELECT SUM(order_amount_lkr)
            FROM #ProcurementStage
        )

    ) AS procurement_share_pct

FROM #ProcurementStage AS p

INNER JOIN master.suppliers AS s
    ON p.supplier_id = s.supplier_id

GROUP BY
    p.supplier_id,
    s.supplier_name

ORDER BY procurement_value_lkr DESC;


-- Monthly expenditure

SELECT
    DATEFROMPARTS(
        YEAR(order_date),
        MONTH(order_date),
        1
    ) AS reporting_month,

    COUNT_BIG(*) AS purchase_orders,

    SUM(order_amount_lkr)
        AS procurement_value_lkr

FROM #ProcurementStage

GROUP BY
    DATEFROMPARTS(
        YEAR(order_date),
        MONTH(order_date),
        1
    )

ORDER BY reporting_month;


-- Warehouse expenditure

SELECT
    p.warehouse_id,
    w.warehouse_name,

    COUNT_BIG(*) AS purchase_orders,

    SUM(p.order_amount_lkr)
        AS procurement_value_lkr

FROM #ProcurementStage AS p

INNER JOIN master.warehouses AS w
    ON p.warehouse_id = w.warehouse_id

GROUP BY
    p.warehouse_id,
    w.warehouse_name

ORDER BY procurement_value_lkr DESC;
GO


-- =============================================
-- T04: Explicit staging table and INSERT SELECT
-- =============================================

DROP TABLE IF EXISTS #SupplierPerformance;

CREATE TABLE #SupplierPerformance
(
    supplier_id VARCHAR(30) NOT NULL PRIMARY KEY,

    purchase_orders BIGINT NOT NULL
        CHECK (purchase_orders >= 0),

    procurement_value_lkr DECIMAL(28, 2) NOT NULL
        CHECK (procurement_value_lkr >= 0),

    completed_deliveries BIGINT NOT NULL
        CHECK (completed_deliveries >= 0),

    on_time_deliveries BIGINT NOT NULL,

    on_time_delivery_pct DECIMAL(19, 6) NULL,

    CHECK (
        on_time_deliveries >= 0
        AND on_time_deliveries <= completed_deliveries
    ),

    CHECK (
        on_time_delivery_pct BETWEEN 0 AND 100
    )
);

INSERT INTO #SupplierPerformance
(
    supplier_id,
    purchase_orders,
    procurement_value_lkr,
    completed_deliveries,
    on_time_deliveries,
    on_time_delivery_pct
)

SELECT
    supplier_id,
    purchase_orders,
    procurement_value_lkr,
    completed_deliveries,
    on_time_deliveries,
    on_time_delivery_pct

FROM reporting.fn_procurement_performance(
    '20250101',
    '20251231',
    NULL
);

SELECT *

FROM #SupplierPerformance

ORDER BY procurement_value_lkr DESC;
GO


-- =============================================
-- T05: Supplier classification using table variable
-- =============================================

DECLARE @SupplierRules TABLE
(
    rule_id INT NOT NULL PRIMARY KEY,

    performance_category VARCHAR(30) NOT NULL,

    minimum_pct DECIMAL(19, 6) NOT NULL,

    maximum_pct DECIMAL(19, 6) NOT NULL,

    CHECK (minimum_pct < maximum_pct)
);

INSERT INTO @SupplierRules
(
    rule_id,
    performance_category,
    minimum_pct,
    maximum_pct
)

VALUES
    (1, 'Critical', 0, 70),
    (2, 'Needs Improvement', 70, 85),
    (3, 'Meeting Target', 85, 95),
    (4, 'Excellent', 95, 101);


SELECT
    p.supplier_id,
    s.supplier_name,

    p.purchase_orders,
    p.procurement_value_lkr,

    p.on_time_delivery_pct,

    COALESCE(
        r.performance_category,
        'Insufficient Data'
    ) AS performance_category

FROM #SupplierPerformance AS p

INNER JOIN master.suppliers AS s
    ON p.supplier_id = s.supplier_id

LEFT JOIN @SupplierRules AS r

    ON p.on_time_delivery_pct >= r.minimum_pct

   AND p.on_time_delivery_pct < r.maximum_pct

ORDER BY
    p.on_time_delivery_pct,
    p.supplier_id;


-- Classification summary

SELECT
    COALESCE(
        r.performance_category,
        'Insufficient Data'
    ) AS performance_category,

    COUNT_BIG(*) AS supplier_count,

    SUM(p.procurement_value_lkr)
        AS procurement_value_lkr

FROM #SupplierPerformance AS p

LEFT JOIN @SupplierRules AS r

    ON p.on_time_delivery_pct >= r.minimum_pct

   AND p.on_time_delivery_pct < r.maximum_pct

GROUP BY
    COALESCE(
        r.performance_category,
        'Insufficient Data'
    )

ORDER BY supplier_count DESC;
GO


-- =============================================
-- T06: Temporary staging reconciliation
-- =============================================

DECLARE @SourceCount BIGINT;
DECLARE @StageCount BIGINT;

DECLARE @SourceValue DECIMAL(28, 2);
DECLARE @StageValue DECIMAL(28, 2);

SELECT
    @SourceCount = COUNT_BIG(*),

    @SourceValue = SUM(order_amount_lkr)

FROM procurement.purchase_orders

WHERE order_date >= '20250101'
  AND order_date < '20260101';


SELECT
    @StageCount = COUNT_BIG(*),

    @StageValue = SUM(order_amount_lkr)

FROM #ProcurementStage;


IF @SourceCount <> @StageCount
   OR @SourceValue <> @StageValue

    THROW 50020,
        'Procurement staging reconciliation failed.',
        1;


IF EXISTS
(
    SELECT
        supplier_id,
        purchase_orders,
        procurement_value_lkr,
        completed_deliveries,
        on_time_deliveries,
        on_time_delivery_pct

    FROM #SupplierPerformance

    EXCEPT

    SELECT
        supplier_id,
        purchase_orders,
        procurement_value_lkr,
        completed_deliveries,
        on_time_deliveries,
        on_time_delivery_pct

    FROM reporting.fn_procurement_performance(
        '20250101',
        '20251231',
        NULL
    )
)

OR EXISTS
(
    SELECT
        supplier_id,
        purchase_orders,
        procurement_value_lkr,
        completed_deliveries,
        on_time_deliveries,
        on_time_delivery_pct

    FROM reporting.fn_procurement_performance(
        '20250101',
        '20251231',
        NULL
    )

    EXCEPT

    SELECT
        supplier_id,
        purchase_orders,
        procurement_value_lkr,
        completed_deliveries,
        on_time_deliveries,
        on_time_delivery_pct

    FROM #SupplierPerformance
)

    THROW 50021,
        'Supplier performance staging mismatch.',
        1;


SELECT
    @SourceCount AS source_records,

    @StageCount AS staged_records,

    @SourceValue AS source_value_lkr,

    @StageValue AS staged_value_lkr,

    @StageValue - @SourceValue
        AS value_difference_lkr,

    'PASS' AS reconciliation_status;
GO

DROP TABLE IF EXISTS #SupplierPerformance;
DROP TABLE IF EXISTS #ProcurementStage;
GO

PRINT 'All 6 temporary object demonstrations completed.';
GO


