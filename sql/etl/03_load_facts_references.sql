-- Phase 08: initial warehouse load and repeatable snapshot-based upserts.
-- Deploy with sqlcmd -b. Do not execute the individual loaders directly.
:ON ERROR EXIT
USE [IM_DW];
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

CREATE OR ALTER PROCEDURE etl.usp_ApplyWarehouseRows
    @TargetSchema SYSNAME,@TargetTable SYSNAME,
    @BatchID BIGINT,@StagingBatchID BIGINT,@ExpectedRows BIGINT,
    @StartedAt DATETIME2(3)
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 50831,'Fact/reference load requires the caller transaction.',1;
    DECLARE @Registry TABLE (TargetSchema SYSNAME,TargetTable SYSNAME PRIMARY KEY,NaturalKey SYSNAME,SourceTable NVARCHAR(261));
    INSERT INTO @Registry VALUES
      ('ref','SupplierMaterial','SupplierMaterialID','staging.supplier_materials'),
      ('ref','BillOfMaterials','BOMID','staging.bill_of_materials'),
      ('ref','ExchangeRate','ExchangeRateID','staging.exchange_rates'),
      ('fact','PurchaseOrder','PurchaseOrderItemID','staging.purchase_order_items'),
      ('fact','InboundDelivery','InboundDeliveryID','staging.inbound_deliveries'),
      ('fact','GoodsReceipt','GoodsReceiptItemID','staging.goods_receipt_items'),
      ('fact','InventoryMovement','MovementID','staging.inventory_movements'),
      ('fact','InventorySnapshot','SnapshotID','staging.inventory_snapshots'),
      ('fact','InventoryPolicy','PolicyID','staging.inventory_policies'),
      ('fact','ProductionPlan','PlanID','staging.production_plans'),
      ('fact','ProductionOrder','ProductionOrderID','staging.production_orders'),
      ('fact','ProductionOperation','OperationID','staging.production_operations'),
      ('fact','MaterialConsumption','ConsumptionID','staging.material_consumption'),
      ('fact','QualityInspection','InspectionID','staging.quality_inspections'),
      ('fact','QualityDefect','DefectID','staging.quality_defects'),
      ('fact','SalesOrder','SalesOrderItemID','staging.sales_order_items'),
      ('fact','OutboundDelivery','OutboundDeliveryItemID','staging.outbound_delivery_items'),
      ('fact','SalesInvoice','InvoiceID','staging.sales_invoices'),
      ('fact','Shipment','ShipmentID','staging.shipments'),
      ('fact','DepartmentBudget','BudgetID','staging.department_budgets'),
      ('fact','OperatingExpense','ExpenseID','staging.operating_expenses');
    DECLARE @NK SYSNAME,@SourceTable NVARCHAR(261);
    SELECT @NK=NaturalKey,@SourceTable=SourceTable FROM @Registry WHERE TargetSchema=@TargetSchema AND TargetTable=@TargetTable;
    IF @NK IS NULL THROW 50832,'Unregistered warehouse target.',1;
    DECLARE @Target NVARCHAR(300)=QUOTENAME(@TargetSchema)+N'.'+QUOTENAME(@TargetTable),
            @Temp NVARCHAR(130)=QUOTENAME(N'#Map_'+@TargetTable),
            @TargetID INT=OBJECT_ID(QUOTENAME(@TargetSchema)+N'.'+QUOTENAME(@TargetTable)),
            @SQL NVARCHAR(MAX),@Cols NVARCHAR(MAX),@SourceCols NVARCHAR(MAX),
            @Set NVARCHAR(MAX),@CompareS NVARCHAR(MAX),@CompareT NVARCHAR(MAX),
            @N BIGINT=0,@I BIGINT=0,@U BIGINT=0,@Total BIGINT,@Unchanged BIGINT;
    SELECT @Cols=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @SourceCols=STRING_AGG(CONVERT(NVARCHAR(MAX),N's.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id)
    FROM sys.columns WHERE object_id=@TargetID AND is_identity=0
       AND name NOT IN ('BatchID','CreatedAtUTC','UpdatedAtUTC');
    SELECT @Set=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(name)+N'=s.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @CompareS=STRING_AGG(CONVERT(NVARCHAR(MAX),N's.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @CompareT=STRING_AGG(CONVERT(NVARCHAR(MAX),N't.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id)
    FROM sys.columns WHERE object_id=@TargetID AND is_identity=0
       AND name NOT IN ('BatchID','CreatedAtUTC','UpdatedAtUTC') AND name<>@NK;
    SET @SQL=N'
      SELECT @n=COUNT_BIG(*) FROM '+@Temp+N';
      IF @n<>@expected THROW 50833,''Mapped row count differs from the source grain.'',1;
      IF EXISTS(SELECT '+QUOTENAME(@NK)+N' FROM '+@Temp+N' GROUP BY '+QUOTENAME(@NK)+N' HAVING COUNT_BIG(*)>1)
         THROW 50834,''Duplicate mapped business key.'',1;
      -- Do not silently delete historical business rows if a source snapshot loses them.
      IF EXISTS(SELECT 1 FROM '+@Target+N' t WHERE NOT EXISTS(SELECT 1 FROM '+@Temp+N' s WHERE s.'+QUOTENAME(@NK)+N'=t.'+QUOTENAME(@NK)+N'))
         THROW 50835,''Existing target key absent from source snapshot; review deletion policy.'',1;
      UPDATE t SET '+@Set+N', BatchID=@batch, UpdatedAtUTC=SYSUTCDATETIME()
      FROM '+@Target+N' t JOIN '+@Temp+N' s ON t.'+QUOTENAME(@NK)+N'=s.'+QUOTENAME(@NK)+N'
      WHERE EXISTS(SELECT '+@CompareS+N' EXCEPT SELECT '+@CompareT+N');
      SET @u=ROWCOUNT_BIG();
      INSERT INTO '+@Target+N'('+@Cols+N',BatchID)
        SELECT '+@SourceCols+N',@batch FROM '+@Temp+N' s
        WHERE NOT EXISTS(SELECT 1 FROM '+@Target+N' t WHERE t.'+QUOTENAME(@NK)+N'=s.'+QUOTENAME(@NK)+N');
      SET @i=ROWCOUNT_BIG();
      SELECT @total=COUNT_BIG(*) FROM '+@Target+N';
      IF @total<>@expected THROW 50836,''Warehouse target record count mismatch.'',1;';
    EXEC sys.sp_executesql @SQL,N'@expected BIGINT,@batch BIGINT,@n BIGINT OUTPUT,@i BIGINT OUTPUT,@u BIGINT OUTPUT,@total BIGINT OUTPUT',
       @expected=@ExpectedRows,@batch=@BatchID,@n=@N OUTPUT,@i=@I OUTPUT,@u=@U OUTPUT,@total=@Total OUTPUT;
    SET @Unchanged=@N-@I-@U;
    DECLARE @TargetName NVARCHAR(261)=@TargetSchema+N'.'+@TargetTable;
    EXEC etl.usp_RecordWarehouseLoad @BatchID,@StagingBatchID,@SourceTable,@TargetName,
        'KEY_COMPARISON',@StartedAt,@N,@I,@U,@Unchanged;
END;
GO

CREATE OR ALTER PROCEDURE etl.usp_LoadWarehouseFactsAndReferences
    @BatchID BIGINT,@StagingBatchID BIGINT
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 50837,'Fact/reference load requires the caller transaction.',1;
    DECLARE @StartedAt DATETIME2(3),@ExpectedRows BIGINT;

    -- ref.SupplierMaterial: one mapped row per staging.supplier_materials business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.supplier_materials;
    SELECT TOP (0) [SupplierMaterialID], [SupplierKey], [MaterialKey], [CurrencyKey], [UnitPrice], [UnitPriceLKR], [LeadTimeDays], [MinimumOrderQuantity], [IsPreferredSupplier], [SupplierMaterialStatus] INTO #Map_SupplierMaterial FROM ref.SupplierMaterial;
    INSERT INTO #Map_SupplierMaterial ([SupplierMaterialID], [SupplierKey], [MaterialKey], [CurrencyKey], [UnitPrice], [UnitPriceLKR], [LeadTimeDays], [MinimumOrderQuantity], [IsPreferredSupplier], [SupplierMaterialStatus])
    SELECT s.supplier_material_id AS [SupplierMaterialID],
        u.SupplierKey AS [SupplierKey],
        m.MaterialKey AS [MaterialKey],
        c.CurrencyKey AS [CurrencyKey],
        s.unit_price AS [UnitPrice],
        s.unit_price_lkr AS [UnitPriceLKR],
        s.lead_time_days AS [LeadTimeDays],
        s.minimum_order_quantity AS [MinimumOrderQuantity],
        s.is_preferred_supplier AS [IsPreferredSupplier],
        s.supplier_material_status AS [SupplierMaterialStatus]
    FROM staging.supplier_materials s
    LEFT JOIN dim.Supplier u ON u.SupplierID=s.supplier_id AND u.SupplierKey>0 AND u.IsCurrent=1
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.IsCurrent=1
    LEFT JOIN dim.Currency c ON c.CurrencyCode=s.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_SupplierMaterial ON #Map_SupplierMaterial([SupplierMaterialID]);
    EXEC etl.usp_ApplyWarehouseRows N'ref',N'SupplierMaterial',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_SupplierMaterial;

    -- ref.BillOfMaterials: one mapped row per staging.bill_of_materials business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.bill_of_materials;
    SELECT TOP (0) [BOMID], [ProductKey], [MaterialKey], [QuantityPerUnit], [UnitOfMeasure], [WastageRate], [GrossQuantityPerUnit], [StandardMaterialCostLKR], [BOMVersion], [BOMStatus] INTO #Map_BillOfMaterials FROM ref.BillOfMaterials;
    INSERT INTO #Map_BillOfMaterials ([BOMID], [ProductKey], [MaterialKey], [QuantityPerUnit], [UnitOfMeasure], [WastageRate], [GrossQuantityPerUnit], [StandardMaterialCostLKR], [BOMVersion], [BOMStatus])
    SELECT s.bom_id AS [BOMID],
        p.ProductKey AS [ProductKey],
        m.MaterialKey AS [MaterialKey],
        s.quantity_per_unit AS [QuantityPerUnit],
        s.unit_of_measure AS [UnitOfMeasure],
        s.wastage_rate AS [WastageRate],
        s.gross_quantity_per_unit AS [GrossQuantityPerUnit],
        s.standard_material_cost_lkr AS [StandardMaterialCostLKR],
        s.bom_version AS [BOMVersion],
        s.bom_status AS [BOMStatus]
    FROM staging.bill_of_materials s
    LEFT JOIN dim.Product p ON p.ProductID=s.product_id AND p.ProductKey>0 AND p.IsCurrent=1
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.IsCurrent=1;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_BillOfMaterials ON #Map_BillOfMaterials([BOMID]);
    EXEC etl.usp_ApplyWarehouseRows N'ref',N'BillOfMaterials',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_BillOfMaterials;

    -- ref.ExchangeRate: one mapped row per staging.exchange_rates business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.exchange_rates;
    SELECT TOP (0) [ExchangeRateID], [RateDateKey], [CurrencyKey], [BaseCurrencyKey], [ExchangeRate], [RateType] INTO #Map_ExchangeRate FROM ref.ExchangeRate;
    INSERT INTO #Map_ExchangeRate ([ExchangeRateID], [RateDateKey], [CurrencyKey], [BaseCurrencyKey], [ExchangeRate], [RateType])
    SELECT s.exchange_rate_id AS [ExchangeRateID],
        CONVERT(INT,CONVERT(CHAR(8),s.rate_date,112)) AS [RateDateKey],
        c.CurrencyKey AS [CurrencyKey],
        b.CurrencyKey AS [BaseCurrencyKey],
        s.exchange_rate AS [ExchangeRate],
        s.rate_type AS [RateType]
    FROM staging.exchange_rates s
    LEFT JOIN dim.Currency c ON c.CurrencyCode=s.currency_code AND c.CurrencyKey>0
    LEFT JOIN dim.Currency b ON b.CurrencyCode=s.base_currency AND b.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_ExchangeRate ON #Map_ExchangeRate([ExchangeRateID]);
    EXEC etl.usp_ApplyWarehouseRows N'ref',N'ExchangeRate',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_ExchangeRate;

    -- fact.PurchaseOrder: one mapped row per staging.purchase_order_items business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.purchase_order_items;
    SELECT TOP (0) [OrderDateKey], [ExpectedDeliveryDateKey], [SupplierKey], [MaterialKey], [WarehouseKey], [FactoryKey], [CurrencyKey], [PurchaseOrderID], [PurchaseOrderItemID], [PurchaseRequisitionID], [OrderedQuantity], [ReceivedQuantity], [AcceptedQuantity], [RejectedQuantity], [OutstandingQuantity], [UnitPrice], [UnitPriceLKR], [ExchangeRate], [PurchaseAmount], [PurchaseAmountLKR], [UnitOfMeasure], [PaymentTermsDays], [PurchaseOrderStatus], [ItemStatus] INTO #Map_PurchaseOrder FROM fact.PurchaseOrder;
    INSERT INTO #Map_PurchaseOrder ([OrderDateKey], [ExpectedDeliveryDateKey], [SupplierKey], [MaterialKey], [WarehouseKey], [FactoryKey], [CurrencyKey], [PurchaseOrderID], [PurchaseOrderItemID], [PurchaseRequisitionID], [OrderedQuantity], [ReceivedQuantity], [AcceptedQuantity], [RejectedQuantity], [OutstandingQuantity], [UnitPrice], [UnitPriceLKR], [ExchangeRate], [PurchaseAmount], [PurchaseAmountLKR], [UnitOfMeasure], [PaymentTermsDays], [PurchaseOrderStatus], [ItemStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),h.order_date,112)) AS [OrderDateKey],
        CONVERT(INT,CONVERT(CHAR(8),h.expected_delivery_date,112)) AS [ExpectedDeliveryDateKey],
        u.SupplierKey AS [SupplierKey],
        m.MaterialKey AS [MaterialKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        c.CurrencyKey AS [CurrencyKey],
        h.po_id AS [PurchaseOrderID],
        s.po_item_id AS [PurchaseOrderItemID],
        s.pr_id AS [PurchaseRequisitionID],
        s.ordered_quantity AS [OrderedQuantity],
        s.received_quantity AS [ReceivedQuantity],
        s.accepted_quantity AS [AcceptedQuantity],
        s.rejected_quantity AS [RejectedQuantity],
        s.outstanding_quantity AS [OutstandingQuantity],
        s.unit_price AS [UnitPrice],
        s.unit_price_lkr AS [UnitPriceLKR],
        h.exchange_rate AS [ExchangeRate],
        s.line_amount AS [PurchaseAmount],
        s.line_amount_lkr AS [PurchaseAmountLKR],
        s.unit_of_measure AS [UnitOfMeasure],
        h.payment_terms_days AS [PaymentTermsDays],
        h.po_status AS [PurchaseOrderStatus],
        s.item_status AS [ItemStatus]
    FROM staging.purchase_order_items s
    JOIN staging.purchase_orders h ON h.po_id=s.po_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=h.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Supplier u ON u.SupplierID=h.supplier_id AND u.SupplierKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),h.order_date) AND CONVERT(DATETIME2(3),h.order_date)<u.EffectiveTo
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.EffectiveFrom<=CONVERT(DATETIME2(3),h.order_date) AND CONVERT(DATETIME2(3),h.order_date)<m.EffectiveTo
    LEFT JOIN dim.Currency c ON c.CurrencyCode=h.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_PurchaseOrder ON #Map_PurchaseOrder([PurchaseOrderItemID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'PurchaseOrder',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_PurchaseOrder;

    -- fact.InboundDelivery: one mapped row per staging.inbound_deliveries business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.inbound_deliveries;
    SELECT TOP (0) [DispatchDateKey], [ExpectedDeliveryDateKey], [ActualDeliveryDateKey], [SupplierKey], [WarehouseKey], [FactoryKey], [InboundDeliveryID], [PurchaseOrderID], [DeliveryLeadTimeDays], [DeliveryDelayDays], [IsDelivered], [IsOnTime], [DeliveryStatus] INTO #Map_InboundDelivery FROM fact.InboundDelivery;
    INSERT INTO #Map_InboundDelivery ([DispatchDateKey], [ExpectedDeliveryDateKey], [ActualDeliveryDateKey], [SupplierKey], [WarehouseKey], [FactoryKey], [InboundDeliveryID], [PurchaseOrderID], [DeliveryLeadTimeDays], [DeliveryDelayDays], [IsDelivered], [IsOnTime], [DeliveryStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.dispatch_date,112)) AS [DispatchDateKey],
        CONVERT(INT,CONVERT(CHAR(8),s.expected_delivery_date,112)) AS [ExpectedDeliveryDateKey],
        COALESCE(CONVERT(INT,CONVERT(CHAR(8),s.actual_delivery_date,112)),-3) AS [ActualDeliveryDateKey],
        u.SupplierKey AS [SupplierKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        s.ibd_id AS [InboundDeliveryID],
        s.po_id AS [PurchaseOrderID],
        DATEDIFF(DAY,s.dispatch_date,s.actual_delivery_date) AS [DeliveryLeadTimeDays],
        DATEDIFF(DAY,s.expected_delivery_date,s.actual_delivery_date) AS [DeliveryDelayDays],
        CONVERT(BIT,CASE WHEN s.actual_delivery_date IS NULL THEN 0 ELSE 1 END) AS [IsDelivered],
        CONVERT(BIT,CASE WHEN s.actual_delivery_date IS NULL THEN NULL WHEN s.actual_delivery_date<=s.expected_delivery_date THEN 1 ELSE 0 END) AS [IsOnTime],
        s.delivery_status AS [DeliveryStatus]
    FROM staging.inbound_deliveries s
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=s.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Supplier u ON u.SupplierID=s.supplier_id AND u.SupplierKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),s.dispatch_date) AND CONVERT(DATETIME2(3),s.dispatch_date)<u.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_InboundDelivery ON #Map_InboundDelivery([InboundDeliveryID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'InboundDelivery',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_InboundDelivery;

    -- fact.GoodsReceipt: one mapped row per staging.goods_receipt_items business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.goods_receipt_items;
    SELECT TOP (0) [ReceiptDateKey], [SupplierKey], [MaterialKey], [WarehouseKey], [FactoryKey], [GoodsReceiptID], [GoodsReceiptItemID], [InboundDeliveryID], [PurchaseOrderID], [PurchaseOrderItemID], [ReceivedQuantity], [AcceptedQuantity], [RejectedQuantity], [UnitCostLKR], [ReceivedValueLKR], [AcceptedValueLKR], [UnitOfMeasure], [ReceiptStatus] INTO #Map_GoodsReceipt FROM fact.GoodsReceipt;
    INSERT INTO #Map_GoodsReceipt ([ReceiptDateKey], [SupplierKey], [MaterialKey], [WarehouseKey], [FactoryKey], [GoodsReceiptID], [GoodsReceiptItemID], [InboundDeliveryID], [PurchaseOrderID], [PurchaseOrderItemID], [ReceivedQuantity], [AcceptedQuantity], [RejectedQuantity], [UnitCostLKR], [ReceivedValueLKR], [AcceptedValueLKR], [UnitOfMeasure], [ReceiptStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),h.receipt_date,112)) AS [ReceiptDateKey],
        u.SupplierKey AS [SupplierKey],
        m.MaterialKey AS [MaterialKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        h.grn_id AS [GoodsReceiptID],
        s.grn_item_id AS [GoodsReceiptItemID],
        h.ibd_id AS [InboundDeliveryID],
        b.po_id AS [PurchaseOrderID],
        s.po_item_id AS [PurchaseOrderItemID],
        s.received_quantity AS [ReceivedQuantity],
        s.accepted_quantity AS [AcceptedQuantity],
        s.rejected_quantity AS [RejectedQuantity],
        s.unit_cost_lkr AS [UnitCostLKR],
        s.received_value_lkr AS [ReceivedValueLKR],
        s.accepted_value_lkr AS [AcceptedValueLKR],
        s.unit_of_measure AS [UnitOfMeasure],
        h.receipt_status AS [ReceiptStatus]
    FROM staging.goods_receipt_items s
    JOIN staging.goods_receipts h ON h.grn_id=s.grn_id
    JOIN staging.inbound_deliveries b ON b.ibd_id=h.ibd_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=h.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Supplier u ON u.SupplierID=b.supplier_id AND u.SupplierKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),h.receipt_date) AND CONVERT(DATETIME2(3),h.receipt_date)<u.EffectiveTo
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.EffectiveFrom<=CONVERT(DATETIME2(3),h.receipt_date) AND CONVERT(DATETIME2(3),h.receipt_date)<m.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_GoodsReceipt ON #Map_GoodsReceipt([GoodsReceiptItemID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'GoodsReceipt',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_GoodsReceipt;

    -- fact.InventoryMovement: one mapped row per staging.inventory_movements business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.inventory_movements;
    SELECT TOP (0) [MovementDateKey], [WarehouseKey], [FactoryKey], [ItemKey], [MovementTypeKey], [MovementID], [ReferenceType], [ReferenceID], [MovementQuantity], [OpeningQuantity], [ClosingQuantity], [UnitCostLKR], [MovementValueLKR], [OpeningValueLKR], [ClosingValueLKR], [Direction], [UnitOfMeasure] INTO #Map_InventoryMovement FROM fact.InventoryMovement;
    INSERT INTO #Map_InventoryMovement ([MovementDateKey], [WarehouseKey], [FactoryKey], [ItemKey], [MovementTypeKey], [MovementID], [ReferenceType], [ReferenceID], [MovementQuantity], [OpeningQuantity], [ClosingQuantity], [UnitCostLKR], [MovementValueLKR], [OpeningValueLKR], [ClosingValueLKR], [Direction], [UnitOfMeasure])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.movement_date,112)) AS [MovementDateKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        i.ItemKey AS [ItemKey],
        mt.MovementTypeKey AS [MovementTypeKey],
        s.movement_id AS [MovementID],
        s.reference_type AS [ReferenceType],
        s.reference_id AS [ReferenceID],
        s.quantity AS [MovementQuantity],
        s.opening_quantity AS [OpeningQuantity],
        s.closing_quantity AS [ClosingQuantity],
        s.unit_cost_lkr AS [UnitCostLKR],
        s.movement_value_lkr AS [MovementValueLKR],
        s.opening_value_lkr AS [OpeningValueLKR],
        s.closing_value_lkr AS [ClosingValueLKR],
        s.direction AS [Direction],
        i.UnitOfMeasure AS [UnitOfMeasure]
    FROM staging.inventory_movements s
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=s.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Item i ON i.ItemID=s.item_id AND i.ItemType=s.item_type AND i.ItemKey>0 AND i.EffectiveFrom<=CONVERT(DATETIME2(3),s.movement_date) AND CONVERT(DATETIME2(3),s.movement_date)<i.EffectiveTo
    LEFT JOIN dim.MovementType mt ON mt.MovementTypeCode=s.movement_type AND mt.MovementTypeKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_InventoryMovement ON #Map_InventoryMovement([MovementID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'InventoryMovement',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_InventoryMovement;

    -- fact.InventorySnapshot: one mapped row per staging.inventory_snapshots business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.inventory_snapshots;
    SELECT TOP (0) [SnapshotDateKey], [WarehouseKey], [FactoryKey], [ItemKey], [SnapshotID], [WarehouseID], [ItemType], [ItemID], [StockQuantity], [AverageUnitCostLKR], [InventoryValueLKR], [UnitOfMeasure] INTO #Map_InventorySnapshot FROM fact.InventorySnapshot;
    INSERT INTO #Map_InventorySnapshot ([SnapshotDateKey], [WarehouseKey], [FactoryKey], [ItemKey], [SnapshotID], [WarehouseID], [ItemType], [ItemID], [StockQuantity], [AverageUnitCostLKR], [InventoryValueLKR], [UnitOfMeasure])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.snapshot_date,112)) AS [SnapshotDateKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        i.ItemKey AS [ItemKey],
        s.snapshot_id AS [SnapshotID],
        s.warehouse_id AS [WarehouseID],
        s.item_type AS [ItemType],
        s.item_id AS [ItemID],
        s.stock_quantity AS [StockQuantity],
        s.average_unit_cost_lkr AS [AverageUnitCostLKR],
        s.inventory_value_lkr AS [InventoryValueLKR],
        i.UnitOfMeasure AS [UnitOfMeasure]
    FROM staging.inventory_snapshots s
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=s.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Item i ON i.ItemID=s.item_id AND i.ItemType=s.item_type AND i.ItemKey>0 AND i.EffectiveFrom<=CONVERT(DATETIME2(3),s.snapshot_date) AND CONVERT(DATETIME2(3),s.snapshot_date)<i.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_InventorySnapshot ON #Map_InventorySnapshot([SnapshotID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'InventorySnapshot',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_InventorySnapshot;

    -- fact.InventoryPolicy: one mapped row per staging.inventory_policies business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.inventory_policies;
    SELECT TOP (0) [EffectiveDateKey], [WarehouseKey], [FactoryKey], [MaterialKey], [PreferredSupplierKey], [PolicyID], [WarehouseID], [MaterialID], [AverageDailyDemand], [DailyDemandStd], [LeadTimeDays], [TargetServiceLevel], [SafetyStock], [ReorderPoint], [TargetStock], [MinimumOrderQuantity], [CoverageDays], [UnitOfMeasure], [PolicyStatus] INTO #Map_InventoryPolicy FROM fact.InventoryPolicy;
    INSERT INTO #Map_InventoryPolicy ([EffectiveDateKey], [WarehouseKey], [FactoryKey], [MaterialKey], [PreferredSupplierKey], [PolicyID], [WarehouseID], [MaterialID], [AverageDailyDemand], [DailyDemandStd], [LeadTimeDays], [TargetServiceLevel], [SafetyStock], [ReorderPoint], [TargetStock], [MinimumOrderQuantity], [CoverageDays], [UnitOfMeasure], [PolicyStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.effective_date,112)) AS [EffectiveDateKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        m.MaterialKey AS [MaterialKey],
        u.SupplierKey AS [PreferredSupplierKey],
        s.policy_id AS [PolicyID],
        s.warehouse_id AS [WarehouseID],
        s.material_id AS [MaterialID],
        s.average_daily_demand AS [AverageDailyDemand],
        s.daily_demand_std AS [DailyDemandStd],
        s.lead_time_days AS [LeadTimeDays],
        s.target_service_level AS [TargetServiceLevel],
        s.safety_stock AS [SafetyStock],
        s.reorder_point AS [ReorderPoint],
        s.target_stock AS [TargetStock],
        s.minimum_order_quantity AS [MinimumOrderQuantity],
        s.coverage_days AS [CoverageDays],
        s.unit_of_measure AS [UnitOfMeasure],
        s.policy_status AS [PolicyStatus]
    FROM staging.inventory_policies s
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=s.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.EffectiveFrom<=CONVERT(DATETIME2(3),s.effective_date) AND CONVERT(DATETIME2(3),s.effective_date)<m.EffectiveTo
    LEFT JOIN dim.Supplier u ON u.SupplierID=s.preferred_supplier_id AND u.SupplierKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),s.effective_date) AND CONVERT(DATETIME2(3),s.effective_date)<u.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_InventoryPolicy ON #Map_InventoryPolicy([PolicyID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'InventoryPolicy',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_InventoryPolicy;

    -- fact.ProductionPlan: one mapped row per staging.production_plans business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.production_plans;
    SELECT TOP (0) [PlanDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [PlanID], [PlannedQuantity], [PlannedMinutes], [PlanStatus] INTO #Map_ProductionPlan FROM fact.ProductionPlan;
    INSERT INTO #Map_ProductionPlan ([PlanDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [PlanID], [PlannedQuantity], [PlannedMinutes], [PlanStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.plan_date,112)) AS [PlanDateKey],
        f.FactoryKey AS [FactoryKey],
        l.ProductionLineKey AS [ProductionLineKey],
        p.ProductKey AS [ProductKey],
        s.plan_id AS [PlanID],
        s.planned_quantity AS [PlannedQuantity],
        s.planned_minutes AS [PlannedMinutes],
        s.plan_status AS [PlanStatus]
    FROM staging.production_plans s
    LEFT JOIN dim.Factory f ON f.FactoryID=s.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.ProductionLine l ON l.LineID=s.line_id AND l.ProductionLineKey>0
    LEFT JOIN dim.Product p ON p.ProductID=s.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),s.plan_date) AND CONVERT(DATETIME2(3),s.plan_date)<p.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_ProductionPlan ON #Map_ProductionPlan([PlanID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'ProductionPlan',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_ProductionPlan;

    -- fact.ProductionOrder: one mapped row per staging.production_orders business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.production_orders;
    SELECT TOP (0) [ProductionDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [ProductionOrderID], [PlanID], [PlannedQuantity], [ProducedQuantity], [AcceptedQuantity], [RejectedQuantity], [MaterialCostLKR], [LabourCostLKR], [OverheadCostLKR], [TotalProductionCostLKR], [ActualUnitCostLKR], [StandardUnitCostLKR], [ProductionLossLKR], [ProductionStatus] INTO #Map_ProductionOrder FROM fact.ProductionOrder;
    INSERT INTO #Map_ProductionOrder ([ProductionDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [ProductionOrderID], [PlanID], [PlannedQuantity], [ProducedQuantity], [AcceptedQuantity], [RejectedQuantity], [MaterialCostLKR], [LabourCostLKR], [OverheadCostLKR], [TotalProductionCostLKR], [ActualUnitCostLKR], [StandardUnitCostLKR], [ProductionLossLKR], [ProductionStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.production_date,112)) AS [ProductionDateKey],
        f.FactoryKey AS [FactoryKey],
        l.ProductionLineKey AS [ProductionLineKey],
        p.ProductKey AS [ProductKey],
        s.production_order_id AS [ProductionOrderID],
        s.plan_id AS [PlanID],
        s.planned_quantity AS [PlannedQuantity],
        s.produced_quantity AS [ProducedQuantity],
        s.accepted_quantity AS [AcceptedQuantity],
        s.rejected_quantity AS [RejectedQuantity],
        s.material_cost_lkr AS [MaterialCostLKR],
        s.labour_cost_lkr AS [LabourCostLKR],
        s.overhead_cost_lkr AS [OverheadCostLKR],
        s.total_production_cost_lkr AS [TotalProductionCostLKR],
        s.actual_unit_cost_lkr AS [ActualUnitCostLKR],
        p.StandardUnitCostLKR AS [StandardUnitCostLKR],
        s.production_loss_lkr AS [ProductionLossLKR],
        s.production_status AS [ProductionStatus]
    FROM staging.production_orders s
    LEFT JOIN dim.Factory f ON f.FactoryID=s.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.ProductionLine l ON l.LineID=s.line_id AND l.ProductionLineKey>0
    LEFT JOIN dim.Product p ON p.ProductID=s.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),s.production_date) AND CONVERT(DATETIME2(3),s.production_date)<p.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_ProductionOrder ON #Map_ProductionOrder([ProductionOrderID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'ProductionOrder',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_ProductionOrder;

    -- fact.ProductionOperation: one mapped row per staging.production_operations business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.production_operations;
    SELECT TOP (0) [OperationDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [OperationID], [ProductionOrderID], [OperationName], [PlannedMinutes], [DowntimeMinutes], [IdleMinutes], [OperatingMinutes], [IdealCycleTimeMinutes], [IdealProductionMinutes], [ProducedQuantity], [AcceptedQuantity] INTO #Map_ProductionOperation FROM fact.ProductionOperation;
    INSERT INTO #Map_ProductionOperation ([OperationDateKey], [FactoryKey], [ProductionLineKey], [ProductKey], [OperationID], [ProductionOrderID], [OperationName], [PlannedMinutes], [DowntimeMinutes], [IdleMinutes], [OperatingMinutes], [IdealCycleTimeMinutes], [IdealProductionMinutes], [ProducedQuantity], [AcceptedQuantity])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.operation_date,112)) AS [OperationDateKey],
        f.FactoryKey AS [FactoryKey],
        l.ProductionLineKey AS [ProductionLineKey],
        p.ProductKey AS [ProductKey],
        s.operation_id AS [OperationID],
        s.production_order_id AS [ProductionOrderID],
        s.operation_name AS [OperationName],
        s.planned_minutes AS [PlannedMinutes],
        s.downtime_minutes AS [DowntimeMinutes],
        s.idle_minutes AS [IdleMinutes],
        s.operating_minutes AS [OperatingMinutes],
        s.ideal_cycle_time_minutes AS [IdealCycleTimeMinutes],
        s.ideal_cycle_time_minutes*CONVERT(DECIMAL(12,0),s.produced_quantity) AS [IdealProductionMinutes],
        s.produced_quantity AS [ProducedQuantity],
        s.accepted_quantity AS [AcceptedQuantity]
    FROM staging.production_operations s
    JOIN staging.production_orders h ON h.production_order_id=s.production_order_id
    LEFT JOIN dim.Factory f ON f.FactoryID=h.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.ProductionLine l ON l.LineID=s.line_id AND l.ProductionLineKey>0
    LEFT JOIN dim.Product p ON p.ProductID=h.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),s.operation_date) AND CONVERT(DATETIME2(3),s.operation_date)<p.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_ProductionOperation ON #Map_ProductionOperation([OperationID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'ProductionOperation',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_ProductionOperation;

    -- fact.MaterialConsumption: one mapped row per staging.material_consumption business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.material_consumption;
    SELECT TOP (0) [ConsumptionDateKey], [WarehouseKey], [FactoryKey], [ProductionLineKey], [ProductKey], [MaterialKey], [ConsumptionID], [ProductionOrderID], [ConsumedQuantity], [UnitCostLKR], [ConsumptionCostLKR], [UnitOfMeasure] INTO #Map_MaterialConsumption FROM fact.MaterialConsumption;
    INSERT INTO #Map_MaterialConsumption ([ConsumptionDateKey], [WarehouseKey], [FactoryKey], [ProductionLineKey], [ProductKey], [MaterialKey], [ConsumptionID], [ProductionOrderID], [ConsumedQuantity], [UnitCostLKR], [ConsumptionCostLKR], [UnitOfMeasure])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.consumption_date,112)) AS [ConsumptionDateKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        l.ProductionLineKey AS [ProductionLineKey],
        p.ProductKey AS [ProductKey],
        m.MaterialKey AS [MaterialKey],
        s.consumption_id AS [ConsumptionID],
        s.production_order_id AS [ProductionOrderID],
        s.consumed_quantity AS [ConsumedQuantity],
        s.unit_cost_lkr AS [UnitCostLKR],
        s.consumption_cost_lkr AS [ConsumptionCostLKR],
        s.unit_of_measure AS [UnitOfMeasure]
    FROM staging.material_consumption s
    JOIN staging.production_orders h ON h.production_order_id=s.production_order_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=s.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.ProductionLine l ON l.LineID=h.line_id AND l.ProductionLineKey>0
    LEFT JOIN dim.Product p ON p.ProductID=h.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),s.consumption_date) AND CONVERT(DATETIME2(3),s.consumption_date)<p.EffectiveTo
    LEFT JOIN dim.Material m ON m.MaterialID=s.material_id AND m.MaterialKey>0 AND m.EffectiveFrom<=CONVERT(DATETIME2(3),s.consumption_date) AND CONVERT(DATETIME2(3),s.consumption_date)<m.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_MaterialConsumption ON #Map_MaterialConsumption([ConsumptionID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'MaterialConsumption',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_MaterialConsumption;

    -- fact.QualityInspection: one mapped row per staging.quality_inspections business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.quality_inspections;
    SELECT TOP (0) [InspectionDateKey], [FactoryKey], [ItemKey], [InspectionTypeKey], [InspectionID], [ReferenceID], [InspectedQuantity], [AcceptedQuantity], [RejectedQuantity], [UnitOfMeasure], [InspectionStatus] INTO #Map_QualityInspection FROM fact.QualityInspection;
    INSERT INTO #Map_QualityInspection ([InspectionDateKey], [FactoryKey], [ItemKey], [InspectionTypeKey], [InspectionID], [ReferenceID], [InspectedQuantity], [AcceptedQuantity], [RejectedQuantity], [UnitOfMeasure], [InspectionStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.inspection_date,112)) AS [InspectionDateKey],
        f.FactoryKey AS [FactoryKey],
        i.ItemKey AS [ItemKey],
        t.InspectionTypeKey AS [InspectionTypeKey],
        s.inspection_id AS [InspectionID],
        s.reference_id AS [ReferenceID],
        s.inspected_quantity AS [InspectedQuantity],
        s.accepted_quantity AS [AcceptedQuantity],
        s.rejected_quantity AS [RejectedQuantity],
        s.unit_of_measure AS [UnitOfMeasure],
        s.inspection_status AS [InspectionStatus]
    FROM staging.quality_inspections s
    LEFT JOIN dim.Factory f ON f.FactoryID=s.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.Item i ON i.ItemID=s.item_id AND i.ItemType=s.item_type AND i.ItemKey>0 AND i.EffectiveFrom<=CONVERT(DATETIME2(3),s.inspection_date) AND CONVERT(DATETIME2(3),s.inspection_date)<i.EffectiveTo
    LEFT JOIN dim.InspectionType t ON t.InspectionTypeName=s.inspection_type AND t.InspectionTypeKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_QualityInspection ON #Map_QualityInspection([InspectionID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'QualityInspection',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_QualityInspection;

    -- fact.QualityDefect: one mapped row per staging.quality_defects business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.quality_defects;
    SELECT TOP (0) [InspectionDateKey], [FactoryKey], [ItemKey], [InspectionTypeKey], [DefectCategoryKey], [DefectID], [InspectionID], [DefectQuantity], [UnitOfMeasure] INTO #Map_QualityDefect FROM fact.QualityDefect;
    INSERT INTO #Map_QualityDefect ([InspectionDateKey], [FactoryKey], [ItemKey], [InspectionTypeKey], [DefectCategoryKey], [DefectID], [InspectionID], [DefectQuantity], [UnitOfMeasure])
    SELECT CONVERT(INT,CONVERT(CHAR(8),h.inspection_date,112)) AS [InspectionDateKey],
        f.FactoryKey AS [FactoryKey],
        i.ItemKey AS [ItemKey],
        t.InspectionTypeKey AS [InspectionTypeKey],
        d.DefectCategoryKey AS [DefectCategoryKey],
        s.defect_id AS [DefectID],
        s.inspection_id AS [InspectionID],
        s.defect_quantity AS [DefectQuantity],
        s.unit_of_measure AS [UnitOfMeasure]
    FROM staging.quality_defects s
    JOIN staging.quality_inspections h ON h.inspection_id=s.inspection_id
    LEFT JOIN dim.Factory f ON f.FactoryID=h.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.Item i ON i.ItemID=h.item_id AND i.ItemType=h.item_type AND i.ItemKey>0 AND i.EffectiveFrom<=CONVERT(DATETIME2(3),h.inspection_date) AND CONVERT(DATETIME2(3),h.inspection_date)<i.EffectiveTo
    LEFT JOIN dim.InspectionType t ON t.InspectionTypeName=h.inspection_type AND t.InspectionTypeKey>0
    LEFT JOIN dim.DefectCategory d ON d.DefectCategoryName=s.defect_category AND d.DefectCategoryKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_QualityDefect ON #Map_QualityDefect([DefectID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'QualityDefect',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_QualityDefect;

    -- fact.SalesOrder: one mapped row per staging.sales_order_items business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.sales_order_items;
    SELECT TOP (0) [OrderDateKey], [RequestedDeliveryDateKey], [CustomerKey], [ProductKey], [CurrencyKey], [SalesOrderID], [SalesOrderItemID], [OrderedQuantity], [DispatchedQuantity], [DeliveredQuantity], [OutstandingQuantity], [UnitPrice], [NetUnitPrice], [DiscountRate], [ExchangeRate], [OrderAmount], [OrderAmountLKR], [UnitOfMeasure], [PaymentTermsDays], [SalesStatus], [ItemStatus] INTO #Map_SalesOrder FROM fact.SalesOrder;
    INSERT INTO #Map_SalesOrder ([OrderDateKey], [RequestedDeliveryDateKey], [CustomerKey], [ProductKey], [CurrencyKey], [SalesOrderID], [SalesOrderItemID], [OrderedQuantity], [DispatchedQuantity], [DeliveredQuantity], [OutstandingQuantity], [UnitPrice], [NetUnitPrice], [DiscountRate], [ExchangeRate], [OrderAmount], [OrderAmountLKR], [UnitOfMeasure], [PaymentTermsDays], [SalesStatus], [ItemStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),h.order_date,112)) AS [OrderDateKey],
        CONVERT(INT,CONVERT(CHAR(8),h.requested_delivery_date,112)) AS [RequestedDeliveryDateKey],
        u.CustomerKey AS [CustomerKey],
        p.ProductKey AS [ProductKey],
        c.CurrencyKey AS [CurrencyKey],
        s.so_id AS [SalesOrderID],
        s.sales_order_item_id AS [SalesOrderItemID],
        s.ordered_quantity AS [OrderedQuantity],
        s.dispatched_quantity AS [DispatchedQuantity],
        s.delivered_quantity AS [DeliveredQuantity],
        s.outstanding_quantity AS [OutstandingQuantity],
        s.unit_price AS [UnitPrice],
        s.net_unit_price AS [NetUnitPrice],
        s.discount_rate AS [DiscountRate],
        h.exchange_rate AS [ExchangeRate],
        s.line_amount AS [OrderAmount],
        s.line_amount_lkr AS [OrderAmountLKR],
        s.unit_of_measure AS [UnitOfMeasure],
        h.payment_terms_days AS [PaymentTermsDays],
        h.sales_status AS [SalesStatus],
        s.item_status AS [ItemStatus]
    FROM staging.sales_order_items s
    JOIN staging.sales_orders h ON h.so_id=s.so_id
    LEFT JOIN dim.Customer u ON u.CustomerID=h.customer_id AND u.CustomerKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),h.order_date) AND CONVERT(DATETIME2(3),h.order_date)<u.EffectiveTo
    LEFT JOIN dim.Product p ON p.ProductID=s.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),h.order_date) AND CONVERT(DATETIME2(3),h.order_date)<p.EffectiveTo
    LEFT JOIN dim.Currency c ON c.CurrencyCode=h.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_SalesOrder ON #Map_SalesOrder([SalesOrderItemID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'SalesOrder',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_SalesOrder;

    -- fact.OutboundDelivery: one mapped row per staging.outbound_delivery_items business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.outbound_delivery_items;
    SELECT TOP (0) [DispatchDateKey], [RequestedDeliveryDateKey], [CustomerKey], [ProductKey], [WarehouseKey], [FactoryKey], [OutboundDeliveryID], [OutboundDeliveryItemID], [SalesOrderID], [SalesOrderItemID], [DispatchedQuantity], [UnitCostLKR], [COGSLKR], [UnitOfMeasure], [DeliveryStatus] INTO #Map_OutboundDelivery FROM fact.OutboundDelivery;
    INSERT INTO #Map_OutboundDelivery ([DispatchDateKey], [RequestedDeliveryDateKey], [CustomerKey], [ProductKey], [WarehouseKey], [FactoryKey], [OutboundDeliveryID], [OutboundDeliveryItemID], [SalesOrderID], [SalesOrderItemID], [DispatchedQuantity], [UnitCostLKR], [COGSLKR], [UnitOfMeasure], [DeliveryStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),h.dispatch_date,112)) AS [DispatchDateKey],
        CONVERT(INT,CONVERT(CHAR(8),h.requested_delivery_date,112)) AS [RequestedDeliveryDateKey],
        u.CustomerKey AS [CustomerKey],
        p.ProductKey AS [ProductKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        h.obd_id AS [OutboundDeliveryID],
        s.obd_item_id AS [OutboundDeliveryItemID],
        h.so_id AS [SalesOrderID],
        s.sales_order_item_id AS [SalesOrderItemID],
        s.dispatched_quantity AS [DispatchedQuantity],
        s.unit_cost_lkr AS [UnitCostLKR],
        s.cogs_lkr AS [COGSLKR],
        s.unit_of_measure AS [UnitOfMeasure],
        h.delivery_status AS [DeliveryStatus]
    FROM staging.outbound_delivery_items s
    JOIN staging.outbound_deliveries h ON h.obd_id=s.obd_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=h.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Customer u ON u.CustomerID=h.customer_id AND u.CustomerKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),h.dispatch_date) AND CONVERT(DATETIME2(3),h.dispatch_date)<u.EffectiveTo
    LEFT JOIN dim.Product p ON p.ProductID=s.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),h.dispatch_date) AND CONVERT(DATETIME2(3),h.dispatch_date)<p.EffectiveTo;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_OutboundDelivery ON #Map_OutboundDelivery([OutboundDeliveryItemID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'OutboundDelivery',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_OutboundDelivery;

    -- fact.SalesInvoice: one mapped row per staging.sales_invoices business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.sales_invoices;
    SELECT TOP (0) [InvoiceDateKey], [PaymentDueDateKey], [CustomerKey], [ProductKey], [WarehouseKey], [FactoryKey], [CurrencyKey], [InvoiceID], [SalesOrderID], [OutboundDeliveryID], [InvoicedQuantity], [InvoiceAmount], [RevenueLKR], [COGSLKR], [GrossProfitLKR], [ExchangeRate], [InvoiceStatus] INTO #Map_SalesInvoice FROM fact.SalesInvoice;
    INSERT INTO #Map_SalesInvoice ([InvoiceDateKey], [PaymentDueDateKey], [CustomerKey], [ProductKey], [WarehouseKey], [FactoryKey], [CurrencyKey], [InvoiceID], [SalesOrderID], [OutboundDeliveryID], [InvoicedQuantity], [InvoiceAmount], [RevenueLKR], [COGSLKR], [GrossProfitLKR], [ExchangeRate], [InvoiceStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.invoice_date,112)) AS [InvoiceDateKey],
        CONVERT(INT,CONVERT(CHAR(8),s.payment_due_date,112)) AS [PaymentDueDateKey],
        u.CustomerKey AS [CustomerKey],
        p.ProductKey AS [ProductKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        c.CurrencyKey AS [CurrencyKey],
        s.invoice_id AS [InvoiceID],
        s.so_id AS [SalesOrderID],
        s.obd_id AS [OutboundDeliveryID],
        s.invoiced_quantity AS [InvoicedQuantity],
        s.invoice_amount AS [InvoiceAmount],
        s.revenue_lkr AS [RevenueLKR],
        s.cogs_lkr AS [COGSLKR],
        s.gross_profit_lkr AS [GrossProfitLKR],
        s.exchange_rate AS [ExchangeRate],
        s.invoice_status AS [InvoiceStatus]
    FROM staging.sales_invoices s
    JOIN staging.outbound_deliveries h ON h.obd_id=s.obd_id
    JOIN (SELECT obd_id,MIN(product_id) AS product_id FROM staging.outbound_delivery_items GROUP BY obd_id HAVING COUNT(DISTINCT product_id)=1) map ON map.obd_id=s.obd_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=h.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Customer u ON u.CustomerID=s.customer_id AND u.CustomerKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),s.invoice_date) AND CONVERT(DATETIME2(3),s.invoice_date)<u.EffectiveTo
    LEFT JOIN dim.Product p ON p.ProductID=map.product_id AND p.ProductKey>0 AND p.EffectiveFrom<=CONVERT(DATETIME2(3),s.invoice_date) AND CONVERT(DATETIME2(3),s.invoice_date)<p.EffectiveTo
    LEFT JOIN dim.Currency c ON c.CurrencyCode=s.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_SalesInvoice ON #Map_SalesInvoice([InvoiceID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'SalesInvoice',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_SalesInvoice;

    -- fact.Shipment: one mapped row per staging.shipments business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.shipments;
    SELECT TOP (0) [ShipmentDateKey], [ExpectedArrivalDateKey], [ActualArrivalDateKey], [CustomerKey], [WarehouseKey], [FactoryKey], [TransportModeKey], [DestinationGeographyKey], [ShipmentID], [OutboundDeliveryID], [SalesOrderID], [FreightCostLKR], [ShipmentLeadTimeDays], [ShipmentDelayDays], [IsDelivered], [IsOnTime], [ShipmentStatus] INTO #Map_Shipment FROM fact.Shipment;
    INSERT INTO #Map_Shipment ([ShipmentDateKey], [ExpectedArrivalDateKey], [ActualArrivalDateKey], [CustomerKey], [WarehouseKey], [FactoryKey], [TransportModeKey], [DestinationGeographyKey], [ShipmentID], [OutboundDeliveryID], [SalesOrderID], [FreightCostLKR], [ShipmentLeadTimeDays], [ShipmentDelayDays], [IsDelivered], [IsOnTime], [ShipmentStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.shipment_date,112)) AS [ShipmentDateKey],
        CONVERT(INT,CONVERT(CHAR(8),s.expected_arrival_date,112)) AS [ExpectedArrivalDateKey],
        COALESCE(CONVERT(INT,CONVERT(CHAR(8),s.actual_arrival_date,112)),-3) AS [ActualArrivalDateKey],
        u.CustomerKey AS [CustomerKey],
        w.WarehouseKey AS [WarehouseKey],
        f.FactoryKey AS [FactoryKey],
        CASE WHEN s.transport_mode='Unknown' THEN -1 ELSE t.TransportModeKey END AS [TransportModeKey],
        g.GeographyKey AS [DestinationGeographyKey],
        s.shipment_id AS [ShipmentID],
        s.obd_id AS [OutboundDeliveryID],
        h.so_id AS [SalesOrderID],
        s.freight_cost_lkr AS [FreightCostLKR],
        DATEDIFF(DAY,s.shipment_date,s.actual_arrival_date) AS [ShipmentLeadTimeDays],
        DATEDIFF(DAY,s.expected_arrival_date,s.actual_arrival_date) AS [ShipmentDelayDays],
        CONVERT(BIT,CASE WHEN s.actual_arrival_date IS NULL THEN 0 ELSE 1 END) AS [IsDelivered],
        CONVERT(BIT,CASE WHEN s.actual_arrival_date IS NULL THEN NULL WHEN s.actual_arrival_date<=s.expected_arrival_date THEN 1 ELSE 0 END) AS [IsOnTime],
        s.shipment_status AS [ShipmentStatus]
    FROM staging.shipments s
    JOIN staging.outbound_deliveries h ON h.obd_id=s.obd_id
    LEFT JOIN dim.Warehouse w ON w.WarehouseID=h.warehouse_id AND w.WarehouseKey>0
    LEFT JOIN dim.Factory f ON f.FactoryID=w.FactoryID AND f.FactoryKey>0
    LEFT JOIN dim.Customer u ON u.CustomerID=h.customer_id AND u.CustomerKey>0 AND u.EffectiveFrom<=CONVERT(DATETIME2(3),s.shipment_date) AND CONVERT(DATETIME2(3),s.shipment_date)<u.EffectiveTo
    LEFT JOIN dim.TransportMode t ON t.TransportModeName=s.transport_mode AND t.TransportModeKey>0
    LEFT JOIN dim.Geography AS g
        ON g.CountryName = s.destination_country
        AND (
            g.GeographyKey > 0
            OR g.GeographyKey = -1
        );
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_Shipment ON #Map_Shipment([ShipmentID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'Shipment',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_Shipment;

    -- fact.DepartmentBudget: one mapped row per staging.department_budgets business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.department_budgets;
    SELECT TOP (0) [BudgetMonthDateKey], [FactoryKey], [DepartmentKey], [ExpenseCategoryKey], [CurrencyKey], [BudgetID], [BudgetAmountLKR], [FiscalYear], [BudgetVersion], [BudgetStatus] INTO #Map_DepartmentBudget FROM fact.DepartmentBudget;
    INSERT INTO #Map_DepartmentBudget ([BudgetMonthDateKey], [FactoryKey], [DepartmentKey], [ExpenseCategoryKey], [CurrencyKey], [BudgetID], [BudgetAmountLKR], [FiscalYear], [BudgetVersion], [BudgetStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.budget_month,112)) AS [BudgetMonthDateKey],
        f.FactoryKey AS [FactoryKey],
        d.DepartmentKey AS [DepartmentKey],
        e.ExpenseCategoryKey AS [ExpenseCategoryKey],
        c.CurrencyKey AS [CurrencyKey],
        s.budget_id AS [BudgetID],
        s.budget_amount_lkr AS [BudgetAmountLKR],
        s.fiscal_year AS [FiscalYear],
        s.budget_version AS [BudgetVersion],
        s.budget_status AS [BudgetStatus]
    FROM staging.department_budgets s
    LEFT JOIN dim.Factory f ON f.FactoryID=s.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.Department d ON d.DepartmentName=s.department AND d.DepartmentKey>0
    LEFT JOIN dim.ExpenseCategory e ON e.ExpenseCategoryName=s.expense_category AND e.ExpenseCategoryKey>0
    LEFT JOIN dim.Currency c ON c.CurrencyCode=s.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_DepartmentBudget ON #Map_DepartmentBudget([BudgetID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'DepartmentBudget',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_DepartmentBudget;

    -- fact.OperatingExpense: one mapped row per staging.operating_expenses business key.
    SET @StartedAt=SYSUTCDATETIME();
    SELECT @ExpectedRows=COUNT_BIG(*) FROM staging.operating_expenses;
    SELECT TOP (0) [ExpenseDateKey], [FactoryKey], [DepartmentKey], [ExpenseCategoryKey], [CurrencyKey], [ExpenseID], [BudgetID], [ExpenseAmountLKR], [ExpenseStatus] INTO #Map_OperatingExpense FROM fact.OperatingExpense;
    INSERT INTO #Map_OperatingExpense ([ExpenseDateKey], [FactoryKey], [DepartmentKey], [ExpenseCategoryKey], [CurrencyKey], [ExpenseID], [BudgetID], [ExpenseAmountLKR], [ExpenseStatus])
    SELECT CONVERT(INT,CONVERT(CHAR(8),s.expense_date,112)) AS [ExpenseDateKey],
        f.FactoryKey AS [FactoryKey],
        d.DepartmentKey AS [DepartmentKey],
        e.ExpenseCategoryKey AS [ExpenseCategoryKey],
        c.CurrencyKey AS [CurrencyKey],
        s.expense_id AS [ExpenseID],
        s.budget_id AS [BudgetID],
        s.expense_amount_lkr AS [ExpenseAmountLKR],
        s.expense_status AS [ExpenseStatus]
    FROM staging.operating_expenses s
    LEFT JOIN dim.Factory f ON f.FactoryID=s.factory_id AND f.FactoryKey>0
    LEFT JOIN dim.Department d ON d.DepartmentName=s.department AND d.DepartmentKey>0
    LEFT JOIN dim.ExpenseCategory e ON e.ExpenseCategoryName=s.expense_category AND e.ExpenseCategoryKey>0
    LEFT JOIN dim.Currency c ON c.CurrencyCode=s.currency AND c.CurrencyKey>0;
    -- NULL dimension lookups fail via NOT NULL target-shaped temp columns;
    -- natural keys are indexed to accelerate both UPDATE and INSERT.
    CREATE UNIQUE CLUSTERED INDEX IX_Map_OperatingExpense ON #Map_OperatingExpense([ExpenseID]);
    EXEC etl.usp_ApplyWarehouseRows N'fact',N'OperatingExpense',@BatchID,@StagingBatchID,@ExpectedRows,@StartedAt;
    DROP TABLE #Map_OperatingExpense;

END;
GO
PRINT 'Warehouse reference and fact loading procedures deployed.';
GO
