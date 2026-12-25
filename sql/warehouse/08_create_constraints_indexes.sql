USE [IM_DW];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;

BEGIN TRY

    BEGIN TRANSACTION;

    -- =============================================
    -- 01. BUSINESS CONSTRAINT REGISTRY
    -- =============================================

    DECLARE @Constraints TABLE
    (
        SchemaName SYSNAME,
        TableName SYSNAME,
        ConstraintName SYSNAME PRIMARY KEY,
        CheckExpression NVARCHAR(MAX)
    );


    -- PROCUREMENT

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'PurchaseOrder',
        'CK_FactPurchaseOrder_Quantities',
        N'OrderedQuantity > 0
        AND ReceivedQuantity >= 0
        AND AcceptedQuantity >= 0
        AND RejectedQuantity >= 0
        AND OutstandingQuantity >= 0
        AND ReceivedQuantity =
            AcceptedQuantity + RejectedQuantity
        AND OrderedQuantity =
            ReceivedQuantity + OutstandingQuantity'
    ),

    (
        'fact',
        'PurchaseOrder',
        'CK_FactPurchaseOrder_Financials',
        N'UnitPrice >= 0
          AND UnitPriceLKR >= 0
          AND ExchangeRate > 0
          AND PurchaseAmount >= 0
          AND PurchaseAmountLKR >= 0
          AND PaymentTermsDays >= 0'
    ),

    (
        'fact',
        'GoodsReceipt',
        'CK_FactGoodsReceipt_Quantities',
        N'ReceivedQuantity >= 0
          AND AcceptedQuantity >= 0
          AND RejectedQuantity >= 0
          AND ReceivedQuantity =
              AcceptedQuantity + RejectedQuantity'
    ),

    (
        'fact',
        'GoodsReceipt',
        'CK_FactGoodsReceipt_Financials',
        N'UnitCostLKR >= 0
          AND ReceivedValueLKR >= 0
          AND AcceptedValueLKR >= 0
          AND AcceptedValueLKR <= ReceivedValueLKR'
    ),

    (
        'fact',
        'InboundDelivery',
        'CK_FactInboundDelivery_Completion',
        N'(
              IsDelivered = 0
              AND ActualDeliveryDateKey = -3
              AND DeliveryLeadTimeDays IS NULL
              AND DeliveryDelayDays IS NULL
              AND IsOnTime IS NULL
          )
          OR
          (
              IsDelivered = 1
              AND ActualDeliveryDateKey > 0
              AND DeliveryLeadTimeDays IS NOT NULL
              AND DeliveryLeadTimeDays >= 0
              AND DeliveryDelayDays IS NOT NULL
              AND IsOnTime IS NOT NULL
              AND IsOnTime =
                  CASE WHEN DeliveryDelayDays <= 0
                       THEN 1 ELSE 0 END
          )'
    );


    -- INVENTORY

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'InventoryMovement',
        'CK_FactInventoryMovement_Quantities',
        N'MovementQuantity >= 0
          AND OpeningQuantity >= 0
          AND ClosingQuantity >= 0'
    ),

    (
        'fact',
        'InventoryMovement',
        'CK_FactInventoryMovement_Values',
        N'UnitCostLKR >= 0
          AND MovementValueLKR >= 0
          AND OpeningValueLKR >= 0
          AND ClosingValueLKR >= 0'
    ),

    (
        'fact',
        'InventoryMovement',
        'CK_FactInventoryMovement_Balance',
        N'(
              Direction = ''IN''
              AND ClosingQuantity =
                  OpeningQuantity + MovementQuantity
          )
          OR
          (
              Direction = ''OUT''
              AND ClosingQuantity =
                  OpeningQuantity - MovementQuantity
          )'
    ),

    (
        'fact',
        'InventorySnapshot',
        'CK_FactInventorySnapshot_Values',
        N'StockQuantity >= 0
          AND AverageUnitCostLKR >= 0
          AND InventoryValueLKR >= 0
          AND ItemType IN (''MATERIAL'', ''PRODUCT'')'
    ),

    (
        'fact',
        'InventoryPolicy',
        'CK_FactInventoryPolicy_Planning',
        N'AverageDailyDemand >= 0
          AND DailyDemandStd >= 0
          AND LeadTimeDays >= 0
          AND SafetyStock >= 0
          AND ReorderPoint >= SafetyStock
          AND TargetStock >= ReorderPoint
          AND MinimumOrderQuantity >= 0
          AND CoverageDays >= 0
          AND TargetServiceLevel > 0
          AND TargetServiceLevel < 1'
    );


    -- PRODUCTION

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'ProductionPlan',
        'CK_FactProductionPlan_Measures',
        N'PlannedQuantity >= 0
          AND PlannedMinutes >= 0'
    ),

    (
        'fact',
        'ProductionOrder',
        'CK_FactProductionOrder_Quantities',
        N'PlannedQuantity >= 0
          AND ProducedQuantity >= 0
          AND AcceptedQuantity >= 0
          AND RejectedQuantity >= 0
          AND ProducedQuantity =
              AcceptedQuantity + RejectedQuantity'
    ),

    (
        'fact',
        'ProductionOrder',
        'CK_FactProductionOrder_Costs',
        N'MaterialCostLKR >= 0
          AND LabourCostLKR >= 0
          AND OverheadCostLKR >= 0
          AND TotalProductionCostLKR >= 0
          AND ProductionLossLKR >= 0
          AND StandardUnitCostLKR >= 0
          AND
          (
              ActualUnitCostLKR IS NULL
              OR ActualUnitCostLKR >= 0
          )
          AND ABS(
              TotalProductionCostLKR
              - MaterialCostLKR
              - LabourCostLKR
              - OverheadCostLKR
          ) <= 0.02'
    ),

    (
        'fact',
        'ProductionOperation',
        'CK_FactProductionOperation_Time',
        N'PlannedMinutes >= 0
          AND DowntimeMinutes >= 0
          AND IdleMinutes >= 0
          AND OperatingMinutes >= 0
          AND IdealCycleTimeMinutes > 0
          AND IdealProductionMinutes >= 0
          AND ABS(
              PlannedMinutes
              - DowntimeMinutes
              - IdleMinutes
              - OperatingMinutes
          ) <= 0.001'
    ),

    (
        'fact',
        'ProductionOperation',
        'CK_FactProductionOperation_Quantities',
        N'ProducedQuantity >= 0
          AND AcceptedQuantity >= 0
          AND AcceptedQuantity <= ProducedQuantity'
    ),

    (
        'fact',
        'MaterialConsumption',
        'CK_FactMaterialConsumption_Measures',
        N'ConsumedQuantity >= 0
          AND UnitCostLKR >= 0
          AND ConsumptionCostLKR >= 0'
    );


    -- QUALITY

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'QualityInspection',
        'CK_FactQualityInspection_Quantities',
        N'InspectedQuantity >= 0
          AND AcceptedQuantity >= 0
          AND RejectedQuantity >= 0
          AND InspectedQuantity =
              AcceptedQuantity + RejectedQuantity'
    ),

    (
        'fact',
        'QualityDefect',
        'CK_FactQualityDefect_Quantity',
        N'DefectQuantity > 0'
    );


    -- SALES

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'SalesOrder',
        'CK_FactSalesOrder_Quantities',
        N'OrderedQuantity > 0
          AND DispatchedQuantity >= 0
          AND DeliveredQuantity >= 0
          AND OutstandingQuantity >= 0
          AND DeliveredQuantity <= DispatchedQuantity
          AND OrderedQuantity =
              DispatchedQuantity + OutstandingQuantity'
    ),

    (
        'fact',
        'SalesOrder',
        'CK_FactSalesOrder_Financials',
        N'UnitPrice >= 0
          AND NetUnitPrice >= 0
          AND DiscountRate BETWEEN 0 AND 1
          AND ExchangeRate > 0
          AND OrderAmount >= 0
          AND OrderAmountLKR >= 0
          AND PaymentTermsDays >= 0'
    ),

    (
        'fact',
        'SalesInvoice',
        'CK_FactSalesInvoice_Financials',
        N'InvoicedQuantity > 0
          AND InvoiceAmount >= 0
          AND RevenueLKR >= 0
          AND COGSLKR >= 0
          AND ExchangeRate > 0
          AND ABS(
              GrossProfitLKR
              - RevenueLKR
              + COGSLKR
          ) <= 0.01'
    ),

    (
        'fact',
        'OutboundDelivery',
        'CK_FactOutboundDelivery_Measures',
        N'DispatchedQuantity > 0
          AND UnitCostLKR >= 0
          AND COGSLKR >= 0'
    );


    -- LOGISTICS

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'Shipment',
        'CK_FactShipment_Freight',
        N'FreightCostLKR >= 0'
    ),

    (
        'fact',
        'Shipment',
        'CK_FactShipment_Completion',
        N'(
              IsDelivered = 0
              AND ActualArrivalDateKey = -3
              AND ShipmentLeadTimeDays IS NULL
              AND ShipmentDelayDays IS NULL
              AND IsOnTime IS NULL
          )
          OR
          (
              IsDelivered = 1
              AND ActualArrivalDateKey > 0
              AND ShipmentLeadTimeDays IS NOT NULL
              AND ShipmentLeadTimeDays >= 0
              AND ShipmentDelayDays IS NOT NULL
              AND IsOnTime IS NOT NULL
              AND IsOnTime =
                  CASE WHEN ShipmentDelayDays <= 0
                       THEN 1 ELSE 0 END
          )'
    );


    -- FINANCE

    INSERT INTO @Constraints
    VALUES

    (
        'fact',
        'OperatingExpense',
        'CK_FactOperatingExpense_Amount',
        N'ExpenseAmountLKR >= 0'
    ),

    (
        'fact',
        'DepartmentBudget',
        'CK_FactDepartmentBudget_Amount',
        N'BudgetAmountLKR >= 0'
    );


    -- REFERENCE TABLES

    INSERT INTO @Constraints
    VALUES

    (
        'ref',
        'SupplierMaterial',
        'CK_RefSupplierMaterial_Measures',
        N'UnitPrice >= 0
          AND UnitPriceLKR >= 0
          AND LeadTimeDays >= 0
          AND MinimumOrderQuantity >= 0'
    ),

    (
        'ref',
        'BillOfMaterials',
        'CK_RefBillOfMaterials_Measures',
        N'QuantityPerUnit > 0
          AND WastageRate BETWEEN 0 AND 1
          AND GrossQuantityPerUnit >= QuantityPerUnit
          AND StandardMaterialCostLKR >= 0'
    ),

    (
        'ref',
        'ExchangeRate',
        'CK_RefExchangeRate_Positive',
        N'ExchangeRate > 0'
    );


    -- DIMENSION BUSINESS DOMAINS
    -- Nullable measures accommodate special members.

    INSERT INTO @Constraints
    VALUES

    (
        'dim',
        'Supplier',
        'CK_DimSupplier_BusinessMeasures',
        N'(StandardLeadTimeDays IS NULL
              OR StandardLeadTimeDays >= 0)
          AND
          (PaymentTermsDays IS NULL
              OR PaymentTermsDays >= 0)
          AND
          (DeliveryReliability IS NULL
              OR DeliveryReliability BETWEEN 0 AND 1)
          AND
          (BaselineRejectionRate IS NULL
              OR BaselineRejectionRate BETWEEN 0 AND 1)'
    ),

    (
        'dim',
        'Customer',
        'CK_DimCustomer_BusinessMeasures',
        N'(PaymentTermsDays IS NULL
              OR PaymentTermsDays >= 0)
          AND
          (DemandWeight IS NULL
              OR DemandWeight >= 0)'
    ),

    (
        'dim',
        'Product',
        'CK_DimProduct_BusinessMeasures',
        N'(StandardSellingPriceLKR IS NULL
              OR StandardSellingPriceLKR >= 0)
          AND
          (StandardUnitCostLKR IS NULL
              OR StandardUnitCostLKR >= 0)
          AND
          (StandardMaterialCostLKR IS NULL
              OR StandardMaterialCostLKR >= 0)
          AND
          (StandardLabourCostLKR IS NULL
              OR StandardLabourCostLKR >= 0)
          AND
          (StandardOverheadCostLKR IS NULL
              OR StandardOverheadCostLKR >= 0)
          AND
          (IdealCycleTimeMinutes IS NULL
              OR IdealCycleTimeMinutes > 0)
          AND
          (DemandWeight IS NULL
              OR DemandWeight >= 0)'
    ),

    (
        'dim',
        'Material',
        'CK_DimMaterial_BusinessMeasures',
        N'(StandardUnitCostLKR IS NULL
              OR StandardUnitCostLKR >= 0)
          AND
          (MinimumOrderQuantity IS NULL
              OR MinimumOrderQuantity >= 0)
          AND
          (StandardLeadTimeDays IS NULL
              OR StandardLeadTimeDays >= 0)'
    ),

    (
        'dim',
        'Item',
        'CK_DimItem_StandardCost',
        N'StandardUnitCostLKR IS NULL
          OR StandardUnitCostLKR >= 0'
    ),

    (
        'dim',
        'Factory',
        'CK_DimFactory_NumberOfLines',
        N'NumberOfLines IS NULL
          OR NumberOfLines >= 0'
    ),

    (
        'dim',
        'Warehouse',
        'CK_DimWarehouse_Capacity',
        N'StorageCapacityM3 IS NULL
          OR StorageCapacityM3 >= 0'
    ),

    (
        'dim',
        'ProductionLine',
        'CK_DimProductionLine_BusinessMeasures',
        N'(WorkersPerShift IS NULL
              OR WorkersPerShift >= 0)
          AND
          (ShiftsPerDay IS NULL
              OR ShiftsPerDay >= 0)
          AND
          (ShiftDurationMinutes IS NULL
              OR ShiftDurationMinutes > 0)
          AND
          (TargetEfficiency IS NULL
              OR TargetEfficiency BETWEEN 0 AND 1)
          AND
          (BaselineDowntimeRate IS NULL
              OR BaselineDowntimeRate BETWEEN 0 AND 1)'
    );


    -- =============================================
    -- 02. DEPLOY BUSINESS CONSTRAINTS
    -- =============================================

    DECLARE @SchemaName SYSNAME;
    DECLARE @TableName SYSNAME;
    DECLARE @ConstraintName SYSNAME;
    DECLARE @CheckExpression NVARCHAR(MAX);
    DECLARE @QualifiedTable NVARCHAR(300);
    DECLARE @SQL NVARCHAR(MAX);

    DECLARE constraint_cursor CURSOR LOCAL FAST_FORWARD
    FOR

        SELECT
            SchemaName,
            TableName,
            ConstraintName,
            CheckExpression

        FROM @Constraints
        ORDER BY SchemaName, TableName, ConstraintName;

    OPEN constraint_cursor;

    FETCH NEXT FROM constraint_cursor
    INTO
        @SchemaName,
        @TableName,
        @ConstraintName,
        @CheckExpression;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        SET @QualifiedTable =
            QUOTENAME(@SchemaName)
            + '.'
            + QUOTENAME(@TableName);

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id =
                OBJECT_ID(@QualifiedTable)
              AND name = @ConstraintName
        )
        BEGIN

            SET @SQL =
                N'ALTER TABLE ' + @QualifiedTable
                + N' WITH CHECK ADD CONSTRAINT '
                + QUOTENAME(@ConstraintName)
                + N' CHECK ('
                + @CheckExpression
                + N');';

            EXEC sys.sp_executesql @SQL;

        END;

        -- Validate existing records and trust the constraint.

        SET @SQL =
            N'ALTER TABLE ' + @QualifiedTable
            + N' WITH CHECK CHECK CONSTRAINT '
            + QUOTENAME(@ConstraintName)
            + N';';

        EXEC sys.sp_executesql @SQL;

        FETCH NEXT FROM constraint_cursor
        INTO
            @SchemaName,
            @TableName,
            @ConstraintName,
            @CheckExpression;

    END;

    CLOSE constraint_cursor;
    DEALLOCATE constraint_cursor;


    -- =============================================
    -- 03. ANALYTICAL INDEX REGISTRY
    -- =============================================

    DECLARE @Indexes TABLE
    (
        SchemaName SYSNAME,
        TableName SYSNAME,
        IndexName SYSNAME PRIMARY KEY,
        KeyColumns NVARCHAR(500),
        IncludedColumns NVARCHAR(MAX)
    );

    INSERT INTO @Indexes
    VALUES

    -- Procurement

    (
        'fact',
        'PurchaseOrder',
        'IX_FactPurchaseOrder_DateSupplier',
        'OrderDateKey, SupplierKey',
        'MaterialKey, WarehouseKey,
         OrderedQuantity, AcceptedQuantity,
         RejectedQuantity, OutstandingQuantity,
         PurchaseAmountLKR'
    ),

    (
        'fact',
        'PurchaseOrder',
        'IX_FactPurchaseOrder_SupplierDate',
        'SupplierKey, OrderDateKey',
        'MaterialKey, PurchaseAmountLKR,
         OrderedQuantity, AcceptedQuantity'
    ),

    (
        'fact',
        'InboundDelivery',
        'IX_FactInboundDelivery_SupplierDate',
        'SupplierKey, ExpectedDeliveryDateKey',
        'ActualDeliveryDateKey, IsDelivered,
         IsOnTime, DeliveryLeadTimeDays,
         DeliveryDelayDays'
    ),

    (
        'fact',
        'GoodsReceipt',
        'IX_FactGoodsReceipt_DateMaterial',
        'ReceiptDateKey, MaterialKey',
        'SupplierKey, WarehouseKey,
         ReceivedQuantity, AcceptedQuantity,
         RejectedQuantity, AcceptedValueLKR'
    ),

    -- Inventory

    (
        'fact',
        'InventoryMovement',
        'IX_FactInventoryMovement_WarehouseItemDate',
        'WarehouseKey, ItemKey, MovementDateKey',
        'MovementTypeKey, Direction,
         MovementQuantity, MovementValueLKR,
         ClosingQuantity, ClosingValueLKR'
    ),

    (
        'fact',
        'InventoryMovement',
        'IX_FactInventoryMovement_DateType',
        'MovementDateKey, MovementTypeKey',
        'WarehouseKey, ItemKey,
         MovementQuantity, MovementValueLKR'
    ),

    (
        'fact',
        'InventorySnapshot',
        'IX_FactInventorySnapshot_DateWarehouse',
        'SnapshotDateKey, WarehouseKey',
        'ItemKey, StockQuantity,
         AverageUnitCostLKR, InventoryValueLKR'
    ),

    (
        'fact',
        'InventorySnapshot',
        'IX_FactInventorySnapshot_ItemDate',
        'ItemKey, SnapshotDateKey',
        'WarehouseKey, StockQuantity,
         InventoryValueLKR'
    ),

    (
        'fact',
        'InventoryPolicy',
        'IX_FactInventoryPolicy_WarehouseMaterial',
        'WarehouseKey, MaterialKey, EffectiveDateKey',
        'PreferredSupplierKey, SafetyStock,
         ReorderPoint, TargetStock,
         MinimumOrderQuantity'
    ),

    -- Production

    (
        'fact',
        'ProductionPlan',
        'IX_FactProductionPlan_DateFactory',
        'PlanDateKey, FactoryKey',
        'ProductionLineKey, ProductKey,
         PlannedQuantity, PlannedMinutes'
    ),

    (
        'fact',
        'ProductionOrder',
        'IX_FactProductionOrder_DateFactory',
        'ProductionDateKey, FactoryKey',
        'ProductionLineKey, ProductKey,
         PlannedQuantity, ProducedQuantity,
         AcceptedQuantity, RejectedQuantity,
         TotalProductionCostLKR'
    ),

    (
        'fact',
        'ProductionOrder',
        'IX_FactProductionOrder_ProductDate',
        'ProductKey, ProductionDateKey',
        'FactoryKey, AcceptedQuantity,
         MaterialCostLKR, LabourCostLKR,
         OverheadCostLKR, TotalProductionCostLKR'
    ),

    (
        'fact',
        'ProductionOperation',
        'IX_FactProductionOperation_DateLine',
        'OperationDateKey, ProductionLineKey',
        'FactoryKey, ProductKey,
         PlannedMinutes, OperatingMinutes,
         DowntimeMinutes, IdleMinutes,
         IdealProductionMinutes,
         ProducedQuantity, AcceptedQuantity'
    ),

    (
        'fact',
        'MaterialConsumption',
        'IX_FactMaterialConsumption_MaterialDate',
        'MaterialKey, ConsumptionDateKey',
        'FactoryKey, WarehouseKey, ProductKey,
         ConsumedQuantity, ConsumptionCostLKR'
    ),

    -- Quality

    (
        'fact',
        'QualityInspection',
        'IX_FactQualityInspection_DateFactory',
        'InspectionDateKey, FactoryKey',
        'ItemKey, InspectionTypeKey,
         InspectedQuantity, AcceptedQuantity,
         RejectedQuantity'
    ),

    (
        'fact',
        'QualityDefect',
        'IX_FactQualityDefect_DateCategory',
        'InspectionDateKey, DefectCategoryKey',
        'FactoryKey, ItemKey,
         InspectionTypeKey, DefectQuantity'
    ),

    -- Sales

    (
        'fact',
        'SalesOrder',
        'IX_FactSalesOrder_DateProduct',
        'OrderDateKey, ProductKey',
        'CustomerKey, OrderedQuantity,
         DispatchedQuantity, DeliveredQuantity,
         OutstandingQuantity, OrderAmountLKR'
    ),

    (
        'fact',
        'SalesOrder',
        'IX_FactSalesOrder_CustomerDate',
        'CustomerKey, OrderDateKey',
        'ProductKey, OrderedQuantity,
         OutstandingQuantity, OrderAmountLKR'
    ),

    (
        'fact',
        'SalesInvoice',
        'IX_FactSalesInvoice_DateProduct',
        'InvoiceDateKey, ProductKey',
        'CustomerKey, FactoryKey,
         InvoicedQuantity, RevenueLKR,
         COGSLKR, GrossProfitLKR'
    ),

    (
        'fact',
        'SalesInvoice',
        'IX_FactSalesInvoice_CustomerDate',
        'CustomerKey, InvoiceDateKey',
        'ProductKey, InvoicedQuantity,
         RevenueLKR, COGSLKR, GrossProfitLKR'
    ),

    (
        'fact',
        'OutboundDelivery',
        'IX_FactOutboundDelivery_Order',
        'SalesOrderID, DispatchDateKey',
        'OutboundDeliveryID, ProductKey,
         WarehouseKey, DispatchedQuantity,
         COGSLKR'
    ),

    -- Logistics

    (
        'fact',
        'Shipment',
        'IX_FactShipment_DateMode',
        'ShipmentDateKey, TransportModeKey',
        'DestinationGeographyKey,
         CustomerKey, FreightCostLKR,
         IsDelivered, IsOnTime,
         ShipmentLeadTimeDays'
    ),

    (
        'fact',
        'Shipment',
        'IX_FactShipment_OutboundDelivery',
        'OutboundDeliveryID',
        'SalesOrderID, ActualArrivalDateKey,
         IsDelivered, IsOnTime'
    ),

    -- Finance

    (
        'fact',
        'OperatingExpense',
        'IX_FactOperatingExpense_DateFactory',
        'ExpenseDateKey, FactoryKey',
        'DepartmentKey, ExpenseCategoryKey,
         ExpenseAmountLKR'
    ),

    (
        'fact',
        'DepartmentBudget',
        'IX_FactDepartmentBudget_DateFactory',
        'BudgetMonthDateKey, FactoryKey',
        'DepartmentKey, ExpenseCategoryKey,
         BudgetVersion, BudgetAmountLKR'
    );


    -- =============================================
    -- 04. DEPLOY ANALYTICAL INDEXES
    -- =============================================

    DECLARE @IndexName SYSNAME;
    DECLARE @KeyColumns NVARCHAR(500);
    DECLARE @IncludedColumns NVARCHAR(MAX);

    DECLARE index_cursor CURSOR LOCAL FAST_FORWARD
    FOR

        SELECT
            SchemaName,
            TableName,
            IndexName,
            KeyColumns,
            IncludedColumns

        FROM @Indexes
        ORDER BY SchemaName, TableName, IndexName;

    OPEN index_cursor;

    FETCH NEXT FROM index_cursor
    INTO
        @SchemaName,
        @TableName,
        @IndexName,
        @KeyColumns,
        @IncludedColumns;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        SET @QualifiedTable =
            QUOTENAME(@SchemaName)
            + '.'
            + QUOTENAME(@TableName);

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.indexes
            WHERE object_id =
                OBJECT_ID(@QualifiedTable)
              AND name = @IndexName
        )
        BEGIN

            SET @SQL =
                N'CREATE NONCLUSTERED INDEX '
                + QUOTENAME(@IndexName)
                + N' ON ' + @QualifiedTable
                + N' (' + @KeyColumns + N')'
                + CASE
                    WHEN @IncludedColumns IS NOT NULL
                    THEN N' INCLUDE ('
                         + @IncludedColumns + N')'
                    ELSE N''
                  END
                + N';';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM index_cursor
        INTO
            @SchemaName,
            @TableName,
            @IndexName,
            @KeyColumns,
            @IncludedColumns;

    END;

    CLOSE index_cursor;
    DEALLOCATE index_cursor;


    -- =============================================
    -- 05. VALIDATE DEPLOYED OBJECTS
    -- =============================================

    IF EXISTS
    (
        SELECT 1
        FROM @Constraints AS r
        LEFT JOIN sys.check_constraints AS c
            ON c.parent_object_id =
                OBJECT_ID(
                    QUOTENAME(r.SchemaName)
                    + '.'
                    + QUOTENAME(r.TableName)
                )
           AND c.name = r.ConstraintName
        WHERE c.object_id IS NULL
           OR c.is_disabled = 1
           OR c.is_not_trusted = 1
    )
        THROW 50800,
            'Business constraint validation failed.',
            1;


    IF EXISTS
    (
        SELECT 1
        FROM @Indexes AS r
        LEFT JOIN sys.indexes AS i
            ON i.object_id =
                OBJECT_ID(
                    QUOTENAME(r.SchemaName)
                    + '.'
                    + QUOTENAME(r.TableName)
                )
           AND i.name = r.IndexName
        WHERE i.index_id IS NULL
           OR i.is_disabled = 1
           OR i.is_hypothetical = 1
           OR i.type <> 2
    )
        THROW 50801,
            'Analytical index validation failed.',
            1;


    IF EXISTS
    (
        SELECT 1
        FROM sys.foreign_keys
        WHERE is_disabled = 1
           OR is_not_trusted = 1
    )
        THROW 50802,
            'Disabled or untrusted foreign key detected.',
            1;


    COMMIT TRANSACTION;

    PRINT 'Warehouse constraints deployed successfully.';
    PRINT 'Warehouse analytical indexes deployed successfully.';

    SELECT
        (SELECT COUNT(*) FROM @Constraints)
            AS BusinessConstraintCount,

        (SELECT COUNT(*) FROM @Indexes)
            AS AnalyticalIndexCount,

        'PASS' AS DeploymentStatus;

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;
GO