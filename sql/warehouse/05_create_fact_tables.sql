USE [IM_DW];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

-- Required settings for filtered indexes

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;


BEGIN TRY

    BEGIN TRANSACTION;


    -- ==================================================
    -- 01. PURCHASE ORDER FACT
    -- Grain: One purchase order item
    -- ==================================================

    IF OBJECT_ID(N'fact.PurchaseOrder', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.PurchaseOrder
        (
            PurchaseOrderKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            OrderDateKey INT NOT NULL,
            ExpectedDeliveryDateKey INT NOT NULL,

            SupplierKey INT NOT NULL,
            MaterialKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            PurchaseOrderID VARCHAR(30) NOT NULL,
            PurchaseOrderItemID VARCHAR(30) NOT NULL,
            PurchaseRequisitionID VARCHAR(30) NOT NULL,

            OrderedQuantity DECIMAL(19,3) NOT NULL,
            ReceivedQuantity DECIMAL(19,3) NOT NULL,
            AcceptedQuantity DECIMAL(19,3) NOT NULL,
            RejectedQuantity DECIMAL(19,3) NOT NULL,
            OutstandingQuantity DECIMAL(19,3) NOT NULL,

            UnitPrice DECIMAL(19,6) NOT NULL,
            UnitPriceLKR DECIMAL(19,6) NOT NULL,
            ExchangeRate DECIMAL(19,8) NOT NULL,

            PurchaseAmount DECIMAL(19,2) NOT NULL,
            PurchaseAmountLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            PaymentTermsDays SMALLINT NOT NULL,
            PurchaseOrderStatus VARCHAR(30) NOT NULL,
            ItemStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactPurchaseOrder_Grain
                UNIQUE (PurchaseOrderItemID)
        );

    END;


    -- ==================================================
    -- 02. INBOUND DELIVERY FACT
    -- Grain: One inbound delivery
    -- ==================================================

    IF OBJECT_ID(N'fact.InboundDelivery', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.InboundDelivery
        (
            InboundDeliveryKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            DispatchDateKey INT NOT NULL,
            ExpectedDeliveryDateKey INT NOT NULL,
            ActualDeliveryDateKey INT NOT NULL,

            SupplierKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,

            InboundDeliveryID VARCHAR(30) NOT NULL,
            PurchaseOrderID VARCHAR(30) NOT NULL,

            DeliveryLeadTimeDays INT NULL,
            DeliveryDelayDays INT NULL,

            IsDelivered BIT NOT NULL,
            IsOnTime BIT NULL,

            DeliveryStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactInboundDelivery_Grain
                UNIQUE (InboundDeliveryID)
        );

    END;


    -- ==================================================
    -- 03. GOODS RECEIPT FACT
    -- Grain: One goods receipt item
    -- ==================================================

    IF OBJECT_ID(N'fact.GoodsReceipt', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.GoodsReceipt
        (
            GoodsReceiptKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ReceiptDateKey INT NOT NULL,

            SupplierKey INT NOT NULL,
            MaterialKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,

            GoodsReceiptID VARCHAR(30) NOT NULL,
            GoodsReceiptItemID VARCHAR(30) NOT NULL,
            InboundDeliveryID VARCHAR(30) NOT NULL,
            PurchaseOrderID VARCHAR(30) NOT NULL,
            PurchaseOrderItemID VARCHAR(30) NOT NULL,

            ReceivedQuantity DECIMAL(19,3) NOT NULL,
            AcceptedQuantity DECIMAL(19,3) NOT NULL,
            RejectedQuantity DECIMAL(19,3) NOT NULL,

            UnitCostLKR DECIMAL(19,6) NOT NULL,
            ReceivedValueLKR DECIMAL(19,2) NOT NULL,
            AcceptedValueLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            ReceiptStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactGoodsReceipt_Grain
                UNIQUE (GoodsReceiptItemID)
        );

    END;


    -- ==================================================
    -- 04. INVENTORY MOVEMENT FACT
    -- Grain: One inventory movement
    -- ==================================================

    IF OBJECT_ID(N'fact.InventoryMovement', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.InventoryMovement
        (
            InventoryMovementKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            MovementDateKey INT NOT NULL,

            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            ItemKey INT NOT NULL,
            MovementTypeKey INT NOT NULL,

            MovementID VARCHAR(30) NOT NULL,
            ReferenceType VARCHAR(30) NOT NULL,
            ReferenceID VARCHAR(50) NOT NULL,

            MovementQuantity DECIMAL(19,3) NOT NULL,
            OpeningQuantity DECIMAL(19,3) NOT NULL,
            ClosingQuantity DECIMAL(19,3) NOT NULL,

            UnitCostLKR DECIMAL(19,6) NOT NULL,
            MovementValueLKR DECIMAL(19,2) NOT NULL,
            OpeningValueLKR DECIMAL(19,2) NOT NULL,
            ClosingValueLKR DECIMAL(19,2) NOT NULL,

            Direction VARCHAR(3) NOT NULL,
            UnitOfMeasure VARCHAR(15) NOT NULL,

            CONSTRAINT UQ_FactInventoryMovement_Grain
                UNIQUE (MovementID)
        );

    END;


    -- ==================================================
    -- 05. INVENTORY SNAPSHOT FACT
    -- Grain: Date + warehouse + item type + item ID
    -- ==================================================

    IF OBJECT_ID(N'fact.InventorySnapshot', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.InventorySnapshot
        (
            InventorySnapshotKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            SnapshotDateKey INT NOT NULL,

            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            ItemKey INT NOT NULL,

            SnapshotID VARCHAR(30) NOT NULL,
            WarehouseID VARCHAR(30) NOT NULL,
            ItemType VARCHAR(15) NOT NULL,
            ItemID VARCHAR(30) NOT NULL,

            StockQuantity DECIMAL(19,3) NOT NULL,
            AverageUnitCostLKR DECIMAL(19,6) NOT NULL,
            InventoryValueLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,

            CONSTRAINT UQ_FactInventorySnapshot_SourceID
                UNIQUE (SnapshotID),

            CONSTRAINT UQ_FactInventorySnapshot_Grain
                UNIQUE
                (
                    SnapshotDateKey,
                    WarehouseID,
                    ItemType,
                    ItemID
                )
        );

    END;


    -- ==================================================
    -- 06. INVENTORY POLICY FACT
    -- Grain: Warehouse + material + effective date
    -- ==================================================

    IF OBJECT_ID(N'fact.InventoryPolicy', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.InventoryPolicy
        (
            InventoryPolicyKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            EffectiveDateKey INT NOT NULL,

            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            MaterialKey INT NOT NULL,
            PreferredSupplierKey INT NOT NULL,

            PolicyID VARCHAR(30) NOT NULL,
            WarehouseID VARCHAR(30) NOT NULL,
            MaterialID VARCHAR(30) NOT NULL,

            AverageDailyDemand DECIMAL(19,3) NOT NULL,
            DailyDemandStd DECIMAL(19,3) NOT NULL,
            LeadTimeDays SMALLINT NOT NULL,
            TargetServiceLevel DECIMAL(12,8) NOT NULL,

            SafetyStock DECIMAL(19,3) NOT NULL,
            ReorderPoint DECIMAL(19,3) NOT NULL,
            TargetStock DECIMAL(19,3) NOT NULL,
            MinimumOrderQuantity DECIMAL(19,3) NOT NULL,

            CoverageDays DECIMAL(19,3) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            PolicyStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactInventoryPolicy_SourceID
                UNIQUE (PolicyID),

            CONSTRAINT UQ_FactInventoryPolicy_Grain
                UNIQUE
                (
                    WarehouseID,
                    MaterialID,
                    EffectiveDateKey
                )
        );

    END;


    -- ==================================================
    -- 07. PRODUCTION PLAN FACT
    -- Grain: One production plan
    -- ==================================================

    IF OBJECT_ID(N'fact.ProductionPlan', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.ProductionPlan
        (
            ProductionPlanKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            PlanDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            ProductionLineKey INT NOT NULL,
            ProductKey INT NOT NULL,

            PlanID VARCHAR(30) NOT NULL,

            PlannedQuantity INT NOT NULL,
            PlannedMinutes DECIMAL(19,4) NOT NULL,

            PlanStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactProductionPlan_Grain
                UNIQUE (PlanID)
        );

    END;


    -- ==================================================
    -- 08. PRODUCTION ORDER FACT
    -- Grain: One production order
    -- ==================================================

    IF OBJECT_ID(N'fact.ProductionOrder', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.ProductionOrder
        (
            ProductionOrderKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ProductionDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            ProductionLineKey INT NOT NULL,
            ProductKey INT NOT NULL,

            ProductionOrderID VARCHAR(30) NOT NULL,
            PlanID VARCHAR(30) NOT NULL,

            PlannedQuantity INT NOT NULL,
            ProducedQuantity INT NOT NULL,
            AcceptedQuantity INT NOT NULL,
            RejectedQuantity INT NOT NULL,

            MaterialCostLKR DECIMAL(19,2) NOT NULL,
            LabourCostLKR DECIMAL(19,2) NOT NULL,
            OverheadCostLKR DECIMAL(19,2) NOT NULL,
            TotalProductionCostLKR DECIMAL(19,2) NOT NULL,

            ActualUnitCostLKR DECIMAL(19,6) NULL,
            StandardUnitCostLKR DECIMAL(19,6) NOT NULL,

            ProductionLossLKR DECIMAL(19,2) NOT NULL,

            ProductionStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactProductionOrder_Grain
                UNIQUE (ProductionOrderID)
        );

    END;


    -- ==================================================
    -- 09. PRODUCTION OPERATION FACT
    -- Grain: One production operation
    -- ==================================================

    IF OBJECT_ID(N'fact.ProductionOperation', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.ProductionOperation
        (
            ProductionOperationKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            OperationDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            ProductionLineKey INT NOT NULL,
            ProductKey INT NOT NULL,

            OperationID VARCHAR(30) NOT NULL,
            ProductionOrderID VARCHAR(30) NOT NULL,

            OperationName NVARCHAR(100) NOT NULL,

            PlannedMinutes DECIMAL(19,4) NOT NULL,
            DowntimeMinutes DECIMAL(19,4) NOT NULL,
            IdleMinutes DECIMAL(19,4) NOT NULL,
            OperatingMinutes DECIMAL(19,4) NOT NULL,

            IdealCycleTimeMinutes DECIMAL(12,6) NOT NULL,
            IdealProductionMinutes DECIMAL(25,6) NOT NULL,

            ProducedQuantity INT NOT NULL,
            AcceptedQuantity INT NOT NULL,

            CONSTRAINT UQ_FactProductionOperation_Grain
                UNIQUE (OperationID)
        );

    END;


    -- ==================================================
    -- 10. MATERIAL CONSUMPTION FACT
    -- Grain: One material consumption record
    -- ==================================================

    IF OBJECT_ID(N'fact.MaterialConsumption', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.MaterialConsumption
        (
            MaterialConsumptionKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ConsumptionDateKey INT NOT NULL,

            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            ProductionLineKey INT NOT NULL,
            ProductKey INT NOT NULL,
            MaterialKey INT NOT NULL,

            ConsumptionID VARCHAR(30) NOT NULL,
            ProductionOrderID VARCHAR(30) NOT NULL,

            ConsumedQuantity DECIMAL(19,3) NOT NULL,
            UnitCostLKR DECIMAL(19,6) NOT NULL,
            ConsumptionCostLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,

            CONSTRAINT UQ_FactMaterialConsumption_Grain
                UNIQUE (ConsumptionID)
        );

    END;


    -- ==================================================
    -- 11. QUALITY INSPECTION FACT
    -- Grain: One quality inspection
    -- ==================================================

    IF OBJECT_ID(N'fact.QualityInspection', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.QualityInspection
        (
            QualityInspectionKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            InspectionDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            ItemKey INT NOT NULL,
            InspectionTypeKey INT NOT NULL,

            InspectionID VARCHAR(30) NOT NULL,
            ReferenceID VARCHAR(50) NOT NULL,

            InspectedQuantity DECIMAL(19,3) NOT NULL,
            AcceptedQuantity DECIMAL(19,3) NOT NULL,
            RejectedQuantity DECIMAL(19,3) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            InspectionStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactQualityInspection_Grain
                UNIQUE (InspectionID)
        );

    END;


    -- ==================================================
    -- 12. QUALITY DEFECT FACT
    -- Grain: One defect record
    -- ==================================================

    IF OBJECT_ID(N'fact.QualityDefect', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.QualityDefect
        (
            QualityDefectKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            InspectionDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            ItemKey INT NOT NULL,
            InspectionTypeKey INT NOT NULL,
            DefectCategoryKey INT NOT NULL,

            DefectID VARCHAR(30) NOT NULL,
            InspectionID VARCHAR(30) NOT NULL,

            DefectQuantity DECIMAL(19,3) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,

            CONSTRAINT UQ_FactQualityDefect_Grain
                UNIQUE (DefectID)
        );

    END;


    -- ==================================================
    -- 13. SALES ORDER FACT
    -- Grain: One sales order item
    -- ==================================================

    IF OBJECT_ID(N'fact.SalesOrder', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.SalesOrder
        (
            SalesOrderKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            OrderDateKey INT NOT NULL,
            RequestedDeliveryDateKey INT NOT NULL,

            CustomerKey INT NOT NULL,
            ProductKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            SalesOrderID VARCHAR(30) NOT NULL,
            SalesOrderItemID VARCHAR(30) NOT NULL,

            OrderedQuantity INT NOT NULL,
            DispatchedQuantity INT NOT NULL,
            DeliveredQuantity INT NOT NULL,
            OutstandingQuantity INT NOT NULL,

            UnitPrice DECIMAL(19,6) NOT NULL,
            NetUnitPrice DECIMAL(19,6) NOT NULL,
            DiscountRate DECIMAL(12,8) NOT NULL,
            ExchangeRate DECIMAL(19,8) NOT NULL,

            OrderAmount DECIMAL(19,2) NOT NULL,
            OrderAmountLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            PaymentTermsDays SMALLINT NOT NULL,

            SalesStatus VARCHAR(30) NOT NULL,
            ItemStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactSalesOrder_Grain
                UNIQUE (SalesOrderItemID)
        );

    END;


    -- ==================================================
    -- 14. SALES INVOICE FACT
    -- Grain: One sales invoice
    -- ==================================================

    IF OBJECT_ID(N'fact.SalesInvoice', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.SalesInvoice
        (
            SalesInvoiceKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            InvoiceDateKey INT NOT NULL,
            PaymentDueDateKey INT NOT NULL,

            CustomerKey INT NOT NULL,
            ProductKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            InvoiceID VARCHAR(30) NOT NULL,
            SalesOrderID VARCHAR(30) NOT NULL,
            OutboundDeliveryID VARCHAR(30) NOT NULL,

            InvoicedQuantity INT NOT NULL,

            InvoiceAmount DECIMAL(19,2) NOT NULL,
            RevenueLKR DECIMAL(19,2) NOT NULL,
            COGSLKR DECIMAL(19,2) NOT NULL,
            GrossProfitLKR DECIMAL(19,2) NOT NULL,

            ExchangeRate DECIMAL(19,8) NOT NULL,

            InvoiceStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactSalesInvoice_Grain
                UNIQUE (InvoiceID)
        );

    END;


    -- ==================================================
    -- 15. OUTBOUND DELIVERY FACT
    -- Grain: One outbound delivery item
    -- ==================================================

    IF OBJECT_ID(N'fact.OutboundDelivery', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.OutboundDelivery
        (
            OutboundDeliveryKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            DispatchDateKey INT NOT NULL,
            RequestedDeliveryDateKey INT NOT NULL,

            CustomerKey INT NOT NULL,
            ProductKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,

            OutboundDeliveryID VARCHAR(30) NOT NULL,
            OutboundDeliveryItemID VARCHAR(30) NOT NULL,
            SalesOrderID VARCHAR(30) NOT NULL,
            SalesOrderItemID VARCHAR(30) NOT NULL,

            DispatchedQuantity INT NOT NULL,

            UnitCostLKR DECIMAL(19,6) NOT NULL,
            COGSLKR DECIMAL(19,2) NOT NULL,

            UnitOfMeasure VARCHAR(15) NOT NULL,
            DeliveryStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactOutboundDelivery_Grain
                UNIQUE (OutboundDeliveryItemID)
        );

    END;


    -- ==================================================
    -- 16. SHIPMENT FACT
    -- Grain: One shipment
    -- ==================================================

    IF OBJECT_ID(N'fact.Shipment', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.Shipment
        (
            ShipmentKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ShipmentDateKey INT NOT NULL,
            ExpectedArrivalDateKey INT NOT NULL,
            ActualArrivalDateKey INT NOT NULL,

            CustomerKey INT NOT NULL,
            WarehouseKey INT NOT NULL,
            FactoryKey INT NOT NULL,
            TransportModeKey INT NOT NULL,
            DestinationGeographyKey INT NOT NULL,

            ShipmentID VARCHAR(30) NOT NULL,
            OutboundDeliveryID VARCHAR(30) NOT NULL,
            SalesOrderID VARCHAR(30) NOT NULL,

            FreightCostLKR DECIMAL(19,2) NOT NULL,

            ShipmentLeadTimeDays INT NULL,
            ShipmentDelayDays INT NULL,

            IsDelivered BIT NOT NULL,
            IsOnTime BIT NULL,

            ShipmentStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactShipment_Grain
                UNIQUE (ShipmentID)
        );

    END;


    -- ==================================================
    -- 17. OPERATING EXPENSE FACT
    -- Grain: One operating expense
    -- ==================================================

    IF OBJECT_ID(N'fact.OperatingExpense', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.OperatingExpense
        (
            OperatingExpenseKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ExpenseDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            DepartmentKey INT NOT NULL,
            ExpenseCategoryKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            ExpenseID VARCHAR(30) NOT NULL,
            BudgetID VARCHAR(30) NOT NULL,

            ExpenseAmountLKR DECIMAL(19,2) NOT NULL,

            ExpenseStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactOperatingExpense_Grain
                UNIQUE (ExpenseID)
        );

    END;


    -- ==================================================
    -- 18. DEPARTMENT BUDGET FACT
    -- Grain: Factory + department + expense category
    --        + budget month + budget version
    -- ==================================================

    IF OBJECT_ID(N'fact.DepartmentBudget', N'U') IS NULL
    BEGIN

        CREATE TABLE fact.DepartmentBudget
        (
            DepartmentBudgetKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            BudgetMonthDateKey INT NOT NULL,

            FactoryKey INT NOT NULL,
            DepartmentKey INT NOT NULL,
            ExpenseCategoryKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            BudgetID VARCHAR(30) NOT NULL,

            BudgetAmountLKR DECIMAL(19,2) NOT NULL,

            FiscalYear SMALLINT NOT NULL,
            BudgetVersion VARCHAR(30) NOT NULL,
            BudgetStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_FactDepartmentBudget_SourceID
                UNIQUE (BudgetID),

            CONSTRAINT UQ_FactDepartmentBudget_Grain
                UNIQUE
                (
                    FactoryKey,
                    DepartmentKey,
                    ExpenseCategoryKey,
                    BudgetMonthDateKey,
                    BudgetVersion
                )
        );

    END;


    -- ==================================================
    -- COMMON FACT TABLE METADATA
    -- ==================================================

    DECLARE @TableName SYSNAME;
    DECLARE @SQL NVARCHAR(MAX);

    DECLARE fact_metadata_cursor
        CURSOR LOCAL FAST_FORWARD
    FOR

        SELECT name
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID(N'fact');

    OPEN fact_metadata_cursor;

    FETCH NEXT FROM fact_metadata_cursor
    INTO @TableName;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF COL_LENGTH(
            N'fact.' + @TableName,
            N'BatchID'
        ) IS NULL
        BEGIN

            SET @SQL =
                N'ALTER TABLE fact.'
                + QUOTENAME(@TableName)
                + N' ADD

                    BatchID BIGINT NOT NULL,

                    CreatedAtUTC DATETIME2(3)
                        NOT NULL DEFAULT SYSUTCDATETIME(),

                    UpdatedAtUTC DATETIME2(3)
                        NOT NULL DEFAULT SYSUTCDATETIME();';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM fact_metadata_cursor
        INTO @TableName;

    END;

    CLOSE fact_metadata_cursor;
    DEALLOCATE fact_metadata_cursor;


    -- ==================================================
    -- FACT-TO-DIMENSION RELATIONSHIP REGISTRY
    -- ==================================================

    DECLARE @Relationships TABLE
    (
        FactTable SYSNAME NOT NULL,
        FactColumn SYSNAME NOT NULL,
        TargetSchema SYSNAME NOT NULL,
        TargetTable SYSNAME NOT NULL,
        TargetColumn SYSNAME NOT NULL,

        PRIMARY KEY (FactTable, FactColumn)
    );


    -- Purchase order

    INSERT INTO @Relationships VALUES
    ('PurchaseOrder','OrderDateKey','dim','Date','DateKey'),
    ('PurchaseOrder','ExpectedDeliveryDateKey','dim','Date','DateKey'),
    ('PurchaseOrder','SupplierKey','dim','Supplier','SupplierKey'),
    ('PurchaseOrder','MaterialKey','dim','Material','MaterialKey'),
    ('PurchaseOrder','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('PurchaseOrder','FactoryKey','dim','Factory','FactoryKey'),
    ('PurchaseOrder','CurrencyKey','dim','Currency','CurrencyKey');


    -- Inbound delivery

    INSERT INTO @Relationships VALUES
    ('InboundDelivery','DispatchDateKey','dim','Date','DateKey'),
    ('InboundDelivery','ExpectedDeliveryDateKey','dim','Date','DateKey'),
    ('InboundDelivery','ActualDeliveryDateKey','dim','Date','DateKey'),
    ('InboundDelivery','SupplierKey','dim','Supplier','SupplierKey'),
    ('InboundDelivery','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('InboundDelivery','FactoryKey','dim','Factory','FactoryKey');


    -- Goods receipt

    INSERT INTO @Relationships VALUES
    ('GoodsReceipt','ReceiptDateKey','dim','Date','DateKey'),
    ('GoodsReceipt','SupplierKey','dim','Supplier','SupplierKey'),
    ('GoodsReceipt','MaterialKey','dim','Material','MaterialKey'),
    ('GoodsReceipt','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('GoodsReceipt','FactoryKey','dim','Factory','FactoryKey');


    -- Inventory movement

    INSERT INTO @Relationships VALUES
    ('InventoryMovement','MovementDateKey','dim','Date','DateKey'),
    ('InventoryMovement','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('InventoryMovement','FactoryKey','dim','Factory','FactoryKey'),
    ('InventoryMovement','ItemKey','dim','Item','ItemKey'),
    ('InventoryMovement','MovementTypeKey','dim','MovementType','MovementTypeKey');


    -- Inventory snapshot

    INSERT INTO @Relationships VALUES
    ('InventorySnapshot','SnapshotDateKey','dim','Date','DateKey'),
    ('InventorySnapshot','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('InventorySnapshot','FactoryKey','dim','Factory','FactoryKey'),
    ('InventorySnapshot','ItemKey','dim','Item','ItemKey');


    -- Inventory policy

    INSERT INTO @Relationships VALUES
    ('InventoryPolicy','EffectiveDateKey','dim','Date','DateKey'),
    ('InventoryPolicy','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('InventoryPolicy','FactoryKey','dim','Factory','FactoryKey'),
    ('InventoryPolicy','MaterialKey','dim','Material','MaterialKey'),
    ('InventoryPolicy','PreferredSupplierKey','dim','Supplier','SupplierKey');


    -- Production plan

    INSERT INTO @Relationships VALUES
    ('ProductionPlan','PlanDateKey','dim','Date','DateKey'),
    ('ProductionPlan','FactoryKey','dim','Factory','FactoryKey'),
    ('ProductionPlan','ProductionLineKey','dim','ProductionLine','ProductionLineKey'),
    ('ProductionPlan','ProductKey','dim','Product','ProductKey');


    -- Production order

    INSERT INTO @Relationships VALUES
    ('ProductionOrder','ProductionDateKey','dim','Date','DateKey'),
    ('ProductionOrder','FactoryKey','dim','Factory','FactoryKey'),
    ('ProductionOrder','ProductionLineKey','dim','ProductionLine','ProductionLineKey'),
    ('ProductionOrder','ProductKey','dim','Product','ProductKey');


    -- Production operation

    INSERT INTO @Relationships VALUES
    ('ProductionOperation','OperationDateKey','dim','Date','DateKey'),
    ('ProductionOperation','FactoryKey','dim','Factory','FactoryKey'),
    ('ProductionOperation','ProductionLineKey','dim','ProductionLine','ProductionLineKey'),
    ('ProductionOperation','ProductKey','dim','Product','ProductKey');


    -- Material consumption

    INSERT INTO @Relationships VALUES
    ('MaterialConsumption','ConsumptionDateKey','dim','Date','DateKey'),
    ('MaterialConsumption','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('MaterialConsumption','FactoryKey','dim','Factory','FactoryKey'),
    ('MaterialConsumption','ProductionLineKey','dim','ProductionLine','ProductionLineKey'),
    ('MaterialConsumption','ProductKey','dim','Product','ProductKey'),
    ('MaterialConsumption','MaterialKey','dim','Material','MaterialKey');


    -- Quality inspection

    INSERT INTO @Relationships VALUES
    ('QualityInspection','InspectionDateKey','dim','Date','DateKey'),
    ('QualityInspection','FactoryKey','dim','Factory','FactoryKey'),
    ('QualityInspection','ItemKey','dim','Item','ItemKey'),
    ('QualityInspection','InspectionTypeKey','dim','InspectionType','InspectionTypeKey');


    -- Quality defect

    INSERT INTO @Relationships VALUES
    ('QualityDefect','InspectionDateKey','dim','Date','DateKey'),
    ('QualityDefect','FactoryKey','dim','Factory','FactoryKey'),
    ('QualityDefect','ItemKey','dim','Item','ItemKey'),
    ('QualityDefect','InspectionTypeKey','dim','InspectionType','InspectionTypeKey'),
    ('QualityDefect','DefectCategoryKey','dim','DefectCategory','DefectCategoryKey');


    -- Sales order

    INSERT INTO @Relationships VALUES
    ('SalesOrder','OrderDateKey','dim','Date','DateKey'),
    ('SalesOrder','RequestedDeliveryDateKey','dim','Date','DateKey'),
    ('SalesOrder','CustomerKey','dim','Customer','CustomerKey'),
    ('SalesOrder','ProductKey','dim','Product','ProductKey'),
    ('SalesOrder','CurrencyKey','dim','Currency','CurrencyKey');


    -- Sales invoice

    INSERT INTO @Relationships VALUES
    ('SalesInvoice','InvoiceDateKey','dim','Date','DateKey'),
    ('SalesInvoice','PaymentDueDateKey','dim','Date','DateKey'),
    ('SalesInvoice','CustomerKey','dim','Customer','CustomerKey'),
    ('SalesInvoice','ProductKey','dim','Product','ProductKey'),
    ('SalesInvoice','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('SalesInvoice','FactoryKey','dim','Factory','FactoryKey'),
    ('SalesInvoice','CurrencyKey','dim','Currency','CurrencyKey');


    -- Outbound delivery

    INSERT INTO @Relationships VALUES
    ('OutboundDelivery','DispatchDateKey','dim','Date','DateKey'),
    ('OutboundDelivery','RequestedDeliveryDateKey','dim','Date','DateKey'),
    ('OutboundDelivery','CustomerKey','dim','Customer','CustomerKey'),
    ('OutboundDelivery','ProductKey','dim','Product','ProductKey'),
    ('OutboundDelivery','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('OutboundDelivery','FactoryKey','dim','Factory','FactoryKey');


    -- Shipment

    INSERT INTO @Relationships VALUES
    ('Shipment','ShipmentDateKey','dim','Date','DateKey'),
    ('Shipment','ExpectedArrivalDateKey','dim','Date','DateKey'),
    ('Shipment','ActualArrivalDateKey','dim','Date','DateKey'),
    ('Shipment','CustomerKey','dim','Customer','CustomerKey'),
    ('Shipment','WarehouseKey','dim','Warehouse','WarehouseKey'),
    ('Shipment','FactoryKey','dim','Factory','FactoryKey'),
    ('Shipment','TransportModeKey','dim','TransportMode','TransportModeKey'),
    ('Shipment','DestinationGeographyKey','dim','Geography','GeographyKey');


    -- Operating expense

    INSERT INTO @Relationships VALUES
    ('OperatingExpense','ExpenseDateKey','dim','Date','DateKey'),
    ('OperatingExpense','FactoryKey','dim','Factory','FactoryKey'),
    ('OperatingExpense','DepartmentKey','dim','Department','DepartmentKey'),
    ('OperatingExpense','ExpenseCategoryKey','dim','ExpenseCategory','ExpenseCategoryKey'),
    ('OperatingExpense','CurrencyKey','dim','Currency','CurrencyKey');


    -- Department budget

    INSERT INTO @Relationships VALUES
    ('DepartmentBudget','BudgetMonthDateKey','dim','Date','DateKey'),
    ('DepartmentBudget','FactoryKey','dim','Factory','FactoryKey'),
    ('DepartmentBudget','DepartmentKey','dim','Department','DepartmentKey'),
    ('DepartmentBudget','ExpenseCategoryKey','dim','ExpenseCategory','ExpenseCategoryKey'),
    ('DepartmentBudget','CurrencyKey','dim','Currency','CurrencyKey');


    -- ETL batch relationship for every fact

    INSERT INTO @Relationships
    SELECT
        name,
        'BatchID',
        'etl',
        'BatchExecution',
        'BatchID'
    FROM sys.tables
    WHERE schema_id = SCHEMA_ID(N'fact');


    -- ==================================================
    -- CREATE REGISTERED FOREIGN KEYS
    -- ==================================================

    DECLARE @FactColumn SYSNAME;
    DECLARE @TargetSchema SYSNAME;
    DECLARE @TargetTable SYSNAME;
    DECLARE @TargetColumn SYSNAME;
    DECLARE @ConstraintName SYSNAME;

    DECLARE relationship_cursor
        CURSOR LOCAL FAST_FORWARD
    FOR

        SELECT
            FactTable,
            FactColumn,
            TargetSchema,
            TargetTable,
            TargetColumn
        FROM @Relationships;

    OPEN relationship_cursor;

    FETCH NEXT FROM relationship_cursor
    INTO
        @TableName,
        @FactColumn,
        @TargetSchema,
        @TargetTable,
        @TargetColumn;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        SET @ConstraintName =
            N'FK_Fact'
            + @TableName
            + N'_'
            + @FactColumn;

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.foreign_keys

            WHERE parent_object_id =
                OBJECT_ID(N'fact.' + @TableName)

            AND name = @ConstraintName
        )
        BEGIN

            SET @SQL =
                N'ALTER TABLE fact.'
                + QUOTENAME(@TableName)

                + N' WITH CHECK ADD CONSTRAINT '
                + QUOTENAME(@ConstraintName)

                + N' FOREIGN KEY ('
                + QUOTENAME(@FactColumn)
                + N') REFERENCES '

                + QUOTENAME(@TargetSchema)
                + N'.'
                + QUOTENAME(@TargetTable)

                + N' ('
                + QUOTENAME(@TargetColumn)
                + N');';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM relationship_cursor
        INTO
            @TableName,
            @FactColumn,
            @TargetSchema,
            @TargetTable,
            @TargetColumn;

    END;

    CLOSE relationship_cursor;
    DEALLOCATE relationship_cursor;


    -- ==================================================
    -- FINAL STRUCTURE VALIDATION
    -- ==================================================

    IF
    (
        SELECT COUNT(*)
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID(N'fact')
    ) <> 18
    BEGIN

        THROW 50500,
            'Unexpected fact table count.',
            1;

    END;


    IF EXISTS
    (
        SELECT 1

        FROM @Relationships AS r

        WHERE NOT EXISTS
        (
            SELECT 1

            FROM sys.foreign_keys AS fk

            WHERE fk.parent_object_id =
                OBJECT_ID(N'fact.' + r.FactTable)

            AND fk.name =
                N'FK_Fact'
                + r.FactTable
                + N'_'
                + r.FactColumn

            AND fk.is_disabled = 0
            AND fk.is_not_trusted = 0
        )
    )
    BEGIN

        THROW 50501,
            'Fact foreign key validation failed.',
            1;

    END;


    COMMIT TRANSACTION;

    PRINT 'All 18 fact tables created successfully.';
    PRINT 'Fact foreign key relationships created successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO


-- Display fact table structure

SELECT
    t.name AS FactTable,
    COUNT(c.column_id) AS ColumnCount

FROM sys.tables AS t

INNER JOIN sys.columns AS c
    ON t.object_id = c.object_id

WHERE t.schema_id = SCHEMA_ID(N'fact')

GROUP BY t.name
ORDER BY t.name;


SELECT
    COUNT(*) AS FactTableCount

FROM sys.tables

WHERE schema_id = SCHEMA_ID(N'fact');


SELECT
    COUNT(*) AS FactForeignKeyCount

FROM sys.foreign_keys

WHERE SCHEMA_NAME(schema_id) = N'fact';

GO