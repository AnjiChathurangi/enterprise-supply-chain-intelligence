-- Step 7.9: structural and populated-data validation.
:ON ERROR EXIT
USE [IM_DW];
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @AsOfDateKey INT=(SELECT AsOfDateKey FROM reporting.vw_ReportingContext);
DECLARE @LatestSnapshotKey INT=(SELECT MAX(SnapshotDateKey) FROM fact.InventorySnapshot WHERE SnapshotDateKey BETWEEN 1 AND @AsOfDateKey);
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
 SELECT ViewName FROM @Expected EXCEPT
 SELECT name FROM sys.views WHERE schema_id=SCHEMA_ID(N'reporting')
) THROW 50791,'Missing reporting view.',1;

CREATE TABLE #ViewCounts (ViewName SYSNAME PRIMARY KEY, RecordCount BIGINT);
DECLARE @Name SYSNAME,@SQL NVARCHAR(MAX);
DECLARE views_cur CURSOR LOCAL FAST_FORWARD FOR SELECT ViewName FROM @Expected ORDER BY ViewName;
OPEN views_cur;
FETCH NEXT FROM views_cur INTO @Name;
WHILE @@FETCH_STATUS=0
BEGIN
 SET @SQL=N'INSERT INTO #ViewCounts SELECT @n,COUNT_BIG(*) FROM reporting.'+QUOTENAME(@Name)+N';';
 EXEC sys.sp_executesql @SQL,N'@n SYSNAME',@n=@Name;
 FETCH NEXT FROM views_cur INTO @Name;
END;
CLOSE views_cur;
DEALLOCATE views_cur;

DECLARE @Results TABLE (
 CheckName NVARCHAR(150) PRIMARY KEY,
 ExpectedValue DECIMAL(38,6), ActualValue DECIMAL(38,6)
);
INSERT INTO @Results VALUES (N'Purchase order item coverage',(SELECT COUNT_BIG(*) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(PurchaseOrderItems),0) FROM reporting.vw_ProcurementMonthly));
INSERT INTO @Results VALUES (N'Procurement value',(SELECT COALESCE(SUM(PurchaseAmountLKR),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProcurementValueLKR),0) FROM reporting.vw_ProcurementMonthly));
INSERT INTO @Results VALUES (N'PO OrderedQuantity',(SELECT COALESCE(SUM(OrderedQuantity),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderedQuantity),0) FROM reporting.vw_PurchaseOrderFulfillment));
INSERT INTO @Results VALUES (N'PO ReceivedQuantity',(SELECT COALESCE(SUM(ReceivedQuantity),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ReceivedQuantity),0) FROM reporting.vw_PurchaseOrderFulfillment));
INSERT INTO @Results VALUES (N'PO AcceptedQuantity',(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM reporting.vw_PurchaseOrderFulfillment));
INSERT INTO @Results VALUES (N'PO RejectedQuantity',(SELECT COALESCE(SUM(RejectedQuantity),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RejectedQuantity),0) FROM reporting.vw_PurchaseOrderFulfillment));
INSERT INTO @Results VALUES (N'PO OutstandingQuantity',(SELECT COALESCE(SUM(OutstandingQuantity),0) FROM fact.PurchaseOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OutstandingQuantity),0) FROM reporting.vw_PurchaseOrderFulfillment));
INSERT INTO @Results VALUES (N'Inbound delivery coverage',(SELECT COUNT_BIG(*) FROM fact.InboundDelivery WHERE DispatchDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(TotalDeliveries),0) FROM reporting.vw_InboundDeliveryMonthly));
INSERT INTO @Results VALUES (N'Goods receipt item coverage',(SELECT COUNT_BIG(*) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ReceiptItems),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Receipt ReceivedQuantity',(SELECT COALESCE(SUM(ReceivedQuantity),0) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ReceivedQuantity),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Receipt AcceptedQuantity',(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Receipt RejectedQuantity',(SELECT COALESCE(SUM(RejectedQuantity),0) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RejectedQuantity),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Receipt ReceivedValueLKR',(SELECT COALESCE(SUM(ReceivedValueLKR),0) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ReceivedValueLKR),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Receipt AcceptedValueLKR',(SELECT COALESCE(SUM(AcceptedValueLKR),0) FROM fact.GoodsReceipt WHERE ReceiptDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(AcceptedValueLKR),0) FROM reporting.vw_GoodsReceiptMonthly));
INSERT INTO @Results VALUES (N'Inventory movement coverage',(SELECT COUNT_BIG(*) FROM fact.InventoryMovement WHERE MovementDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(MovementCount),0) FROM reporting.vw_InventoryMovementMonthly));
INSERT INTO @Results VALUES (N'Inbound movement value',(SELECT COALESCE(SUM(CASE WHEN Direction='IN' THEN MovementValueLKR ELSE 0 END),0) FROM fact.InventoryMovement WHERE MovementDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(InboundValueLKR),0) FROM reporting.vw_InventoryMovementMonthly));
INSERT INTO @Results VALUES (N'Outbound movement value',(SELECT COALESCE(SUM(CASE WHEN Direction='OUT' THEN MovementValueLKR ELSE 0 END),0) FROM fact.InventoryMovement WHERE MovementDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OutboundValueLKR),0) FROM reporting.vw_InventoryMovementMonthly));
INSERT INTO @Results VALUES (N'Latest inventory position count',(SELECT COUNT_BIG(*) FROM fact.InventorySnapshot WHERE SnapshotDateKey=@LatestSnapshotKey),(SELECT COUNT_BIG(*) FROM reporting.vw_InventoryPosition));
INSERT INTO @Results VALUES (N'Latest inventory valuation',(SELECT COALESCE(SUM(InventoryValueLKR),0) FROM fact.InventorySnapshot WHERE SnapshotDateKey=@LatestSnapshotKey),(SELECT COALESCE(SUM(InventoryValueLKR),0) FROM reporting.vw_InventoryPosition));
INSERT INTO @Results VALUES (N'Latest policy grain coverage',(SELECT COUNT_BIG(*) FROM (SELECT WarehouseID,MaterialID FROM fact.InventoryPolicy WHERE EffectiveDateKey BETWEEN 1 AND @AsOfDateKey GROUP BY WarehouseID,MaterialID) x),(SELECT COUNT_BIG(*) FROM reporting.vw_InventoryReplenishment));
INSERT INTO @Results VALUES (N'Production plan coverage',(SELECT COUNT_BIG(*) FROM fact.ProductionPlan WHERE PlanDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProductionPlans),0) FROM reporting.vw_ProductionPlanMonthly));
INSERT INTO @Results VALUES (N'Production plan PlannedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,PlannedQuantity)),0) FROM fact.ProductionPlan WHERE PlanDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(PlannedQuantity),0) FROM reporting.vw_ProductionPlanMonthly));
INSERT INTO @Results VALUES (N'Production plan PlannedMinutes',(SELECT COALESCE(SUM(PlannedMinutes),0) FROM fact.ProductionPlan WHERE PlanDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(PlannedMinutes),0) FROM reporting.vw_ProductionPlanMonthly));
INSERT INTO @Results VALUES (N'Production order coverage',(SELECT COUNT_BIG(*) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProductionOrders),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order PlannedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,PlannedQuantity)),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(PlannedQuantity),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order ProducedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,ProducedQuantity)),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProducedQuantity),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order AcceptedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,AcceptedQuantity)),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order RejectedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,RejectedQuantity)),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RejectedQuantity),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order TotalProductionCostLKR',(SELECT COALESCE(SUM(TotalProductionCostLKR),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(TotalProductionCostLKR),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production order ProductionLossLKR',(SELECT COALESCE(SUM(ProductionLossLKR),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProductionLossLKR),0) FROM reporting.vw_ProductionMonthly));
INSERT INTO @Results VALUES (N'Production operation coverage',(SELECT COUNT_BIG(*) FROM fact.ProductionOperation WHERE OperationDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OperationCount),0) FROM reporting.vw_ProductionOEEMonthly));
INSERT INTO @Results VALUES (N'OEE PlannedMinutes',(SELECT COALESCE(SUM(PlannedMinutes),0) FROM fact.ProductionOperation WHERE OperationDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(PlannedMinutes),0) FROM reporting.vw_ProductionOEEMonthly));
INSERT INTO @Results VALUES (N'OEE OperatingMinutes',(SELECT COALESCE(SUM(OperatingMinutes),0) FROM fact.ProductionOperation WHERE OperationDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OperatingMinutes),0) FROM reporting.vw_ProductionOEEMonthly));
INSERT INTO @Results VALUES (N'OEE IdealProductionMinutes',(SELECT COALESCE(SUM(IdealCycleTimeMinutes*CONVERT(DECIMAL(12,0),ProducedQuantity)),0) FROM fact.ProductionOperation WHERE OperationDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(IdealProductionMinutes),0) FROM reporting.vw_ProductionOEEMonthly));
INSERT INTO @Results VALUES (N'OEE ProductiveIdealMinutes',(SELECT COALESCE(SUM(IdealCycleTimeMinutes*CONVERT(DECIMAL(12,0),AcceptedQuantity)),0) FROM fact.ProductionOperation WHERE OperationDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProductiveIdealMinutes),0) FROM reporting.vw_ProductionOEEMonthly));
INSERT INTO @Results VALUES (N'Material consumption coverage',(SELECT COUNT_BIG(*) FROM fact.MaterialConsumption WHERE ConsumptionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ConsumptionRecords),0) FROM reporting.vw_MaterialConsumptionMonthly));
INSERT INTO @Results VALUES (N'Material consumption value',(SELECT COALESCE(SUM(ConsumptionCostLKR),0) FROM fact.MaterialConsumption WHERE ConsumptionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ConsumptionCostLKR),0) FROM reporting.vw_MaterialConsumptionMonthly));
INSERT INTO @Results VALUES (N'Quality inspection coverage',(SELECT COUNT_BIG(*) FROM fact.QualityInspection WHERE InspectionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(InspectionCount),0) FROM reporting.vw_QualityMonthly));
INSERT INTO @Results VALUES (N'Inspection InspectedQuantity',(SELECT COALESCE(SUM(InspectedQuantity),0) FROM fact.QualityInspection WHERE InspectionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(InspectedQuantity),0) FROM reporting.vw_QualityMonthly));
INSERT INTO @Results VALUES (N'Inspection AcceptedQuantity',(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM fact.QualityInspection WHERE InspectionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(AcceptedQuantity),0) FROM reporting.vw_QualityMonthly));
INSERT INTO @Results VALUES (N'Inspection RejectedQuantity',(SELECT COALESCE(SUM(RejectedQuantity),0) FROM fact.QualityInspection WHERE InspectionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RejectedQuantity),0) FROM reporting.vw_QualityMonthly));
INSERT INTO @Results VALUES (N'Defect quantity checksum',(SELECT COALESCE(SUM(DefectQuantity),0) FROM fact.QualityDefect WHERE InspectionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(DefectQuantity),0) FROM reporting.vw_DefectPareto));
INSERT INTO @Results VALUES (N'Sales invoice coverage',(SELECT COUNT_BIG(*) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(InvoiceCount),0) FROM reporting.vw_SalesMonthly));
INSERT INTO @Results VALUES (N'Sales InvoicedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,InvoicedQuantity)),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(InvoicedQuantity),0) FROM reporting.vw_SalesMonthly));
INSERT INTO @Results VALUES (N'Sales RevenueLKR',(SELECT COALESCE(SUM(RevenueLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RevenueLKR),0) FROM reporting.vw_SalesMonthly));
INSERT INTO @Results VALUES (N'Sales COGSLKR',(SELECT COALESCE(SUM(COGSLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(COGSLKR),0) FROM reporting.vw_SalesMonthly));
INSERT INTO @Results VALUES (N'Sales GrossProfitLKR',(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM reporting.vw_SalesMonthly));
INSERT INTO @Results VALUES (N'Sales item coverage',(SELECT COUNT_BIG(*) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderItems),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Demand item coverage',(SELECT COUNT_BIG(*) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderItems),0) FROM reporting.vw_ProductDemandMonthly));
INSERT INTO @Results VALUES (N'Order OrderedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,OrderedQuantity)),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderedQuantity),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Order DispatchedQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,DispatchedQuantity)),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(DispatchedQuantity),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Order DeliveredQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,DeliveredQuantity)),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(DeliveredQuantity),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Order OutstandingQuantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,OutstandingQuantity)),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OutstandingQuantity),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Order value',(SELECT COALESCE(SUM(OrderAmountLKR),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderValueLKR),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Demand ordered quantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,OrderedQuantity)),0) FROM fact.SalesOrder WHERE OrderDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OrderedQuantity),0) FROM reporting.vw_ProductDemandMonthly));
INSERT INTO @Results VALUES (N'Outbound delivery dispatch quantity',(SELECT COALESCE(SUM(CONVERT(BIGINT,DispatchedQuantity)),0) FROM fact.OutboundDelivery WHERE DispatchDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(DispatchedQuantity),0) FROM reporting.vw_OrderFulfillment));
INSERT INTO @Results VALUES (N'Shipment coverage',(SELECT COUNT_BIG(*) FROM fact.Shipment WHERE ShipmentDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(TotalShipments),0) FROM reporting.vw_ShipmentMonthly));
INSERT INTO @Results VALUES (N'Shipment freight',(SELECT COALESCE(SUM(FreightCostLKR),0) FROM fact.Shipment WHERE ShipmentDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(FreightCostLKR),0) FROM reporting.vw_ShipmentMonthly));
INSERT INTO @Results VALUES (N'Budget row coverage',(SELECT COUNT_BIG(*) FROM fact.DepartmentBudget WHERE BudgetMonthDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COUNT_BIG(*) FROM reporting.vw_BudgetVariance));
INSERT INTO @Results VALUES (N'Budget amount version checksum',(SELECT COALESCE(SUM(BudgetAmountLKR),0) FROM fact.DepartmentBudget WHERE BudgetMonthDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(BudgetAmountLKR),0) FROM reporting.vw_BudgetVariance));
INSERT INTO @Results VALUES (N'Operating expense coverage',(SELECT COUNT_BIG(*) FROM fact.OperatingExpense WHERE ExpenseDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ExpenseCount),0) FROM reporting.vw_BudgetVariance));
INSERT INTO @Results VALUES (N'Budget actual expenses',(SELECT COALESCE(SUM(ExpenseAmountLKR),0) FROM fact.OperatingExpense WHERE ExpenseDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ActualExpenseLKR),0) FROM reporting.vw_BudgetVariance));
INSERT INTO @Results VALUES (N'Monthly finance RevenueLKR',(SELECT COALESCE(SUM(RevenueLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(RevenueLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly finance COGSLKR',(SELECT COALESCE(SUM(COGSLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(COGSLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly finance GrossProfitLKR',(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM fact.SalesInvoice WHERE InvoiceDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly finance FreightCostLKR',(SELECT COALESCE(SUM(FreightCostLKR),0) FROM fact.Shipment WHERE ShipmentDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(FreightCostLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly finance OperatingExpenseLKR',(SELECT COALESCE(SUM(ExpenseAmountLKR),0) FROM fact.OperatingExpense WHERE ExpenseDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(OperatingExpenseLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly finance ProductionLossLKR',(SELECT COALESCE(SUM(ProductionLossLKR),0) FROM fact.ProductionOrder WHERE ProductionDateKey BETWEEN 1 AND @AsOfDateKey),(SELECT COALESCE(SUM(ProductionLossLKR),0) FROM reporting.vw_MonthlyFinancials));
INSERT INTO @Results VALUES (N'Monthly operating profit identity',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_MonthlyFinancials WHERE OperatingProfitLKR<>GrossProfitLKR-FreightCostLKR-OperatingExpenseLKR-ProductionLossLKR));
INSERT INTO @Results VALUES (N'PO quantity identity',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_PurchaseOrderFulfillment WHERE OrderedQuantity<>ReceivedQuantity+OutstandingQuantity OR ReceivedQuantity<>AcceptedQuantity+RejectedQuantity));
INSERT INTO @Results VALUES (N'Inventory position duplicate grain',(SELECT 0),(SELECT COUNT_BIG(*) FROM (SELECT WarehouseID,ItemType,ItemID FROM reporting.vw_InventoryPosition GROUP BY WarehouseID,ItemType,ItemID HAVING COUNT_BIG(*)>1) x));
INSERT INTO @Results VALUES (N'Policy duplicate grain',(SELECT 0),(SELECT COUNT_BIG(*) FROM (SELECT WarehouseID,MaterialID FROM reporting.vw_InventoryReplenishment GROUP BY WarehouseID,MaterialID HAVING COUNT_BIG(*)>1) x));
INSERT INTO @Results VALUES (N'Order duplicate grain',(SELECT 0),(SELECT COUNT_BIG(*) FROM (SELECT SalesOrderID FROM reporting.vw_OrderFulfillment GROUP BY SalesOrderID HAVING COUNT_BIG(*)>1) x));
INSERT INTO @Results VALUES (N'Sales order header consistency',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_OrderFulfillment WHERE HeaderConsistent<>1));
INSERT INTO @Results VALUES (N'Unresolved outbound item',(SELECT 0),(SELECT COUNT_BIG(*) FROM fact.OutboundDelivery o LEFT JOIN fact.SalesOrder s ON s.SalesOrderItemID=o.SalesOrderItemID AND s.SalesOrderID=o.SalesOrderID WHERE o.DispatchDateKey BETWEEN 1 AND @AsOfDateKey AND s.SalesOrderItemID IS NULL));
INSERT INTO @Results VALUES (N'One shipment per outbound delivery',(SELECT 0),(SELECT COUNT_BIG(*) FROM (SELECT DISTINCT OutboundDeliveryID FROM fact.OutboundDelivery WHERE DispatchDateKey BETWEEN 1 AND @AsOfDateKey) o LEFT JOIN (SELECT OutboundDeliveryID,COUNT_BIG(*) AS n FROM fact.Shipment WHERE ShipmentDateKey BETWEEN 1 AND @AsOfDateKey GROUP BY OutboundDeliveryID) s ON s.OutboundDeliveryID=o.OutboundDeliveryID WHERE COALESCE(s.n,0)<>1));
INSERT INTO @Results VALUES (N'Shipment without outbound delivery',(SELECT 0),(SELECT COUNT_BIG(*) FROM fact.Shipment s WHERE s.ShipmentDateKey BETWEEN 1 AND @AsOfDateKey AND NOT EXISTS (SELECT 1 FROM fact.OutboundDelivery o WHERE o.OutboundDeliveryID=s.OutboundDeliveryID AND o.DispatchDateKey BETWEEN 1 AND @AsOfDateKey)));
INSERT INTO @Results VALUES (N'Order balance and recorded quantities',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_OrderFulfillment WHERE DeliveredQuantity>DispatchedQuantity OR DispatchedQuantity>OrderedQuantity OR OnTimeDeliveredQuantity>DeliveredQuantity OR RecordedDispatchedQuantity<>DispatchedQuantity OR RecordedDeliveredQuantity<>DeliveredQuantity OR RecordedOutstandingQuantity<>OutstandingQuantity OR UndeliveredQuantity<>OutstandingQuantity+InTransitQuantity));
INSERT INTO @Results VALUES (N'OTIF classification',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_OrderFulfillment WHERE (OTIFStatus='Pass' AND (RequestedDeliveryDateKey NOT BETWEEN 1 AND AsOfDateKey OR OnTimeDeliveredQuantity<OrderedQuantity)) OR (OTIFStatus='Not Yet Due' AND RequestedDeliveryDateKey<=AsOfDateKey)));
INSERT INTO @Results VALUES (N'Pareto final cumulative share',(SELECT 0),(SELECT COUNT_BIG(*) FROM (SELECT InspectionTypeKey,UnitOfMeasure,MAX(CumulativeSharePct) AS FinalPct FROM reporting.vw_DefectPareto GROUP BY InspectionTypeKey,UnitOfMeasure HAVING MAX(CumulativeSharePct)<>100) x));
INSERT INTO @Results VALUES (N'Undefined OEE denominators',(SELECT 0),(SELECT COUNT_BIG(*) FROM reporting.vw_ProductionOEEMonthly WHERE PlannedMinutes=0 AND OEEPct IS NOT NULL));
INSERT INTO @Results VALUES (N'Warehouse-only dependencies',(SELECT 0),(SELECT COUNT_BIG(*) FROM sys.sql_expression_dependencies d JOIN sys.views v ON v.object_id=d.referencing_id WHERE v.schema_id=SCHEMA_ID(N'reporting') AND (d.referenced_database_name IS NOT NULL OR d.referenced_server_name IS NOT NULL)));
INSERT INTO @Results VALUES (N'Executive singleton',(SELECT 1),(SELECT COUNT_BIG(*) FROM reporting.vw_ExecutiveKPIs));
INSERT INTO @Results VALUES (N'Executive RevenueLKR',(SELECT COALESCE(SUM(RevenueLKR),0) FROM reporting.vw_MonthlyFinancials),(SELECT COALESCE(SUM(RevenueLKR),0) FROM reporting.vw_ExecutiveKPIs));
INSERT INTO @Results VALUES (N'Executive GrossProfitLKR',(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM reporting.vw_MonthlyFinancials),(SELECT COALESCE(SUM(GrossProfitLKR),0) FROM reporting.vw_ExecutiveKPIs));
INSERT INTO @Results VALUES (N'Executive OperatingProfitLKR',(SELECT COALESCE(SUM(OperatingProfitLKR),0) FROM reporting.vw_MonthlyFinancials),(SELECT COALESCE(SUM(OperatingProfitLKR),0) FROM reporting.vw_ExecutiveKPIs));

SELECT ViewName,RecordCount FROM #ViewCounts ORDER BY ViewName;
SELECT CheckName,ExpectedValue,ActualValue,
       CASE WHEN ExpectedValue=ActualValue THEN 'PASS' ELSE 'FAIL' END AS ValidationStatus
FROM @Results ORDER BY CheckName;

DECLARE @FactRows BIGINT=(
 SELECT COALESCE(SUM(p.rows),0) FROM sys.partitions p
 JOIN sys.tables t ON t.object_id=p.object_id
 WHERE t.schema_id=SCHEMA_ID(N'fact') AND p.index_id IN (0,1)
);
SELECT (SELECT COUNT(*) FROM #ViewCounts) AS ViewsChecked,
       (SELECT COUNT(*) FROM @Results) AS ReconciliationChecks,
       (SELECT COUNT(*) FROM @Results WHERE ExpectedValue=ActualValue) AS PassedChecks,
       (SELECT COUNT(*) FROM @Results WHERE ExpectedValue IS NULL OR ActualValue IS NULL OR ExpectedValue<>ActualValue) AS FailedChecks,
       @FactRows AS WarehouseFactRows,
       CASE WHEN @FactRows=0 THEN 'STRUCTURAL_ONLY - facts empty'
            ELSE 'AS_OF_DATA - confirm full load separately' END AS ValidationScope;
IF EXISTS(SELECT 1 FROM @Results WHERE ExpectedValue IS NULL OR ActualValue IS NULL OR ExpectedValue<>ActualValue)
 THROW 50792,'Warehouse reporting validation failed.',1;
DROP TABLE #ViewCounts;
GO
