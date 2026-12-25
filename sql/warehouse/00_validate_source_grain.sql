USE [IM_ERP];
GO

SET NOCOUNT ON;

DECLARE @GrainValidation TABLE
(
    FactTable VARCHAR(100),
    SourceRecords BIGINT,
    DistinctGrainRecords BIGINT
);

-- Procurement

INSERT INTO @GrainValidation
SELECT
    'PurchaseOrder',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT po_item_id)
FROM procurement.purchase_order_items;

INSERT INTO @GrainValidation
SELECT
    'InboundDelivery',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT ibd_id)
FROM procurement.inbound_deliveries;

INSERT INTO @GrainValidation
SELECT
    'GoodsReceipt',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT grn_item_id)
FROM procurement.goods_receipt_items;


-- Inventory

INSERT INTO @GrainValidation
SELECT
    'InventoryMovement',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT movement_id)
FROM inventory.inventory_movements;

INSERT INTO @GrainValidation
SELECT
    'InventorySnapshot',
    (
        SELECT COUNT_BIG(*)
        FROM inventory.inventory_snapshots
    ),
    COUNT_BIG(*)
FROM
(
    SELECT
        snapshot_date,
        warehouse_id,
        item_type,
        item_id
    FROM inventory.inventory_snapshots
    GROUP BY
        snapshot_date,
        warehouse_id,
        item_type,
        item_id
) AS SnapshotGrain;

INSERT INTO @GrainValidation
SELECT
    'InventoryPolicy',
    (
        SELECT COUNT_BIG(*)
        FROM inventory.inventory_policies
    ),
    COUNT_BIG(*)
FROM
(
    SELECT
        warehouse_id,
        material_id,
        effective_date
    FROM inventory.inventory_policies
    GROUP BY
        warehouse_id,
        material_id,
        effective_date
) AS PolicyGrain;


-- Production

INSERT INTO @GrainValidation
SELECT
    'ProductionPlan',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT plan_id)
FROM production.production_plans;

INSERT INTO @GrainValidation
SELECT
    'ProductionOrder',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT production_order_id)
FROM production.production_orders;

INSERT INTO @GrainValidation
SELECT
    'ProductionOperation',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT operation_id)
FROM production.production_operations;

INSERT INTO @GrainValidation
SELECT
    'MaterialConsumption',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT consumption_id)
FROM production.material_consumption;


-- Quality

INSERT INTO @GrainValidation
SELECT
    'QualityInspection',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT inspection_id)
FROM quality.quality_inspections;

INSERT INTO @GrainValidation
SELECT
    'QualityDefect',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT defect_id)
FROM quality.quality_defects;


-- Sales

INSERT INTO @GrainValidation
SELECT
    'SalesOrder',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT sales_order_item_id)
FROM sales.sales_order_items;

INSERT INTO @GrainValidation
SELECT
    'SalesInvoice',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT invoice_id)
FROM sales.sales_invoices;


-- Logistics

INSERT INTO @GrainValidation
SELECT
    'OutboundDelivery',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT obd_item_id)
FROM logistics.outbound_delivery_items;

INSERT INTO @GrainValidation
SELECT
    'Shipment',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT shipment_id)
FROM logistics.shipments;


-- Finance

INSERT INTO @GrainValidation
SELECT
    'OperatingExpense',
    COUNT_BIG(*),
    COUNT_BIG(DISTINCT expense_id)
FROM finance.operating_expenses;

INSERT INTO @GrainValidation
SELECT
    'DepartmentBudget',
    (
        SELECT COUNT_BIG(*)
        FROM finance.department_budgets
    ),
    COUNT_BIG(*)
FROM
(
    SELECT
        factory_id,
        department,
        expense_category,
        budget_month,
        budget_version
    FROM finance.department_budgets
    GROUP BY
        factory_id,
        department,
        expense_category,
        budget_month,
        budget_version
) AS BudgetGrain;


-- Detailed validation results

SELECT
    FactTable,
    SourceRecords,
    DistinctGrainRecords,

    SourceRecords - DistinctGrainRecords
        AS DuplicateGrainRecords,

    CASE
        WHEN SourceRecords = DistinctGrainRecords
        THEN 'PASS'
        ELSE 'FAIL'
    END AS ValidationStatus

FROM @GrainValidation

ORDER BY FactTable;


-- Summary

SELECT
    COUNT(*) AS FactTables,

    SUM(SourceRecords)
        AS ExpectedFactRecords,

    SUM(DistinctGrainRecords)
        AS DistinctGrainRecords,

    SUM(SourceRecords - DistinctGrainRecords)
        AS DuplicateGrainRecords,

    SUM(
        CASE
            WHEN SourceRecords = DistinctGrainRecords
            THEN 1 ELSE 0
        END
    ) AS PassedChecks,

    SUM(
        CASE
            WHEN SourceRecords <> DistinctGrainRecords
            THEN 1 ELSE 0
        END
    ) AS FailedChecks

FROM @GrainValidation;


-- Stop execution if a proposed grain is invalid

IF EXISTS
(
    SELECT 1
    FROM @GrainValidation
    WHERE SourceRecords <> DistinctGrainRecords
)
BEGIN
    THROW 50200,
        'Warehouse source grain validation failed.',
        1;
END;


-- Verify invoice-to-product mapping

RAISERROR(
    'Validating invoice-to-product mapping...',
    0, 1
) WITH NOWAIT;

DROP TABLE IF EXISTS #DeliveryProductMapping;

SELECT
    obd_id,
    COUNT(DISTINCT product_id) AS ProductCount
INTO #DeliveryProductMapping
FROM logistics.outbound_delivery_items
GROUP BY obd_id;

CREATE UNIQUE CLUSTERED INDEX
    IX_DeliveryProductMapping
ON #DeliveryProductMapping (obd_id);

DECLARE @InvalidInvoiceMappings BIGINT;

SELECT
    @InvalidInvoiceMappings = COUNT_BIG(*)
FROM sales.sales_invoices AS si

LEFT JOIN #DeliveryProductMapping AS dpm
    ON si.obd_id = dpm.obd_id

WHERE
    dpm.obd_id IS NULL
    OR dpm.ProductCount <> 1;

DROP TABLE #DeliveryProductMapping;

IF @InvalidInvoiceMappings > 0
BEGIN
    THROW 50201,
        'An invoice does not map to exactly one product.',
        1;
END;

SELECT
    'Invoice-to-product mapping'
        AS ValidationCheck,
    'PASS' AS ValidationStatus;


-- Verify shipment cardinality

IF EXISTS
(
    SELECT obd_id
    FROM logistics.shipments
    GROUP BY obd_id
    HAVING COUNT_BIG(*) > 1
)
BEGIN
    THROW 50202,
        'Multiple shipments exist for an outbound delivery.',
        1;
END;

SELECT
    'Shipment-to-outbound-delivery cardinality'
        AS ValidationCheck,
    'PASS' AS ValidationStatus;

GO