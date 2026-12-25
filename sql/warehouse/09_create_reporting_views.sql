-- Step 7.9: warehouse analytical views and KPI calculations.
-- Run using sqlcmd -b; any failing batch exits and rolls back the open transaction.
:ON ERROR EXIT
USE [IM_DW];
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;
BEGIN TRANSACTION;
GO

-- 01. vw_ReportingContext
CREATE OR ALTER VIEW reporting.vw_ReportingContext
AS
-- Explicit observation window of the validated historical ERP dataset.
-- Change deliberately when a later ETL observation window is introduced.
SELECT CAST(20251231 AS INT) AS AsOfDateKey,
       CAST('20251231' AS DATE) AS AsOfDate;
GO

-- 02. vw_ProcurementMonthly
CREATE OR ALTER VIEW reporting.vw_ProcurementMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey, f.SupplierKey, f.FactoryKey,
           COUNT_BIG(*) AS PurchaseOrderItems,
           COUNT_BIG(DISTINCT f.PurchaseOrderID) AS PurchaseOrders,
           CAST(SUM(f.PurchaseAmountLKR) AS DECIMAL(28,2)) AS ProcurementValueLKR
    FROM fact.PurchaseOrder f
    JOIN dim.[Date] d ON d.DateKey=f.OrderDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.OrderDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.SupplierKey,f.FactoryKey
)
SELECT a.*, s.SupplierID,s.SupplierName,s.SupplierRating,b.FactoryName
FROM a JOIN dim.Supplier s ON s.SupplierKey=a.SupplierKey
JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey;
GO

-- 03. vw_PurchaseOrderFulfillment
CREATE OR ALTER VIEW reporting.vw_PurchaseOrderFulfillment
AS
-- Quantity measures remain at item grain; aggregate only compatible units.
SELECT f.PurchaseOrderItemID,f.PurchaseOrderID,f.OrderDateKey,
       f.ExpectedDeliveryDateKey,f.SupplierKey,s.SupplierID,s.SupplierName,
       f.MaterialKey,m.MaterialID,m.MaterialName,f.WarehouseKey,w.WarehouseID,
       f.FactoryKey,f.UnitOfMeasure,f.PurchaseOrderStatus,f.ItemStatus,
       f.OrderedQuantity,f.ReceivedQuantity,f.AcceptedQuantity,
       f.RejectedQuantity,f.OutstandingQuantity,f.PurchaseAmountLKR,
       CAST(CAST(f.ReceivedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(f.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS ReceiptFulfillmentPct,
       CAST(CAST(f.RejectedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(f.ReceivedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS RejectionPct
FROM fact.PurchaseOrder f
JOIN dim.Supplier s ON s.SupplierKey=f.SupplierKey
JOIN dim.Material m ON m.MaterialKey=f.MaterialKey
JOIN dim.Warehouse w ON w.WarehouseKey=f.WarehouseKey
CROSS JOIN reporting.vw_ReportingContext c
WHERE f.OrderDateKey BETWEEN 1 AND c.AsOfDateKey;
GO

-- 04. vw_GoodsReceiptMonthly
CREATE OR ALTER VIEW reporting.vw_GoodsReceiptMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.SupplierKey,f.MaterialKey,f.WarehouseKey,
           f.UnitOfMeasure,COUNT_BIG(*) AS ReceiptItems,
           CAST(SUM(f.ReceivedQuantity) AS DECIMAL(28,3)) AS ReceivedQuantity,
           CAST(SUM(f.AcceptedQuantity) AS DECIMAL(28,3)) AS AcceptedQuantity,
           CAST(SUM(f.RejectedQuantity) AS DECIMAL(28,3)) AS RejectedQuantity,
           CAST(SUM(f.ReceivedValueLKR) AS DECIMAL(28,2)) AS ReceivedValueLKR,
           CAST(SUM(f.AcceptedValueLKR) AS DECIMAL(28,2)) AS AcceptedValueLKR
    FROM fact.GoodsReceipt f JOIN dim.[Date] d ON d.DateKey=f.ReceiptDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.ReceiptDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.SupplierKey,f.MaterialKey,f.WarehouseKey,f.UnitOfMeasure
)
SELECT a.*,s.SupplierName,m.MaterialName,w.WarehouseName,
       CAST(CAST(a.RejectedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.ReceivedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS RejectionPct
FROM a JOIN dim.Supplier s ON s.SupplierKey=a.SupplierKey
JOIN dim.Material m ON m.MaterialKey=a.MaterialKey
JOIN dim.Warehouse w ON w.WarehouseKey=a.WarehouseKey;
GO

-- 05. vw_InboundDeliveryMonthly
CREATE OR ALTER VIEW reporting.vw_InboundDeliveryMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.SupplierKey,f.FactoryKey,
           COUNT_BIG(*) AS TotalDeliveries,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualDeliveryDateKey BETWEEN 1 AND c.AsOfDateKey THEN 1 ELSE 0 END)) AS CompletedDeliveries,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualDeliveryDateKey BETWEEN 1 AND c.AsOfDateKey AND f.IsOnTime=1 THEN 1 ELSE 0 END)) AS OnTimeDeliveries,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualDeliveryDateKey BETWEEN 1 AND c.AsOfDateKey THEN f.DeliveryLeadTimeDays ELSE 0 END)) AS TotalLeadTimeDays
    FROM fact.InboundDelivery f JOIN dim.[Date] d ON d.DateKey=f.DispatchDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.DispatchDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.SupplierKey,f.FactoryKey
)
SELECT a.*,s.SupplierName,b.FactoryName,
       CAST(CAST(a.OnTimeDeliveries AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.CompletedDeliveries AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OnTimeDeliveryPct,
       CAST(CAST(a.TotalLeadTimeDays AS DECIMAL(28,6)) / NULLIF(CAST(a.CompletedDeliveries AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS AverageLeadTimeDays
FROM a JOIN dim.Supplier s ON s.SupplierKey=a.SupplierKey
JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey;
GO

-- 06. vw_InventoryMovementMonthly
CREATE OR ALTER VIEW reporting.vw_InventoryMovementMonthly
AS
SELECT d.YearMonthKey,f.WarehouseKey,w.WarehouseName,f.ItemKey,i.ItemType,i.ItemID,i.ItemName,
       f.UnitOfMeasure,COUNT_BIG(*) AS MovementCount,
       CAST(SUM(CASE WHEN f.Direction='IN' THEN f.MovementQuantity ELSE 0 END) AS DECIMAL(28,3)) AS InboundQuantity,
       CAST(SUM(CASE WHEN f.Direction='OUT' THEN f.MovementQuantity ELSE 0 END) AS DECIMAL(28,3)) AS OutboundQuantity,
       CAST(SUM(CASE WHEN f.Direction='IN' THEN f.MovementQuantity ELSE -f.MovementQuantity END) AS DECIMAL(28,3)) AS NetMovementQuantity,
       CAST(SUM(CASE WHEN f.Direction='IN' THEN f.MovementValueLKR ELSE 0 END) AS DECIMAL(28,2)) AS InboundValueLKR,
       CAST(SUM(CASE WHEN f.Direction='OUT' THEN f.MovementValueLKR ELSE 0 END) AS DECIMAL(28,2)) AS OutboundValueLKR
FROM fact.InventoryMovement f JOIN dim.[Date] d ON d.DateKey=f.MovementDateKey
JOIN dim.Warehouse w ON w.WarehouseKey=f.WarehouseKey
JOIN dim.Item i ON i.ItemKey=f.ItemKey
CROSS JOIN reporting.vw_ReportingContext c
WHERE f.MovementDateKey BETWEEN 1 AND c.AsOfDateKey
GROUP BY d.YearMonthKey,f.WarehouseKey,w.WarehouseName,f.ItemKey,i.ItemType,i.ItemID,i.ItemName,f.UnitOfMeasure;
GO

-- 07. vw_InventoryPosition
CREATE OR ALTER VIEW reporting.vw_InventoryPosition
AS
-- One common latest snapshot date, not a sum of stock over time.
WITH Latest AS (
    SELECT MAX(f.SnapshotDateKey) AS SnapshotDateKey
    FROM fact.InventorySnapshot f CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.SnapshotDateKey BETWEEN 1 AND c.AsOfDateKey
)
SELECT f.SnapshotDateKey,d.FullDate AS SnapshotDate,f.WarehouseKey,f.WarehouseID,w.WarehouseName,
       f.FactoryKey,f.ItemKey,f.ItemType,f.ItemID,i.ItemName,f.UnitOfMeasure,
       f.StockQuantity,f.AverageUnitCostLKR,f.InventoryValueLKR,
       CAST(CASE WHEN f.StockQuantity=0 THEN 1 ELSE 0 END AS BIT) AS IsZeroStock
FROM fact.InventorySnapshot f JOIN Latest l ON l.SnapshotDateKey=f.SnapshotDateKey
JOIN dim.[Date] d ON d.DateKey=f.SnapshotDateKey
JOIN dim.Warehouse w ON w.WarehouseKey=f.WarehouseKey
JOIN dim.Item i ON i.ItemKey=f.ItemKey;
GO

-- 08. vw_InventoryReplenishment
CREATE OR ALTER VIEW reporting.vw_InventoryReplenishment
AS
-- Latest policy as of the reporting date, joined by durable business IDs.
-- PO balances represent the ERP observation cutoff, not a historical replay.
WITH PolicyRank AS (
    SELECT p.*,ROW_NUMBER() OVER(PARTITION BY p.WarehouseID,p.MaterialID ORDER BY p.EffectiveDateKey DESC) AS rn
    FROM fact.InventoryPolicy p CROSS JOIN reporting.vw_ReportingContext c
    WHERE p.EffectiveDateKey BETWEEN 1 AND c.AsOfDateKey
),
OpenPO AS (
    SELECT WarehouseID,MaterialID,UnitOfMeasure,
           CAST(SUM(OutstandingQuantity) AS DECIMAL(28,3)) AS OpenPurchaseQuantity
    FROM reporting.vw_PurchaseOrderFulfillment
    GROUP BY WarehouseID,MaterialID,UnitOfMeasure
),
Latest AS (
    SELECT MAX(SnapshotDateKey) AS LatestSnapshotDateKey FROM reporting.vw_InventoryPosition
),
Balances AS (
    SELECT p.PolicyID,p.EffectiveDateKey,p.WarehouseKey,p.WarehouseID,p.FactoryKey,
           p.MaterialKey,p.MaterialID,p.PreferredSupplierKey,p.UnitOfMeasure,p.PolicyStatus,
           p.AverageDailyDemand,p.SafetyStock,p.ReorderPoint,p.TargetStock,p.MinimumOrderQuantity,
           c.AsOfDateKey,l.LatestSnapshotDateKey,s.StockQuantity,
           CAST(COALESCE(o.OpenPurchaseQuantity,0) AS DECIMAL(28,3)) AS OpenPurchaseQuantity,
           CASE WHEN s.StockQuantity IS NOT NULL AND l.LatestSnapshotDateKey=c.AsOfDateKey
                THEN CAST(s.StockQuantity+COALESCE(o.OpenPurchaseQuantity,0) AS DECIMAL(28,3)) END AS InventoryPositionQuantity
    FROM PolicyRank p CROSS JOIN reporting.vw_ReportingContext c CROSS JOIN Latest l
    LEFT JOIN reporting.vw_InventoryPosition s
        ON s.WarehouseID=p.WarehouseID AND s.ItemType='MATERIAL'
        AND s.ItemID=p.MaterialID AND s.UnitOfMeasure=p.UnitOfMeasure
    LEFT JOIN OpenPO o ON o.WarehouseID=p.WarehouseID AND o.MaterialID=p.MaterialID
        AND o.UnitOfMeasure=p.UnitOfMeasure
    WHERE p.rn=1
)
SELECT b.*,m.MaterialName,w.WarehouseName,s.SupplierName AS PreferredSupplierName,
       CAST(CAST(b.StockQuantity AS DECIMAL(28,6)) / NULLIF(CAST(b.AverageDailyDemand AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS StockCoverageDays,
       CASE WHEN b.InventoryPositionQuantity IS NULL THEN NULL
            WHEN b.InventoryPositionQuantity>b.ReorderPoint THEN CAST(0 AS DECIMAL(28,3))
            WHEN b.TargetStock-b.InventoryPositionQuantity<b.MinimumOrderQuantity THEN CAST(b.MinimumOrderQuantity AS DECIMAL(28,3))
            ELSE CAST(b.TargetStock-b.InventoryPositionQuantity AS DECIMAL(28,3)) END AS RecommendedOrderQuantity,
       CASE WHEN b.StockQuantity IS NULL THEN 'Missing Snapshot'
            WHEN b.LatestSnapshotDateKey<>b.AsOfDateKey THEN 'Stale Snapshot'
            WHEN b.InventoryPositionQuantity<=b.ReorderPoint THEN 'Reorder'
            ELSE 'Sufficient' END AS ReplenishmentStatus
FROM Balances b JOIN dim.Material m ON m.MaterialKey=b.MaterialKey
JOIN dim.Warehouse w ON w.WarehouseKey=b.WarehouseKey
JOIN dim.Supplier s ON s.SupplierKey=b.PreferredSupplierKey;
GO

-- 09. vw_ProductionPlanMonthly
CREATE OR ALTER VIEW reporting.vw_ProductionPlanMonthly
AS
SELECT d.YearMonthKey,f.FactoryKey,b.FactoryName,f.ProductionLineKey,l.LineName,f.ProductKey,p.ProductName,
       COUNT_BIG(*) AS ProductionPlans,
       SUM(CONVERT(BIGINT,f.PlannedQuantity)) AS PlannedQuantity,
       CAST(SUM(f.PlannedMinutes) AS DECIMAL(28,4)) AS PlannedMinutes
FROM fact.ProductionPlan f JOIN dim.[Date] d ON d.DateKey=f.PlanDateKey
JOIN dim.Factory b ON b.FactoryKey=f.FactoryKey
JOIN dim.ProductionLine l ON l.ProductionLineKey=f.ProductionLineKey
JOIN dim.Product p ON p.ProductKey=f.ProductKey
CROSS JOIN reporting.vw_ReportingContext c
WHERE f.PlanDateKey BETWEEN 1 AND c.AsOfDateKey
GROUP BY d.YearMonthKey,f.FactoryKey,b.FactoryName,f.ProductionLineKey,l.LineName,f.ProductKey,p.ProductName;
GO

-- 10. vw_ProductionMonthly
CREATE OR ALTER VIEW reporting.vw_ProductionMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.FactoryKey,f.ProductionLineKey,f.ProductKey,
           COUNT_BIG(*) AS ProductionOrders,
           SUM(CONVERT(BIGINT,f.PlannedQuantity)) AS PlannedQuantity,
           SUM(CONVERT(BIGINT,f.ProducedQuantity)) AS ProducedQuantity,
           SUM(CONVERT(BIGINT,f.AcceptedQuantity)) AS AcceptedQuantity,
           SUM(CONVERT(BIGINT,f.RejectedQuantity)) AS RejectedQuantity,
           CAST(SUM(f.MaterialCostLKR) AS DECIMAL(28,2)) AS MaterialCostLKR,
           CAST(SUM(f.LabourCostLKR) AS DECIMAL(28,2)) AS LabourCostLKR,
           CAST(SUM(f.OverheadCostLKR) AS DECIMAL(28,2)) AS OverheadCostLKR,
           CAST(SUM(f.TotalProductionCostLKR) AS DECIMAL(28,2)) AS TotalProductionCostLKR,
           CAST(SUM(f.ProductionLossLKR) AS DECIMAL(28,2)) AS ProductionLossLKR
    FROM fact.ProductionOrder f JOIN dim.[Date] d ON d.DateKey=f.ProductionDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.ProductionDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.FactoryKey,f.ProductionLineKey,f.ProductKey
)
SELECT a.*,b.FactoryName,l.LineName,p.ProductName,
       CAST(CAST(a.ProducedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.PlannedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS PlanAttainmentPct,
       CAST(CAST(a.AcceptedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.PlannedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS GoodOutputAttainmentPct,
       CAST(CAST(a.RejectedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.ProducedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS RejectionPct,
       CAST(CAST(a.TotalProductionCostLKR AS DECIMAL(28,6)) / NULLIF(CAST(a.AcceptedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS CostPerGoodUnitLKR
FROM a JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey
JOIN dim.ProductionLine l ON l.ProductionLineKey=a.ProductionLineKey
JOIN dim.Product p ON p.ProductKey=a.ProductKey;
GO

-- 11. vw_ProductionOEEMonthly
CREATE OR ALTER VIEW reporting.vw_ProductionOEEMonthly
AS
-- Operation time is additive; ratios must be recalculated at any roll-up.
WITH a AS (
    SELECT d.YearMonthKey,f.FactoryKey,f.ProductionLineKey,f.ProductKey,
           COUNT_BIG(*) AS OperationCount,
           CAST(SUM(f.PlannedMinutes) AS DECIMAL(28,4)) AS PlannedMinutes,
           CAST(SUM(f.OperatingMinutes) AS DECIMAL(28,4)) AS OperatingMinutes,
           CAST(SUM(f.DowntimeMinutes) AS DECIMAL(28,4)) AS DowntimeMinutes,
           CAST(SUM(f.IdleMinutes) AS DECIMAL(28,4)) AS IdleMinutes,
           CAST(SUM(f.IdealCycleTimeMinutes*CONVERT(DECIMAL(12,0),f.ProducedQuantity)) AS DECIMAL(28,6)) AS IdealProductionMinutes,
           CAST(SUM(f.IdealCycleTimeMinutes*CONVERT(DECIMAL(12,0),f.AcceptedQuantity)) AS DECIMAL(28,6)) AS ProductiveIdealMinutes,
           SUM(CONVERT(BIGINT,f.ProducedQuantity)) AS ProducedQuantity,
           SUM(CONVERT(BIGINT,f.AcceptedQuantity)) AS AcceptedQuantity
    FROM fact.ProductionOperation f JOIN dim.[Date] d ON d.DateKey=f.OperationDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.OperationDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.FactoryKey,f.ProductionLineKey,f.ProductKey
)
SELECT a.*,b.FactoryName,l.LineName,p.ProductName,
       CAST(CAST(a.OperatingMinutes AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.PlannedMinutes AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS AvailabilityPct,
       CAST(CAST(a.IdealProductionMinutes AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.OperatingMinutes AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS PerformancePct,
       CAST(CAST(a.AcceptedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.ProducedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS QualityPct,
       CAST(CAST(a.ProductiveIdealMinutes AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.IdealProductionMinutes AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS TimeWeightedQualityPct,
       CAST(CAST(a.ProductiveIdealMinutes AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.PlannedMinutes AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OEEPct
FROM a JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey
JOIN dim.ProductionLine l ON l.ProductionLineKey=a.ProductionLineKey
JOIN dim.Product p ON p.ProductKey=a.ProductKey;
GO

-- 12. vw_MaterialConsumptionMonthly
CREATE OR ALTER VIEW reporting.vw_MaterialConsumptionMonthly
AS
SELECT d.YearMonthKey,f.FactoryKey,b.FactoryName,f.MaterialKey,m.MaterialID,m.MaterialName,
       f.UnitOfMeasure,COUNT_BIG(*) AS ConsumptionRecords,
       CAST(SUM(f.ConsumedQuantity) AS DECIMAL(28,3)) AS ConsumedQuantity,
       CAST(SUM(f.ConsumptionCostLKR) AS DECIMAL(28,2)) AS ConsumptionCostLKR
FROM fact.MaterialConsumption f JOIN dim.[Date] d ON d.DateKey=f.ConsumptionDateKey
JOIN dim.Material m ON m.MaterialKey=f.MaterialKey
JOIN dim.Factory b ON b.FactoryKey=f.FactoryKey
CROSS JOIN reporting.vw_ReportingContext c
WHERE f.ConsumptionDateKey BETWEEN 1 AND c.AsOfDateKey
GROUP BY d.YearMonthKey,f.FactoryKey,b.FactoryName,f.MaterialKey,m.MaterialID,m.MaterialName,f.UnitOfMeasure;
GO

-- 13. vw_QualityMonthly
CREATE OR ALTER VIEW reporting.vw_QualityMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.FactoryKey,f.InspectionTypeKey,f.UnitOfMeasure,
           COUNT_BIG(*) AS InspectionCount,
           CAST(SUM(f.InspectedQuantity) AS DECIMAL(28,3)) AS InspectedQuantity,
           CAST(SUM(f.AcceptedQuantity) AS DECIMAL(28,3)) AS AcceptedQuantity,
           CAST(SUM(f.RejectedQuantity) AS DECIMAL(28,3)) AS RejectedQuantity
    FROM fact.QualityInspection f JOIN dim.[Date] d ON d.DateKey=f.InspectionDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.InspectionDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.FactoryKey,f.InspectionTypeKey,f.UnitOfMeasure
)
SELECT a.*,b.FactoryName,t.InspectionTypeName,
       CAST(CAST(a.AcceptedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.InspectedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS AcceptancePct,
       CAST(CAST(a.RejectedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.InspectedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS RejectionPct
FROM a JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey
JOIN dim.InspectionType t ON t.InspectionTypeKey=a.InspectionTypeKey;
GO

-- 14. vw_DefectPareto
CREATE OR ALTER VIEW reporting.vw_DefectPareto
AS
WITH a AS (
    SELECT f.InspectionTypeKey,f.UnitOfMeasure,f.DefectCategoryKey,
           CAST(SUM(f.DefectQuantity) AS DECIMAL(28,3)) AS DefectQuantity
    FROM fact.QualityDefect f CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.InspectionDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY f.InspectionTypeKey,f.UnitOfMeasure,f.DefectCategoryKey
), r AS (
    SELECT a.*,
           ROW_NUMBER() OVER(PARTITION BY InspectionTypeKey,UnitOfMeasure ORDER BY DefectQuantity DESC,DefectCategoryKey) AS DefectRank,
           SUM(DefectQuantity) OVER(PARTITION BY InspectionTypeKey,UnitOfMeasure) AS TotalDefectQuantity,
           SUM(DefectQuantity) OVER(PARTITION BY InspectionTypeKey,UnitOfMeasure ORDER BY DefectQuantity DESC,DefectCategoryKey ROWS UNBOUNDED PRECEDING) AS CumulativeDefectQuantity
    FROM a
)
SELECT r.*,t.InspectionTypeName,d.DefectCategoryName,
       CAST(CAST(r.DefectQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(r.TotalDefectQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DefectSharePct,
       CAST(CAST(r.CumulativeDefectQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(r.TotalDefectQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS CumulativeSharePct
FROM r JOIN dim.InspectionType t ON t.InspectionTypeKey=r.InspectionTypeKey
JOIN dim.DefectCategory d ON d.DefectCategoryKey=r.DefectCategoryKey;
GO

-- 15. vw_SalesMonthly
CREATE OR ALTER VIEW reporting.vw_SalesMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.CustomerKey,f.ProductKey,f.FactoryKey,
           COUNT_BIG(*) AS InvoiceCount,
           SUM(CONVERT(BIGINT,f.InvoicedQuantity)) AS InvoicedQuantity,
           CAST(SUM(f.RevenueLKR) AS DECIMAL(28,2)) AS RevenueLKR,
           CAST(SUM(f.COGSLKR) AS DECIMAL(28,2)) AS COGSLKR,
           CAST(SUM(f.GrossProfitLKR) AS DECIMAL(28,2)) AS GrossProfitLKR
    FROM fact.SalesInvoice f JOIN dim.[Date] d ON d.DateKey=f.InvoiceDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.InvoiceDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.CustomerKey,f.ProductKey,f.FactoryKey
)
SELECT a.*,u.CustomerID,u.CustomerName,u.Country,u.MarketType,
       p.ProductID,p.ProductName,p.ProductCategory,b.FactoryName,
       CAST(CAST(a.GrossProfitLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS GrossMarginPct
FROM a JOIN dim.Customer u ON u.CustomerKey=a.CustomerKey
JOIN dim.Product p ON p.ProductKey=a.ProductKey
JOIN dim.Factory b ON b.FactoryKey=a.FactoryKey;
GO

-- 16. vw_OrderFulfillment
CREATE OR ALTER VIEW reporting.vw_OrderFulfillment
AS
-- Aggregate shipment to one row per delivery before joining outbound items.
-- The source contract requires exactly one shipment per dispatched delivery.
WITH Arrivals AS (
    SELECT s.OutboundDeliveryID,COUNT_BIG(*) AS ShipmentCount,
           MAX(CASE WHEN s.IsDelivered=1 AND s.ActualArrivalDateKey BETWEEN 1 AND c.AsOfDateKey THEN s.ActualArrivalDateKey END) AS ArrivalDateKey
    FROM fact.Shipment s CROSS JOIN reporting.vw_ReportingContext c
    WHERE s.ShipmentDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY s.OutboundDeliveryID
),
LineDelivery AS (
    SELECT o.SalesOrderItemID,
           SUM(CONVERT(BIGINT,o.DispatchedQuantity)) AS DispatchedQuantity,
           SUM(CONVERT(BIGINT,CASE WHEN a.ShipmentCount=1 AND a.ArrivalDateKey IS NOT NULL THEN o.DispatchedQuantity ELSE 0 END)) AS DeliveredQuantity,
           SUM(CONVERT(BIGINT,CASE WHEN a.ShipmentCount=1 AND a.ArrivalDateKey<=s.RequestedDeliveryDateKey THEN o.DispatchedQuantity ELSE 0 END)) AS OnTimeDeliveredQuantity
    FROM fact.OutboundDelivery o JOIN fact.SalesOrder s ON s.SalesOrderItemID=o.SalesOrderItemID AND s.SalesOrderID=o.SalesOrderID
    LEFT JOIN Arrivals a ON a.OutboundDeliveryID=o.OutboundDeliveryID
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE o.DispatchDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY o.SalesOrderItemID
),
Lines AS (
    SELECT s.SalesOrderID,s.CustomerKey,s.OrderDateKey,s.RequestedDeliveryDateKey,
           CONVERT(BIGINT,s.OrderedQuantity) AS OrderedQuantity,
           COALESCE(d.DispatchedQuantity,0) AS DispatchedQuantity,
           COALESCE(d.DeliveredQuantity,0) AS DeliveredQuantity,
           COALESCE(d.OnTimeDeliveredQuantity,0) AS OnTimeDeliveredQuantity,
           CONVERT(BIGINT,s.DispatchedQuantity) AS RecordedDispatchedQuantity,
           CONVERT(BIGINT,s.DeliveredQuantity) AS RecordedDeliveredQuantity,
           CONVERT(BIGINT,s.OutstandingQuantity) AS RecordedOutstandingQuantity,
           s.OrderAmountLKR,
           CASE WHEN COALESCE(d.OnTimeDeliveredQuantity,0)>=s.OrderedQuantity THEN 1 ELSE 0 END AS LineOTIF
    FROM fact.SalesOrder s LEFT JOIN LineDelivery d ON d.SalesOrderItemID=s.SalesOrderItemID
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE s.OrderDateKey BETWEEN 1 AND c.AsOfDateKey
),
Orders AS (
    SELECT SalesOrderID,MIN(CustomerKey) AS CustomerKey,MIN(OrderDateKey) AS OrderDateKey,
           MIN(RequestedDeliveryDateKey) AS RequestedDeliveryDateKey,
           COUNT_BIG(*) AS OrderItems,
           SUM(OrderedQuantity) AS OrderedQuantity,
           SUM(DispatchedQuantity) AS DispatchedQuantity,
           SUM(DeliveredQuantity) AS DeliveredQuantity,
           SUM(OnTimeDeliveredQuantity) AS OnTimeDeliveredQuantity,
           SUM(RecordedDispatchedQuantity) AS RecordedDispatchedQuantity,
           SUM(RecordedDeliveredQuantity) AS RecordedDeliveredQuantity,
           SUM(RecordedOutstandingQuantity) AS RecordedOutstandingQuantity,
           CAST(SUM(OrderAmountLKR) AS DECIMAL(28,2)) AS OrderValueLKR,
           MIN(LineOTIF) AS AllLinesOnTime,
           CASE WHEN MIN(CustomerKey)=MAX(CustomerKey) AND MIN(OrderDateKey)=MAX(OrderDateKey)
                     AND MIN(RequestedDeliveryDateKey)=MAX(RequestedDeliveryDateKey) THEN 1 ELSE 0 END AS HeaderConsistent
    FROM Lines GROUP BY SalesOrderID
)
SELECT o.SalesOrderID,o.CustomerKey,u.CustomerID,u.CustomerName,u.MarketType,
       o.OrderDateKey,o.RequestedDeliveryDateKey,c.AsOfDateKey,o.OrderItems,
       o.OrderedQuantity,o.DispatchedQuantity,o.DeliveredQuantity,o.OnTimeDeliveredQuantity,
       o.OrderedQuantity-o.DispatchedQuantity AS OutstandingQuantity,
       o.OrderedQuantity-o.DeliveredQuantity AS UndeliveredQuantity,
       o.DispatchedQuantity-o.DeliveredQuantity AS InTransitQuantity,
       CASE WHEN o.RequestedDeliveryDateKey BETWEEN 1 AND c.AsOfDateKey AND o.HeaderConsistent=1
            THEN o.OrderedQuantity-o.DeliveredQuantity ELSE 0 END AS OverdueQuantity,
       o.RecordedDispatchedQuantity,o.RecordedDeliveredQuantity,o.RecordedOutstandingQuantity,
       o.OrderValueLKR,o.HeaderConsistent,
       CAST(CAST(o.DispatchedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(o.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DispatchFulfillmentPct,
       CAST(CAST(o.DeliveredQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(o.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DeliveryFulfillmentPct,
       CASE WHEN o.HeaderConsistent=0 OR o.RequestedDeliveryDateKey<=0 THEN 'Unknown'
            WHEN o.RequestedDeliveryDateKey>c.AsOfDateKey THEN 'Not Yet Due'
            WHEN o.AllLinesOnTime=1 THEN 'Pass' ELSE 'Fail' END AS OTIFStatus
FROM Orders o JOIN dim.Customer u ON u.CustomerKey=o.CustomerKey
CROSS JOIN reporting.vw_ReportingContext c;
GO

-- 17. vw_ProductDemandMonthly
CREATE OR ALTER VIEW reporting.vw_ProductDemandMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.ProductKey,COUNT_BIG(*) AS OrderItems,
           SUM(CONVERT(BIGINT,f.OrderedQuantity)) AS OrderedQuantity,
           SUM(CONVERT(BIGINT,f.DispatchedQuantity)) AS DispatchedQuantity,
           SUM(CONVERT(BIGINT,f.OutstandingQuantity)) AS OutstandingQuantity,
           CAST(SUM(f.OrderAmountLKR) AS DECIMAL(28,2)) AS OrderValueLKR
    FROM fact.SalesOrder f JOIN dim.[Date] d ON d.DateKey=f.OrderDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.OrderDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.ProductKey
)
SELECT a.*,p.ProductID,p.ProductName,p.ProductCategory,
       CAST(CAST(a.DispatchedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DispatchFulfillmentPct
FROM a JOIN dim.Product p ON p.ProductKey=a.ProductKey;
GO

-- 18. vw_ShipmentMonthly
CREATE OR ALTER VIEW reporting.vw_ShipmentMonthly
AS
WITH a AS (
    SELECT d.YearMonthKey,f.TransportModeKey,f.DestinationGeographyKey,
           COUNT_BIG(*) AS TotalShipments,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualArrivalDateKey BETWEEN 1 AND c.AsOfDateKey THEN 1 ELSE 0 END)) AS CompletedShipments,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualArrivalDateKey BETWEEN 1 AND c.AsOfDateKey AND f.IsOnTime=1 THEN 1 ELSE 0 END)) AS OnTimeShipments,
           SUM(CONVERT(BIGINT,CASE WHEN f.IsDelivered=1 AND f.ActualArrivalDateKey BETWEEN 1 AND c.AsOfDateKey THEN f.ShipmentLeadTimeDays ELSE 0 END)) AS TotalLeadTimeDays,
           CAST(SUM(f.FreightCostLKR) AS DECIMAL(28,2)) AS FreightCostLKR
    FROM fact.Shipment f JOIN dim.[Date] d ON d.DateKey=f.ShipmentDateKey
    CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.ShipmentDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY d.YearMonthKey,f.TransportModeKey,f.DestinationGeographyKey
)
SELECT a.*,t.TransportModeName,g.CountryName,
       CAST(CAST(a.OnTimeShipments AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(a.CompletedShipments AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS ShipmentOnTimePct,
       CAST(CAST(a.TotalLeadTimeDays AS DECIMAL(28,6)) / NULLIF(CAST(a.CompletedShipments AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS AverageLeadTimeDays,
       CAST(CAST(a.FreightCostLKR AS DECIMAL(28,6)) / NULLIF(CAST(a.TotalShipments AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS AverageFreightPerShipmentLKR
FROM a JOIN dim.TransportMode t ON t.TransportModeKey=a.TransportModeKey
JOIN dim.Geography g ON g.GeographyKey=a.DestinationGeographyKey;
GO

-- 19. vw_BudgetVariance
CREATE OR ALTER VIEW reporting.vw_BudgetVariance
AS
-- Keep budget version grain; actuals are matched to BudgetID, without multiplying them.
WITH a AS (
    SELECT e.BudgetID,COUNT_BIG(*) AS ExpenseCount,
           CAST(SUM(e.ExpenseAmountLKR) AS DECIMAL(28,2)) AS ActualExpenseLKR
    FROM fact.OperatingExpense e CROSS JOIN reporting.vw_ReportingContext c
    WHERE e.ExpenseDateKey BETWEEN 1 AND c.AsOfDateKey
    GROUP BY e.BudgetID
), b AS (
    SELECT f.BudgetID,f.BudgetMonthDateKey,d.YearMonthKey,f.FiscalYear,f.FactoryKey,
           f.DepartmentKey,f.ExpenseCategoryKey,f.BudgetVersion,f.BudgetStatus,
           f.BudgetAmountLKR,COALESCE(a.ExpenseCount,0) AS ExpenseCount,
           CAST(COALESCE(a.ActualExpenseLKR,0) AS DECIMAL(28,2)) AS ActualExpenseLKR
    FROM fact.DepartmentBudget f JOIN dim.[Date] d ON d.DateKey=f.BudgetMonthDateKey
    LEFT JOIN a ON a.BudgetID=f.BudgetID CROSS JOIN reporting.vw_ReportingContext c
    WHERE f.BudgetMonthDateKey BETWEEN 1 AND c.AsOfDateKey
)
SELECT b.*,f.FactoryName,d.DepartmentName,e.ExpenseCategoryName,
       CAST(b.ActualExpenseLKR-b.BudgetAmountLKR AS DECIMAL(28,2)) AS BudgetVarianceLKR,
       CAST(CAST(b.ActualExpenseLKR-b.BudgetAmountLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(b.BudgetAmountLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS BudgetVariancePct,
       CAST(CAST(b.ActualExpenseLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(b.BudgetAmountLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS BudgetUtilizationPct,
       CASE WHEN b.ActualExpenseLKR>b.BudgetAmountLKR THEN 'Unfavorable'
            WHEN b.ActualExpenseLKR<b.BudgetAmountLKR THEN 'Favorable' ELSE 'On Budget' END AS VarianceStatus
FROM b JOIN dim.Factory f ON f.FactoryKey=b.FactoryKey
JOIN dim.Department d ON d.DepartmentKey=b.DepartmentKey
JOIN dim.ExpenseCategory e ON e.ExpenseCategoryKey=b.ExpenseCategoryKey;
GO

-- 20. vw_MonthlyFinancials
CREATE OR ALTER VIEW reporting.vw_MonthlyFinancials
AS
-- Union independently aggregated components: no fact-to-fact fan-out.
WITH Entries AS (
    SELECT d.YearMonthKey,CAST(SUM(f.RevenueLKR) AS DECIMAL(28,2)) AS RevenueLKR,
           CAST(SUM(f.COGSLKR) AS DECIMAL(28,2)) AS COGSLKR,
           CAST(SUM(f.GrossProfitLKR) AS DECIMAL(28,2)) AS GrossProfitLKR,
           CAST(0 AS DECIMAL(28,2)) AS FreightCostLKR,
           CAST(0 AS DECIMAL(28,2)) AS OperatingExpenseLKR,
           CAST(0 AS DECIMAL(28,2)) AS ProductionLossLKR
    FROM fact.SalesInvoice f JOIN dim.[Date] d ON d.DateKey=f.InvoiceDateKey
    CROSS JOIN reporting.vw_ReportingContext c WHERE f.InvoiceDateKey BETWEEN 1 AND c.AsOfDateKey GROUP BY d.YearMonthKey
    UNION ALL
    SELECT d.YearMonthKey,0,0,0,CAST(SUM(f.FreightCostLKR) AS DECIMAL(28,2)),0,0
    FROM fact.Shipment f JOIN dim.[Date] d ON d.DateKey=f.ShipmentDateKey
    CROSS JOIN reporting.vw_ReportingContext c WHERE f.ShipmentDateKey BETWEEN 1 AND c.AsOfDateKey GROUP BY d.YearMonthKey
    UNION ALL
    SELECT d.YearMonthKey,0,0,0,0,CAST(SUM(f.ExpenseAmountLKR) AS DECIMAL(28,2)),0
    FROM fact.OperatingExpense f JOIN dim.[Date] d ON d.DateKey=f.ExpenseDateKey
    CROSS JOIN reporting.vw_ReportingContext c WHERE f.ExpenseDateKey BETWEEN 1 AND c.AsOfDateKey GROUP BY d.YearMonthKey
    UNION ALL
    SELECT d.YearMonthKey,0,0,0,0,0,CAST(SUM(f.ProductionLossLKR) AS DECIMAL(28,2))
    FROM fact.ProductionOrder f JOIN dim.[Date] d ON d.DateKey=f.ProductionDateKey
    CROSS JOIN reporting.vw_ReportingContext c WHERE f.ProductionDateKey BETWEEN 1 AND c.AsOfDateKey GROUP BY d.YearMonthKey
), a AS (
    SELECT YearMonthKey,
           CAST(SUM(RevenueLKR) AS DECIMAL(28,2)) AS RevenueLKR,
           CAST(SUM(COGSLKR) AS DECIMAL(28,2)) AS COGSLKR,
           CAST(SUM(GrossProfitLKR) AS DECIMAL(28,2)) AS GrossProfitLKR,
           CAST(SUM(FreightCostLKR) AS DECIMAL(28,2)) AS FreightCostLKR,
           CAST(SUM(OperatingExpenseLKR) AS DECIMAL(28,2)) AS OperatingExpenseLKR,
           CAST(SUM(ProductionLossLKR) AS DECIMAL(28,2)) AS ProductionLossLKR
    FROM Entries GROUP BY YearMonthKey
), b AS (
    SELECT a.*,CAST(GrossProfitLKR-FreightCostLKR AS DECIMAL(28,2)) AS ProfitAfterFreightLKR,
           CAST(GrossProfitLKR-FreightCostLKR-OperatingExpenseLKR-ProductionLossLKR AS DECIMAL(28,2)) AS OperatingProfitLKR
    FROM a
)
SELECT b.*,
       CAST(CAST(b.GrossProfitLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(b.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS GrossMarginPct,
       CAST(CAST(b.OperatingProfitLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(b.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OperatingMarginPct,
       CAST(CAST(b.FreightCostLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(b.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS FreightCostRatioPct
FROM b;
GO

-- 21. vw_ExecutiveKPIs
CREATE OR ALTER VIEW reporting.vw_ExecutiveKPIs
AS
-- Aggregates are each exactly one row, including an empty warehouse.
-- NULL measures mean no observations; NULL percentages mean undefined.
WITH p AS (
    SELECT SUM(ProcurementValueLKR) AS ProcurementValueLKR FROM reporting.vw_ProcurementMonthly
), i AS (
    SELECT MAX(SnapshotDateKey) AS SnapshotDateKey, SUM(InventoryValueLKR) AS InventoryValueLKR,
           COUNT_BIG(*) AS InventoryPositions,
           SUM(CONVERT(BIGINT,IsZeroStock)) AS ZeroStockPositions
    FROM reporting.vw_InventoryPosition
), pr AS (
    SELECT SUM(PlannedQuantity) AS PlannedQuantity,SUM(ProducedQuantity) AS ProducedQuantity,
           SUM(AcceptedQuantity) AS AcceptedQuantity,SUM(TotalProductionCostLKR) AS TotalProductionCostLKR
    FROM reporting.vw_ProductionMonthly
), oee AS (
    SELECT SUM(PlannedMinutes) AS PlannedMinutes,SUM(ProductiveIdealMinutes) AS ProductiveIdealMinutes
    FROM reporting.vw_ProductionOEEMonthly
), o AS (
    SELECT COUNT_BIG(*) AS SalesOrders,SUM(OrderedQuantity) AS OrderedQuantity,
           SUM(DispatchedQuantity) AS DispatchedQuantity,SUM(DeliveredQuantity) AS DeliveredQuantity,
           SUM(OutstandingQuantity) AS OutstandingQuantity,SUM(OverdueQuantity) AS OverdueQuantity,
           COUNT_BIG(CASE WHEN OTIFStatus IN ('Pass','Fail') THEN 1 END) AS EligibleOTIFOrders,
           COUNT_BIG(CASE WHEN OTIFStatus='Pass' THEN 1 END) AS PassedOTIFOrders
    FROM reporting.vw_OrderFulfillment
), s AS (
    SELECT SUM(CompletedShipments) AS CompletedShipments,SUM(OnTimeShipments) AS OnTimeShipments
    FROM reporting.vw_ShipmentMonthly
), ib AS (
    SELECT SUM(CompletedDeliveries) AS CompletedDeliveries,SUM(OnTimeDeliveries) AS OnTimeDeliveries
    FROM reporting.vw_InboundDeliveryMonthly
), fin AS (
    SELECT SUM(RevenueLKR) AS RevenueLKR,SUM(COGSLKR) AS COGSLKR,SUM(GrossProfitLKR) AS GrossProfitLKR,
           SUM(FreightCostLKR) AS FreightCostLKR,SUM(OperatingExpenseLKR) AS OperatingExpenseLKR,
           SUM(ProductionLossLKR) AS ProductionLossLKR,SUM(OperatingProfitLKR) AS OperatingProfitLKR
    FROM reporting.vw_MonthlyFinancials
)
SELECT c.AsOfDateKey,c.AsOfDate,p.ProcurementValueLKR,i.SnapshotDateKey,i.InventoryValueLKR,i.InventoryPositions,i.ZeroStockPositions,
       pr.PlannedQuantity,pr.ProducedQuantity,pr.AcceptedQuantity,pr.TotalProductionCostLKR,
       CAST(CAST(pr.ProducedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(pr.PlannedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS PlanAttainmentPct,
       CAST(CAST(oee.ProductiveIdealMinutes AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(oee.PlannedMinutes AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OEEPct,
       o.SalesOrders,o.OrderedQuantity,o.DispatchedQuantity,o.DeliveredQuantity,o.OutstandingQuantity,o.OverdueQuantity,
       o.EligibleOTIFOrders,o.PassedOTIFOrders,
       CAST(CAST(o.PassedOTIFOrders AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(o.EligibleOTIFOrders AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OTIFPct,
       CAST(CAST(o.DispatchedQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(o.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DispatchFulfillmentPct,
       CAST(CAST(o.DeliveredQuantity AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(o.OrderedQuantity AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS DeliveryFulfillmentPct,
       CAST(CAST(s.OnTimeShipments AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(s.CompletedShipments AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS ShipmentOnTimePct,
       CAST(CAST(ib.OnTimeDeliveries AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(ib.CompletedDeliveries AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS SupplierOnTimeDeliveryPct,
       fin.*,
       CAST(CAST(fin.GrossProfitLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(fin.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS GrossMarginPct,
       CAST(CAST(fin.OperatingProfitLKR AS DECIMAL(28,6)) * 100.0 / NULLIF(CAST(fin.RevenueLKR AS DECIMAL(28,6)),0) AS DECIMAL(19,6)) AS OperatingMarginPct
FROM reporting.vw_ReportingContext c CROSS JOIN p CROSS JOIN i CROSS JOIN pr CROSS JOIN oee
CROSS JOIN o CROSS JOIN s CROSS JOIN ib CROSS JOIN fin;
GO

DECLARE @Expected TABLE (ViewName SYSNAME PRIMARY KEY);
INSERT INTO @Expected VALUES
    (N'vw_ReportingContext'),
    (N'vw_ProcurementMonthly'),
    (N'vw_PurchaseOrderFulfillment'),
    (N'vw_GoodsReceiptMonthly'),
    (N'vw_InboundDeliveryMonthly'),
    (N'vw_InventoryMovementMonthly'),
    (N'vw_InventoryPosition'),
    (N'vw_InventoryReplenishment'),
    (N'vw_ProductionPlanMonthly'),
    (N'vw_ProductionMonthly'),
    (N'vw_ProductionOEEMonthly'),
    (N'vw_MaterialConsumptionMonthly'),
    (N'vw_QualityMonthly'),
    (N'vw_DefectPareto'),
    (N'vw_SalesMonthly'),
    (N'vw_OrderFulfillment'),
    (N'vw_ProductDemandMonthly'),
    (N'vw_ShipmentMonthly'),
    (N'vw_BudgetVariance'),
    (N'vw_MonthlyFinancials'),
    (N'vw_ExecutiveKPIs');
IF EXISTS (
    SELECT e.ViewName FROM @Expected e
    EXCEPT
    SELECT v.name FROM sys.views v WHERE v.schema_id=SCHEMA_ID(N'reporting')
)
    THROW 50790, 'Reporting view deployment incomplete.', 1;
COMMIT TRANSACTION;
SELECT e.ViewName, 'PASS' AS DeploymentStatus
FROM @Expected e ORDER BY e.ViewName;
SELECT COUNT(*) AS ViewsDeployed FROM @Expected;
GO
