SET NOCOUNT ON;

DECLARE @Results TABLE (
    category VARCHAR(50),
    check_name VARCHAR(150),
    failed_records BIGINT
);

-- ==========================================
-- 1. DATABASE STRUCTURE
-- ==========================================

-- Define the operational validation scope.

DECLARE @OperationalTables TABLE
(
    object_id INT NOT NULL PRIMARY KEY
);

INSERT INTO @OperationalTables (object_id)

SELECT t.object_id

FROM sys.tables AS t

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

WHERE t.is_ms_shipped = 0

  AND s.name IN
  (
      'master',
      'procurement',
      'inventory',
      'production',
      'quality',
      'sales',
      'logistics',
      'finance'
  );


-- Operational table count

INSERT INTO @Results
SELECT
    'Structure',
    'Operational table count',
    ABS(COUNT_BIG(*) - 33)

FROM @OperationalTables;


-- Primary key count

INSERT INTO @Results
SELECT
    'Structure',
    'Primary key count',
    ABS(COUNT_BIG(*) - 33)

FROM sys.key_constraints AS kc

INNER JOIN @OperationalTables AS ot
    ON kc.parent_object_id = ot.object_id

WHERE kc.type = 'PK';


-- Unique constraint count

INSERT INTO @Results
SELECT
    'Structure',
    'Unique constraint count',
    ABS(COUNT_BIG(*) - 8)

FROM sys.key_constraints AS kc

INNER JOIN @OperationalTables AS ot
    ON kc.parent_object_id = ot.object_id

WHERE kc.type = 'UQ';


-- Disabled or untrusted foreign keys

INSERT INTO @Results
SELECT
    'Structure',
    'Disabled or untrusted foreign keys',
    COUNT_BIG(*)

FROM sys.foreign_keys AS fk

INNER JOIN @OperationalTables AS ot
    ON fk.parent_object_id = ot.object_id

WHERE fk.is_disabled = 1
   OR fk.is_not_trusted = 1;


-- Disabled or untrusted CHECK constraints

INSERT INTO @Results
SELECT
    'Structure',
    'Disabled or untrusted CHECK constraints',
    COUNT_BIG(*)

FROM sys.check_constraints AS cc

INNER JOIN @OperationalTables AS ot
    ON cc.parent_object_id = ot.object_id

WHERE cc.is_disabled = 1
   OR cc.is_not_trusted = 1;


-- Disabled indexes

INSERT INTO @Results
SELECT
    'Structure',
    'Disabled indexes',
    COUNT_BIG(*)

FROM sys.indexes AS i

INNER JOIN @OperationalTables AS ot
    ON i.object_id = ot.object_id

WHERE i.is_disabled = 1;


-- ==========================================
-- 2. POLYMORPHIC REFERENTIAL INTEGRITY
-- ==========================================

INSERT INTO @Results
SELECT
    'Referential Integrity',
    'Inventory movement item references',
    COUNT_BIG(*)
FROM inventory.inventory_movements AS im
LEFT JOIN master.materials AS m
    ON im.item_type = 'MATERIAL'
   AND im.item_id = m.material_id
LEFT JOIN master.products AS p
    ON im.item_type = 'PRODUCT'
   AND im.item_id = p.product_id
WHERE im.item_type NOT IN ('MATERIAL', 'PRODUCT')
   OR (im.item_type = 'MATERIAL' AND m.material_id IS NULL)
   OR (im.item_type = 'PRODUCT' AND p.product_id IS NULL);


INSERT INTO @Results
SELECT
    'Referential Integrity',
    'Inventory snapshot item references',
    COUNT_BIG(*)
FROM inventory.inventory_snapshots AS ins
LEFT JOIN master.materials AS m
    ON ins.item_type = 'MATERIAL'
   AND ins.item_id = m.material_id
LEFT JOIN master.products AS p
    ON ins.item_type = 'PRODUCT'
   AND ins.item_id = p.product_id
WHERE ins.item_type NOT IN ('MATERIAL', 'PRODUCT')
   OR (ins.item_type = 'MATERIAL' AND m.material_id IS NULL)
   OR (ins.item_type = 'PRODUCT' AND p.product_id IS NULL);


INSERT INTO @Results
SELECT
    'Referential Integrity',
    'Quality inspection item references',
    COUNT_BIG(*)
FROM quality.quality_inspections AS qi
LEFT JOIN master.materials AS m
    ON qi.item_type = 'MATERIAL'
   AND qi.item_id = m.material_id
LEFT JOIN master.products AS p
    ON qi.item_type = 'PRODUCT'
   AND qi.item_id = p.product_id
WHERE qi.item_type NOT IN ('MATERIAL', 'PRODUCT')
   OR (qi.item_type = 'MATERIAL' AND m.material_id IS NULL)
   OR (qi.item_type = 'PRODUCT' AND p.product_id IS NULL);


-- ==========================================
-- 3. PROCUREMENT RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Procurement',
    'Goods receipt quantity reconciliation',
    COUNT_BIG(*)
FROM procurement.goods_receipt_items
WHERE ABS(
    received_quantity
    - accepted_quantity
    - rejected_quantity
) > 0.001;


;WITH ReceiptTotals AS (
    SELECT
        po_item_id,
        SUM(received_quantity) AS received_quantity,
        SUM(accepted_quantity) AS accepted_quantity,
        SUM(rejected_quantity) AS rejected_quantity
    FROM procurement.goods_receipt_items
    GROUP BY po_item_id
)
INSERT INTO @Results
SELECT
    'Procurement',
    'Purchase order and goods receipt reconciliation',
    COUNT_BIG(*)
FROM procurement.purchase_order_items AS poi
LEFT JOIN ReceiptTotals AS rt
    ON poi.po_item_id = rt.po_item_id
WHERE ABS(
        poi.received_quantity
        - COALESCE(rt.received_quantity, 0)
      ) > 0.001
   OR ABS(
        poi.accepted_quantity
        - COALESCE(rt.accepted_quantity, 0)
      ) > 0.001
   OR ABS(
        poi.rejected_quantity
        - COALESCE(rt.rejected_quantity, 0)
      ) > 0.001;


INSERT INTO @Results
SELECT
    'Procurement',
    'Purchase order outstanding quantity',
    COUNT_BIG(*)
FROM procurement.purchase_order_items
WHERE ABS(
    ordered_quantity
    - received_quantity
    - outstanding_quantity
) > 0.001;


-- ==========================================
-- 4. INVENTORY RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Inventory',
    'Negative closing inventory',
    COUNT_BIG(*)
FROM inventory.inventory_movements
WHERE closing_quantity < 0
   OR closing_value_lkr < 0;


INSERT INTO @Results
SELECT
    'Inventory',
    'Inventory movement quantity balance',
    COUNT_BIG(*)
FROM inventory.inventory_movements
WHERE ABS(
    opening_quantity
    + CASE
        WHEN direction = 'IN' THEN quantity
        ELSE -quantity
      END
    - closing_quantity
) > 0.001;


INSERT INTO @Results
SELECT
    'Inventory',
    'Inventory movement value balance',
    COUNT_BIG(*)
FROM inventory.inventory_movements
WHERE ABS(
    opening_value_lkr
    + CASE
        WHEN direction = 'IN' THEN movement_value_lkr
        ELSE -movement_value_lkr
      END
    - closing_value_lkr
) > 0.02;


;WITH LedgerBalances AS (
    SELECT
        warehouse_id,
        item_type,
        item_id,
        SUM(
            CASE
                WHEN direction = 'IN' THEN quantity
                ELSE -quantity
            END
        ) AS ledger_quantity
    FROM inventory.inventory_movements
    GROUP BY
        warehouse_id,
        item_type,
        item_id
),
FinalSnapshots AS (
    SELECT
        warehouse_id,
        item_type,
        item_id,
        stock_quantity
    FROM inventory.inventory_snapshots
    WHERE snapshot_date = '2025-12-31'
)
INSERT INTO @Results
SELECT
    'Inventory',
    'Final snapshot and ledger quantity reconciliation',
    COUNT_BIG(*)
FROM LedgerBalances AS lb
FULL OUTER JOIN FinalSnapshots AS fs
    ON lb.warehouse_id = fs.warehouse_id
   AND lb.item_type = fs.item_type
   AND lb.item_id = fs.item_id
WHERE ABS(
    COALESCE(lb.ledger_quantity, 0)
    - COALESCE(fs.stock_quantity, 0)
) > 0.001;


-- ==========================================
-- 5. PRODUCTION RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Production',
    'Production quantity reconciliation',
    COUNT_BIG(*)
FROM production.production_orders
WHERE produced_quantity <>
      accepted_quantity + rejected_quantity;


INSERT INTO @Results
SELECT
    'Production',
    'Production cost reconciliation',
    COUNT_BIG(*)
FROM production.production_orders
WHERE ABS(
    total_production_cost_lkr
    - material_cost_lkr
    - labour_cost_lkr
    - overhead_cost_lkr
) > 0.02;


INSERT INTO @Results
SELECT
    'Production',
    'Production time reconciliation',
    COUNT_BIG(*)
FROM production.production_operations
WHERE ABS(
    planned_minutes
    - operating_minutes
    - downtime_minutes
    - idle_minutes
) > 0.001;


;WITH ConsumptionTotals AS (
    SELECT
        production_order_id,
        SUM(consumption_cost_lkr) AS material_cost
    FROM production.material_consumption
    GROUP BY production_order_id
)
INSERT INTO @Results
SELECT
    'Production',
    'Production material consumption cost',
    COUNT_BIG(*)
FROM production.production_orders AS po
LEFT JOIN ConsumptionTotals AS ct
    ON po.production_order_id = ct.production_order_id
WHERE ABS(
    po.material_cost_lkr
    - COALESCE(ct.material_cost, 0)
) > 0.02;


-- ==========================================
-- 6. QUALITY RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Quality',
    'Inspection quantity reconciliation',
    COUNT_BIG(*)
FROM quality.quality_inspections
WHERE ABS(
    inspected_quantity
    - accepted_quantity
    - rejected_quantity
) > 0.001;


;WITH DefectTotals AS (
    SELECT
        inspection_id,
        SUM(defect_quantity) AS defect_quantity
    FROM quality.quality_defects
    GROUP BY inspection_id
)
INSERT INTO @Results
SELECT
    'Quality',
    'Inspection and defect quantity reconciliation',
    COUNT_BIG(*)
FROM quality.quality_inspections AS qi
LEFT JOIN DefectTotals AS dt
    ON qi.inspection_id = dt.inspection_id
WHERE ABS(
    qi.rejected_quantity
    - COALESCE(dt.defect_quantity, 0)
) > 0.001;


-- ==========================================
-- 7. SALES RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Sales',
    'Sales order quantity reconciliation',
    COUNT_BIG(*)
FROM sales.sales_order_items
WHERE ordered_quantity <>
      dispatched_quantity + outstanding_quantity
   OR delivered_quantity > dispatched_quantity
   OR dispatched_quantity > ordered_quantity;


;WITH DispatchTotals AS (
    SELECT
        sales_order_item_id,
        SUM(dispatched_quantity) AS dispatched_quantity
    FROM logistics.outbound_delivery_items
    GROUP BY sales_order_item_id
)
INSERT INTO @Results
SELECT
    'Sales',
    'Sales order and outbound dispatch reconciliation',
    COUNT_BIG(*)
FROM sales.sales_order_items AS soi
LEFT JOIN DispatchTotals AS dt
    ON soi.sales_order_item_id = dt.sales_order_item_id
WHERE soi.dispatched_quantity <>
      COALESCE(dt.dispatched_quantity, 0);


-- ==========================================
-- 8. LOGISTICS RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Logistics',
    'Shipment chronological consistency',
    COUNT_BIG(*)
FROM logistics.shipments
WHERE expected_arrival_date < shipment_date
   OR actual_arrival_date < shipment_date;


;WITH ShipmentCounts AS (
    SELECT
        obd_id,
        COUNT_BIG(*) AS shipment_count
    FROM logistics.shipments
    GROUP BY obd_id
)
INSERT INTO @Results
SELECT
    'Logistics',
    'Outbound delivery shipment coverage',
    COUNT_BIG(*)
FROM logistics.outbound_deliveries AS obd
LEFT JOIN ShipmentCounts AS sc
    ON obd.obd_id = sc.obd_id
WHERE COALESCE(sc.shipment_count, 0) <> 1;


;WITH InvoiceCounts AS (
    SELECT
        obd_id,
        COUNT_BIG(*) AS invoice_count
    FROM sales.sales_invoices
    GROUP BY obd_id
)
INSERT INTO @Results
SELECT
    'Logistics',
    'Outbound delivery invoice coverage',
    COUNT_BIG(*)
FROM logistics.outbound_deliveries AS obd
LEFT JOIN InvoiceCounts AS ic
    ON obd.obd_id = ic.obd_id
WHERE COALESCE(ic.invoice_count, 0) <> 1;


-- ==========================================
-- 9. FINANCIAL RECONCILIATION
-- ==========================================

INSERT INTO @Results
SELECT
    'Finance',
    'Invoice gross profit reconciliation',
    COUNT_BIG(*)
FROM sales.sales_invoices
WHERE ABS(
    revenue_lkr
    - cogs_lkr
    - gross_profit_lkr
) > 0.01;


;WITH DeliveryCosts AS (
    SELECT
        obd_id,
        SUM(cogs_lkr) AS delivery_cogs,
        SUM(dispatched_quantity) AS dispatched_quantity
    FROM logistics.outbound_delivery_items
    GROUP BY obd_id
)
INSERT INTO @Results
SELECT
    'Finance',
    'Invoice and outbound delivery reconciliation',
    COUNT_BIG(*)
FROM sales.sales_invoices AS si
LEFT JOIN DeliveryCosts AS dc
    ON si.obd_id = dc.obd_id
WHERE dc.obd_id IS NULL
   OR ABS(si.cogs_lkr - dc.delivery_cogs) > 0.01
   OR si.invoiced_quantity <> dc.dispatched_quantity;


INSERT INTO @Results
SELECT
    'Finance',
    'Budget and expense classification consistency',
    COUNT_BIG(*)
FROM finance.operating_expenses AS oe
INNER JOIN finance.department_budgets AS db
    ON oe.budget_id = db.budget_id
WHERE oe.factory_id <> db.factory_id
   OR oe.department <> db.department
   OR oe.expense_category <> db.expense_category
   OR YEAR(oe.expense_date) <> YEAR(db.budget_month)
   OR MONTH(oe.expense_date) <> MONTH(db.budget_month);


-- ==========================================
-- FINAL VALIDATION REPORT
-- ==========================================

SELECT
    category,
    check_name,
    failed_records,
    CASE
        WHEN failed_records = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status
FROM @Results
ORDER BY
    category,
    check_name;