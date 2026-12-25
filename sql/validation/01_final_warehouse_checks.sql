USE [IM_DW];
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
DECLARE @Checks TABLE (
    CheckName NVARCHAR(120) NOT NULL,
    Expected DECIMAL(28,6) NOT NULL,
    Actual DECIMAL(28,6) NULL,
    Tolerance DECIMAL(28,6) NOT NULL
);

-- Schema and grain checks against the frozen historical project contract.
INSERT @Checks VALUES
('Dimension tables',17,(SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID(N'dim')),0),
('Fact tables',18,(SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID(N'fact')),0),
('Reference tables',3,(SELECT COUNT(*) FROM sys.tables WHERE schema_id=SCHEMA_ID(N'ref')),0),
('Disabled or untrusted fact/ref foreign keys',0,
 (SELECT COUNT(*) FROM sys.foreign_keys WHERE OBJECT_SCHEMA_NAME(parent_object_id) IN ('fact','ref')
  AND (is_disabled=1 OR is_not_trusted=1)),0),
('Reporting cutoff',20251231,(SELECT AsOfDateKey FROM reporting.vw_ReportingContext),0);

DECLARE @Facts TABLE (TableName SYSNAME PRIMARY KEY, ExpectedRows BIGINT NOT NULL);
INSERT @Facts VALUES
('DepartmentBudget',1296),('GoodsReceipt',11211),('InboundDelivery',11211),
('InventoryMovement',113027),('InventoryPolicy',240),('InventorySnapshot',75735),
('MaterialConsumption',66208),('OperatingExpense',1296),('OutboundDelivery',23464),
('ProductionOperation',11745),('ProductionOrder',11745),('ProductionPlan',11745),
('PurchaseOrder',9519),('QualityDefect',104531),('QualityInspection',22953),
('SalesInvoice',23464),('SalesOrder',17038),('Shipment',23464);

DECLARE @Name SYSNAME, @Expected BIGINT, @Actual BIGINT, @SQL NVARCHAR(MAX), @Total BIGINT=0;
DECLARE facts CURSOR LOCAL FAST_FORWARD FOR SELECT TableName,ExpectedRows FROM @Facts;
OPEN facts;
FETCH NEXT FROM facts INTO @Name,@Expected;
WHILE @@FETCH_STATUS=0
BEGIN
    SET @SQL=N'SELECT @N=COUNT_BIG(*) FROM fact.'+QUOTENAME(@Name)+N';';
    EXEC sys.sp_executesql @SQL,N'@N BIGINT OUTPUT',@N=@Actual OUTPUT;
    INSERT @Checks VALUES (N'Fact.'+@Name,@Expected,@Actual,0);
    SET @Total+=@Actual;
    FETCH NEXT FROM facts INTO @Name,@Expected;
END;
CLOSE facts;
DEALLOCATE facts;
INSERT @Checks VALUES
('Fact total',539892,@Total,0),
('Reference.BillOfMaterials',330,(SELECT COUNT_BIG(*) FROM ref.BillOfMaterials),0),
('Reference.SupplierMaterial',237,(SELECT COUNT_BIG(*) FROM ref.SupplierMaterial),0),
('Reference.ExchangeRate',6576,(SELECT COUNT_BIG(*) FROM ref.ExchangeRate),0);

-- Materialize the expensive executive query once.
SELECT * INTO #KPI FROM reporting.vw_ExecutiveKPIs;
INSERT @Checks VALUES ('Executive KPI rows',1,(SELECT COUNT(*) FROM #KPI),0);
IF (SELECT COUNT(*) FROM #KPI)=1
BEGIN
    INSERT @Checks
    SELECT c.CheckName,c.Expected,c.Actual,c.Tolerance
    FROM #KPI k
    CROSS APPLY (VALUES
    ('Revenue LKR',16326805208.01,CAST(k.RevenueLKR AS DECIMAL(28,6)),0.05),
    ('COGS LKR',9000559643.81,CAST(k.COGSLKR AS DECIMAL(28,6)),0.05),
    ('Gross profit LKR',7326245564.20,CAST(k.GrossProfitLKR AS DECIMAL(28,6)),0.05),
    ('Operating profit LKR',6716038170.49,CAST(k.OperatingProfitLKR AS DECIMAL(28,6)),0.05),
    ('Weighted OEE percent',58.804436,CAST(k.OEEPct AS DECIMAL(28,6)),0.000001),
    ('OTIF percent',21.968408,CAST(k.OTIFPct AS DECIMAL(28,6)),0.000001),
    ('OTIF eligible orders',16460,CAST(k.EligibleOTIFOrders AS DECIMAL(28,6)),0),
    ('OTIF passed orders',3616,CAST(k.PassedOTIFOrders AS DECIMAL(28,6)),0),
    ('Sales orders',17038,CAST(k.SalesOrders AS DECIMAL(28,6)),0),
    ('Ordered units',4957466,CAST(k.OrderedQuantity AS DECIMAL(28,6)),0),
    ('Overdue units',730898,CAST(k.OverdueQuantity AS DECIMAL(28,6)),0),
    ('Inventory positions',405,CAST(k.InventoryPositions AS DECIMAL(28,6)),0),
    ('Zero stock positions',197,CAST(k.ZeroStockPositions AS DECIMAL(28,6)),0),
    ('Inventory value LKR',146906519.33,CAST(k.InventoryValueLKR AS DECIMAL(28,6)),0.05),
    ('Inventory snapshot cutoff',20251231,CAST(k.SnapshotDateKey AS DECIMAL(28,6)),0)
    ) c(CheckName,Expected,Actual,Tolerance);
END;

SELECT CheckName,Expected,Actual,Tolerance,
       CASE WHEN Actual IS NOT NULL AND ABS(Actual-Expected)<=Tolerance THEN 'PASS' ELSE 'FAIL' END AS Status
FROM @Checks ORDER BY CheckName;
SELECT COUNT(*) AS Checks,
       SUM(CASE WHEN Actual IS NOT NULL AND ABS(Actual-Expected)<=Tolerance THEN 1 ELSE 0 END) AS Passed,
       SUM(CASE WHEN Actual IS NULL OR ABS(Actual-Expected)>Tolerance THEN 1 ELSE 0 END) AS Failed
FROM @Checks;
IF EXISTS(SELECT 1 FROM @Checks WHERE Actual IS NULL OR ABS(Actual-Expected)>Tolerance)
    THROW 50999,'Final warehouse reconciliation failed.',1;
PRINT 'FINAL WAREHOUSE RECONCILIATION: PASS';
