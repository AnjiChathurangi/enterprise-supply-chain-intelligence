-- Phase 08: initial warehouse load and repeatable snapshot-based upserts.
-- Deploy with sqlcmd -b. Do not execute the individual loaders directly.
:ON ERROR EXIT
USE [IM_DW];
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

CREATE OR ALTER PROCEDURE etl.usp_RecordWarehouseLoad
    @BatchID BIGINT,@StagingBatchID BIGINT,
    @SourceTable NVARCHAR(261),@TargetTable NVARCHAR(261),
    @Strategy VARCHAR(30),@StartedAt DATETIME2(3),
    @Extracted BIGINT,@Inserted BIGINT,@Updated BIGINT,@Unchanged BIGINT
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 50820,'Warehouse audit requires the caller transaction.',1;
    IF @Extracted<>@Inserted+@Updated+@Unchanged
        THROW 50821,'Source-action counts do not reconcile.',1;

    INSERT INTO etl.TableLoadExecution
    (BatchID,SourceTable,TargetTable,StartedAtUTC,CompletedAtUTC,ExecutionStatus,
     RecordsExtracted,RecordsInserted,RecordsUpdated,RecordsUnchanged,RecordsRejected)
    VALUES
    (@BatchID,@SourceTable,@TargetTable,@StartedAt,SYSUTCDATETIME(),'SUCCESS',
     @Extracted,@Inserted,@Updated,@Unchanged,0);

    UPDATE etl.LoadWatermark
    SET ChangeDetectionStrategy=@Strategy,WatermarkColumn=NULL,
        LastSuccessfulWatermark=CONVERT(NVARCHAR(250),@StagingBatchID),
        LastSuccessfulBatchID=@BatchID,UpdatedAtUTC=SYSUTCDATETIME()
    WHERE SourceTable=@SourceTable AND TargetTable=@TargetTable;

    IF @@ROWCOUNT=0
        INSERT INTO etl.LoadWatermark
        (SourceTable,TargetTable,ChangeDetectionStrategy,LastSuccessfulWatermark,LastSuccessfulBatchID)
        VALUES (@SourceTable,@TargetTable,@Strategy,CONVERT(NVARCHAR(250),@StagingBatchID),@BatchID);

    DECLARE @message NVARCHAR(2048)=CONCAT(@TargetTable,': ',@Extracted,
        ' mapped | ',@Inserted,' inserted | ',@Updated,' updated | ',@Unchanged,' unchanged');
    RAISERROR(N'%s',0,1,@message) WITH NOWAIT;
END;
GO

-- Small lookup dimensions do not contain SCD audit columns. Their loads are
-- audited at table level and never modify reserved special members.
CREATE OR ALTER PROCEDURE etl.usp_ApplyWarehouseLookup
    @Dimension SYSNAME,@BatchID BIGINT,@StagingBatchID BIGINT,
    @SourceTable NVARCHAR(261),@StartedAt DATETIME2(3)
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 50822,'Lookup load requires the caller transaction.',1;
    DECLARE @Registry TABLE (TableName SYSNAME PRIMARY KEY, NaturalKey SYSNAME, SurrogateKey SYSNAME);
    INSERT INTO @Registry VALUES
     ('Currency','CurrencyCode','CurrencyKey'),
     ('Department','DepartmentName','DepartmentKey'),
     ('ExpenseCategory','ExpenseCategoryName','ExpenseCategoryKey'),
     ('TransportMode','TransportModeName','TransportModeKey'),
     ('MovementType','MovementTypeCode','MovementTypeKey'),
     ('InspectionType','InspectionTypeName','InspectionTypeKey'),
     ('DefectCategory','DefectCategoryName','DefectCategoryKey'),
     ('Geography','CountryName','GeographyKey');

    DECLARE @NK SYSNAME,@SK SYSNAME;
    SELECT @NK=NaturalKey,@SK=SurrogateKey FROM @Registry WHERE TableName=@Dimension;
    IF @NK IS NULL THROW 50823,'Unsupported lookup dimension.',1;
    DECLARE @Target NVARCHAR(300)=N'dim.'+QUOTENAME(@Dimension),
            @Temp NVARCHAR(130)=QUOTENAME(N'#Lookup_'+@Dimension),
            @TargetID INT=OBJECT_ID(N'dim.'+QUOTENAME(@Dimension)),
            @SQL NVARCHAR(MAX),@Columns NVARCHAR(MAX),@SourceCols NVARCHAR(MAX),
            @Set NVARCHAR(MAX),@CompareS NVARCHAR(MAX),@CompareT NVARCHAR(MAX),
            @N BIGINT=0,@I BIGINT=0,@U BIGINT=0,@Unchanged BIGINT;

    SELECT @Columns=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @SourceCols=STRING_AGG(CONVERT(NVARCHAR(MAX),N's.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id)
    FROM sys.columns WHERE object_id=@TargetID AND is_identity=0;
    SELECT @Set=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(name)+N'=s.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @CompareS=STRING_AGG(CONVERT(NVARCHAR(MAX),N's.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id),
           @CompareT=STRING_AGG(CONVERT(NVARCHAR(MAX),N't.'+QUOTENAME(name)),N',') WITHIN GROUP(ORDER BY column_id)
    FROM sys.columns WHERE object_id=@TargetID AND is_identity=0 AND name<>@NK;
    SET @SQL=N'SELECT @n=COUNT_BIG(*) FROM '+@Temp+N';
      IF EXISTS(SELECT '+QUOTENAME(@NK)+N' FROM '+@Temp+N' GROUP BY '+QUOTENAME(@NK)+N' HAVING COUNT_BIG(*)>1)
        THROW 50824,''Duplicate lookup natural key in mapping.'',1;
      IF EXISTS(SELECT 1 FROM '+@Temp+N' s JOIN '+@Target+N' t ON t.'+QUOTENAME(@NK)+N'=s.'+QUOTENAME(@NK)+N' WHERE t.'+QUOTENAME(@SK)+N'<=0)
        THROW 50825,''Lookup mapping collides with a reserved member.'',1;';
    IF @Set IS NOT NULL
        SET @SQL+=N' UPDATE t SET '+@Set+N' FROM '+@Target+N' t JOIN '+@Temp+N' s ON t.'+QUOTENAME(@NK)+N'=s.'+QUOTENAME(@NK)+N'
          WHERE t.'+QUOTENAME(@SK)+N'>0 AND EXISTS(SELECT '+@CompareS+N' EXCEPT SELECT '+@CompareT+N');
          SET @u=ROWCOUNT_BIG();';
    SET @SQL+=N' INSERT INTO '+@Target+N'('+@Columns+N')
       SELECT '+@SourceCols+N' FROM '+@Temp+N' s
       WHERE NOT EXISTS(SELECT 1 FROM '+@Target+N' t WHERE t.'+QUOTENAME(@NK)+N'=s.'+QUOTENAME(@NK)+N');
       SET @i=ROWCOUNT_BIG();';
    EXEC sys.sp_executesql @SQL,N'@n BIGINT OUTPUT,@i BIGINT OUTPUT,@u BIGINT OUTPUT',
      @n=@N OUTPUT,@i=@I OUTPUT,@u=@U OUTPUT;
    SET @Unchanged=@N-@I-@U;
    DECLARE @TargetName NVARCHAR(261)=N'dim.'+@Dimension;
    EXEC etl.usp_RecordWarehouseLoad @BatchID,@StagingBatchID,@SourceTable,@TargetName,
         'KEY_COMPARISON',@StartedAt,@N,@I,@U,@Unchanged;
END;
GO

CREATE OR ALTER PROCEDURE etl.usp_LoadWarehouseDimensions
    @BatchID BIGINT,@StagingBatchID BIGINT,@EffectiveFrom DATETIME2(3)
AS
BEGIN
    SET NOCOUNT ON;
    IF @@TRANCOUNT=0 THROW 50826,'Dimension load requires the caller transaction.',1;
    DECLARE @StartedAt DATETIME2(3)=SYSUTCDATETIME();
    -- Date was initialized in Phase 07. Verify its baseline is available.
    IF NOT EXISTS(SELECT 1 FROM dim.[Date] WHERE DateKey=20230101)
       OR NOT EXISTS(SELECT 1 FROM dim.[Date] WHERE DateKey=20251231)
        THROW 50827,'Required Date dimension members are missing.',1;

    -- Item is generated exclusively by the existing Product/Material SCD procedure.
    SELECT ItemType,ItemID,ItemKey,ItemName,RowHash
    INTO #ItemBefore
    FROM dim.Item WHERE ItemKey>0 AND IsCurrent=1;

    CREATE TABLE #DimensionQueue(
        QueueID INT IDENTITY(1,1) PRIMARY KEY, DimensionName SYSNAME NOT NULL,
        SourceTable NVARCHAR(261) NOT NULL, JsonRecord NVARCHAR(MAX) NOT NULL
    );
    CREATE TABLE #DimensionActions(
        DimensionName SYSNAME NOT NULL, SourceTable NVARCHAR(261) NOT NULL,
        ActionName VARCHAR(30) NOT NULL
    );

    -- Lookup dimension: Currency
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [CurrencyCode], [CurrencyName], [IsBaseCurrency] INTO #Lookup_Currency FROM dim.Currency;
    ;WITH codes AS (
        SELECT currency_code AS code FROM staging.exchange_rates
        UNION SELECT base_currency FROM staging.exchange_rates
        UNION SELECT currency FROM staging.suppliers
        UNION SELECT currency FROM staging.customers
        UNION SELECT currency FROM staging.supplier_materials
        UNION SELECT currency FROM staging.purchase_orders
        UNION SELECT currency FROM staging.sales_orders
        UNION SELECT currency FROM staging.sales_invoices
        UNION SELECT currency FROM staging.department_budgets
        UNION SELECT currency FROM staging.operating_expenses
    )
    INSERT INTO #Lookup_Currency ([CurrencyCode], [CurrencyName], [IsBaseCurrency])
    SELECT code,
        CASE code WHEN 'LKR' THEN N'Sri Lankan Rupee' WHEN 'USD' THEN N'US Dollar'
          WHEN 'EUR' THEN N'Euro' WHEN 'GBP' THEN N'Pound Sterling'
          WHEN 'AUD' THEN N'Australian Dollar' WHEN 'CAD' THEN N'Canadian Dollar' ELSE code END,
        CONVERT(BIT,CASE WHEN code='LKR' THEN 1 ELSE 0 END)
      FROM codes;
    EXEC etl.usp_ApplyWarehouseLookup N'Currency',@BatchID,@StagingBatchID,N'staging.exchange_rates + transaction currencies',@StartedAt;
    DROP TABLE #Lookup_Currency;

    -- Lookup dimension: Department
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [DepartmentName] INTO #Lookup_Department FROM dim.Department;
    
    INSERT INTO #Lookup_Department ([DepartmentName])
    SELECT department FROM staging.department_budgets UNION SELECT department FROM staging.operating_expenses;
    EXEC etl.usp_ApplyWarehouseLookup N'Department',@BatchID,@StagingBatchID,N'staging.department_budgets + operating_expenses',@StartedAt;
    DROP TABLE #Lookup_Department;

    -- Lookup dimension: ExpenseCategory
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [ExpenseCategoryName] INTO #Lookup_ExpenseCategory FROM dim.ExpenseCategory;
    
    INSERT INTO #Lookup_ExpenseCategory ([ExpenseCategoryName])
    SELECT expense_category FROM staging.department_budgets UNION SELECT expense_category FROM staging.operating_expenses;
    EXEC etl.usp_ApplyWarehouseLookup N'ExpenseCategory',@BatchID,@StagingBatchID,N'staging.department_budgets + operating_expenses',@StartedAt;
    DROP TABLE #Lookup_ExpenseCategory;

    -- Lookup dimension: TransportMode
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [TransportModeName] INTO #Lookup_TransportMode FROM dim.TransportMode;
    
    INSERT INTO #Lookup_TransportMode ([TransportModeName])
    SELECT DISTINCT transport_mode FROM staging.shipments WHERE transport_mode<>'Unknown';
    EXEC etl.usp_ApplyWarehouseLookup N'TransportMode',@BatchID,@StagingBatchID,N'staging.shipments',@StartedAt;
    DROP TABLE #Lookup_TransportMode;

    -- Lookup dimension: MovementType
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [MovementTypeCode], [Direction] INTO #Lookup_MovementType FROM dim.MovementType;
    
    INSERT INTO #Lookup_MovementType ([MovementTypeCode], [Direction])
    SELECT DISTINCT movement_type,direction FROM staging.inventory_movements;
    EXEC etl.usp_ApplyWarehouseLookup N'MovementType',@BatchID,@StagingBatchID,N'staging.inventory_movements',@StartedAt;
    DROP TABLE #Lookup_MovementType;

    -- Lookup dimension: InspectionType
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [InspectionTypeName] INTO #Lookup_InspectionType FROM dim.InspectionType;
    
    INSERT INTO #Lookup_InspectionType ([InspectionTypeName])
    SELECT DISTINCT inspection_type FROM staging.quality_inspections;
    EXEC etl.usp_ApplyWarehouseLookup N'InspectionType',@BatchID,@StagingBatchID,N'staging.quality_inspections',@StartedAt;
    DROP TABLE #Lookup_InspectionType;

    -- Lookup dimension: DefectCategory
    SET @StartedAt=SYSUTCDATETIME();
    SELECT TOP (0) [DefectCategoryName] INTO #Lookup_DefectCategory FROM dim.DefectCategory;
    
    INSERT INTO #Lookup_DefectCategory ([DefectCategoryName])
    SELECT DISTINCT defect_category FROM staging.quality_defects;
    EXEC etl.usp_ApplyWarehouseLookup N'DefectCategory',@BatchID,@StagingBatchID,N'staging.quality_defects',@StartedAt;
    DROP TABLE #Lookup_DefectCategory;

    -- Lookup dimension: Geography

    SET @StartedAt = SYSUTCDATETIME();

    SELECT TOP (0)
        CountryName

    INTO #Lookup_Geography

    FROM dim.Geography;


    ;WITH Countries AS
    (
        SELECT country AS CountryName
        FROM staging.factories

        UNION

        SELECT country
        FROM staging.suppliers

        UNION

        SELECT country
        FROM staging.customers

        UNION

        SELECT destination_country
        FROM staging.shipments
    )

    INSERT INTO #Lookup_Geography
    (
        CountryName
    )

    SELECT
        c.CountryName

    FROM Countries AS c

    WHERE NOT EXISTS
    (
        SELECT 1

        FROM dim.Geography AS g

        WHERE g.CountryName = c.CountryName
        AND g.GeographyKey = -1
    );


    EXEC etl.usp_ApplyWarehouseLookup
        N'Geography',
        @BatchID,
        @StagingBatchID,
        N'staging.factories + suppliers + customers + shipments',
        @StartedAt;


    DROP TABLE #Lookup_Geography;

    -- Business dimension: Factory
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Factory',N'staging.factories',
      (SELECT s.factory_id AS [FactoryID],
        s.factory_name AS [FactoryName],
        s.location AS [Location],
        s.country AS [Country],
        s.number_of_lines AS [NumberOfLines],
        s.operating_status AS [OperatingStatus]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.factories s;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Factory')<>(SELECT COUNT_BIG(*) FROM staging.factories)
        THROW 50828,'Dimension source grain mismatch: Factory.',1;

    -- Business dimension: Warehouse
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Warehouse',N'staging.warehouses',
      (SELECT s.warehouse_id AS [WarehouseID],
        s.warehouse_name AS [WarehouseName],
        s.warehouse_type AS [WarehouseType],
        s.factory_id AS [FactoryID],
        s.storage_capacity_m3 AS [StorageCapacityM3],
        s.operating_status AS [OperatingStatus],
        f.factory_name AS [FactoryName],
        f.location AS [FactoryLocation]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.warehouses s LEFT JOIN staging.factories f ON f.factory_id=s.factory_id;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Warehouse')<>(SELECT COUNT_BIG(*) FROM staging.warehouses)
        THROW 50828,'Dimension source grain mismatch: Warehouse.',1;

    -- Business dimension: ProductionLine
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'ProductionLine',N'staging.production_lines',
      (SELECT s.line_id AS [LineID],
        s.line_name AS [LineName],
        s.factory_id AS [FactoryID],
        s.workers_per_shift AS [WorkersPerShift],
        s.shifts_per_day AS [ShiftsPerDay],
        s.shift_duration_minutes AS [ShiftDurationMinutes],
        s.target_efficiency AS [TargetEfficiency],
        s.baseline_downtime_rate AS [BaselineDowntimeRate],
        s.operating_status AS [OperatingStatus],
        f.factory_name AS [FactoryName]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.production_lines s LEFT JOIN staging.factories f ON f.factory_id=s.factory_id;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'ProductionLine')<>(SELECT COUNT_BIG(*) FROM staging.production_lines)
        THROW 50828,'Dimension source grain mismatch: ProductionLine.',1;

    -- Business dimension: Supplier
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Supplier',N'staging.suppliers',
      (SELECT s.supplier_id AS [SupplierID],
        s.supplier_name AS [SupplierName],
        s.country AS [Country],
        s.supplier_type AS [SupplierType],
        s.currency AS [CurrencyCode],
        s.standard_lead_time_days AS [StandardLeadTimeDays],
        s.payment_terms_days AS [PaymentTermsDays],
        s.delivery_reliability AS [DeliveryReliability],
        s.baseline_rejection_rate AS [BaselineRejectionRate],
        s.supplier_rating AS [SupplierRating],
        s.supplier_status AS [SupplierStatus]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.suppliers s;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Supplier')<>(SELECT COUNT_BIG(*) FROM staging.suppliers)
        THROW 50828,'Dimension source grain mismatch: Supplier.',1;

    -- Business dimension: Customer
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Customer',N'staging.customers',
      (SELECT s.customer_id AS [CustomerID],
        s.customer_name AS [CustomerName],
        s.country AS [Country],
        s.market_type AS [MarketType],
        s.customer_segment AS [CustomerSegment],
        s.currency AS [CurrencyCode],
        s.payment_terms_days AS [PaymentTermsDays],
        s.demand_weight AS [DemandWeight],
        s.customer_status AS [CustomerStatus]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.customers s;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Customer')<>(SELECT COUNT_BIG(*) FROM staging.customers)
        THROW 50828,'Dimension source grain mismatch: Customer.',1;

    -- Business dimension: Product
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Product',N'staging.products',
      (SELECT s.product_id AS [ProductID],
        s.sku AS [SKU],
        s.product_name AS [ProductName],
        s.product_category AS [ProductCategory],
        s.unit_of_measure AS [UnitOfMeasure],
        s.standard_selling_price_lkr AS [StandardSellingPriceLKR],
        s.standard_unit_cost_lkr AS [StandardUnitCostLKR],
        s.standard_material_cost_lkr AS [StandardMaterialCostLKR],
        s.standard_labour_cost_lkr AS [StandardLabourCostLKR],
        s.standard_overhead_cost_lkr AS [StandardOverheadCostLKR],
        s.ideal_cycle_time_minutes AS [IdealCycleTimeMinutes],
        s.demand_weight AS [DemandWeight],
        s.product_status AS [ProductStatus]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.products s;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Product')<>(SELECT COUNT_BIG(*) FROM staging.products)
        THROW 50828,'Dimension source grain mismatch: Product.',1;

    -- Business dimension: Material
    INSERT INTO #DimensionQueue (DimensionName,SourceTable,JsonRecord)
    SELECT N'Material',N'staging.materials',
      (SELECT s.material_id AS [MaterialID],
        s.material_code AS [MaterialCode],
        s.material_name AS [MaterialName],
        s.material_category AS [MaterialCategory],
        s.unit_of_measure AS [UnitOfMeasure],
        s.standard_unit_cost_lkr AS [StandardUnitCostLKR],
        s.minimum_order_quantity AS [MinimumOrderQuantity],
        s.standard_lead_time_days AS [StandardLeadTimeDays],
        s.material_status AS [MaterialStatus]
       FOR JSON PATH, INCLUDE_NULL_VALUES, WITHOUT_ARRAY_WRAPPER)
    FROM staging.materials s;
    IF (SELECT COUNT_BIG(*) FROM #DimensionQueue WHERE DimensionName=N'Material')<>(SELECT COUNT_BIG(*) FROM staging.materials)
        THROW 50828,'Dimension source grain mismatch: Material.',1;

    DECLARE @Dimension SYSNAME,@Source NVARCHAR(261),@Record NVARCHAR(MAX),
            @Key INT,@Action VARCHAR(30),@N BIGINT,@I BIGINT,@U BIGINT,@Unchanged BIGINT,
            @Target NVARCHAR(261);
    SET @StartedAt=SYSUTCDATETIME();

    -- The existing SCD engine accepts one JSON record at a time. Only 304
    -- master records are processed through it, not the large fact tables.
    DECLARE dim_cur CURSOR LOCAL FAST_FORWARD FOR
      SELECT DimensionName,SourceTable,JsonRecord FROM #DimensionQueue ORDER BY QueueID;
    OPEN dim_cur;
    FETCH NEXT FROM dim_cur INTO @Dimension,@Source,@Record;
    WHILE @@FETCH_STATUS=0
    BEGIN
        EXEC etl.usp_UpsertDimension
          @Dimension=@Dimension,@Record=@Record,@EffectiveFrom=@EffectiveFrom,
          @BatchID=@BatchID,@DimensionKey=@Key OUTPUT,@Action=@Action OUTPUT;
        IF @Key IS NULL OR @Key<=0 OR @Action IS NULL OR @Action NOT IN
           ('INSERTED','UNCHANGED','TYPE1_UPDATED','TYPE2_UPDATED','TYPE1_TYPE2_UPDATED')
          THROW 50829,'Unexpected SCD operation outcome.',1;
        INSERT INTO #DimensionActions VALUES(@Dimension,@Source,@Action);
        FETCH NEXT FROM dim_cur INTO @Dimension,@Source,@Record;
    END;
    CLOSE dim_cur;
    DEALLOCATE dim_cur;

    DECLARE result_cur CURSOR LOCAL FAST_FORWARD FOR
        SELECT DimensionName,SourceTable,COUNT_BIG(*),
          COUNT_BIG(CASE WHEN ActionName='INSERTED' THEN 1 END),
          COUNT_BIG(CASE WHEN ActionName IN ('TYPE1_UPDATED','TYPE2_UPDATED','TYPE1_TYPE2_UPDATED') THEN 1 END),
          COUNT_BIG(CASE WHEN ActionName='UNCHANGED' THEN 1 END)
        FROM #DimensionActions GROUP BY DimensionName,SourceTable;
    OPEN result_cur;
    FETCH NEXT FROM result_cur INTO @Dimension,@Source,@N,@I,@U,@Unchanged;
    WHILE @@FETCH_STATUS=0
    BEGIN
        SET @Target=N'dim.'+@Dimension;
        EXEC etl.usp_RecordWarehouseLoad @BatchID,@StagingBatchID,@Source,@Target,
          'HASH_COMPARISON',@StartedAt,@N,@I,@U,@Unchanged;
        FETCH NEXT FROM result_cur INTO @Dimension,@Source,@N,@I,@U,@Unchanged;
    END;
    CLOSE result_cur;
    DEALLOCATE result_cur;

    -- Audit automatically synchronized Item entities. Compare current keys
    -- and attributes before/after, including Type 1 name corrections.
    ;WITH SourceItems AS (
        SELECT 'PRODUCT' AS ItemType,product_id AS ItemID FROM staging.products
        UNION ALL SELECT 'MATERIAL',material_id FROM staging.materials
    )
    SELECT @N=COUNT_BIG(*),
           @I=COUNT_BIG(CASE WHEN b.ItemKey IS NULL THEN 1 END),
           @U=COUNT_BIG(CASE WHEN b.ItemKey IS NOT NULL AND
                 (b.ItemKey<>a.ItemKey OR b.ItemName<>a.ItemName OR b.RowHash<>a.RowHash) THEN 1 END)
    FROM SourceItems s
    JOIN dim.Item a ON a.ItemType=s.ItemType AND a.ItemID=s.ItemID AND a.ItemKey>0 AND a.IsCurrent=1
    LEFT JOIN #ItemBefore b ON b.ItemType=a.ItemType AND b.ItemID=a.ItemID;

    IF @N<>(SELECT COUNT_BIG(*) FROM staging.products)+(SELECT COUNT_BIG(*) FROM staging.materials)
        THROW 50830,'Unified Item dimension coverage mismatch.',1;
    SET @Unchanged=@N-@I-@U;
    EXEC etl.usp_RecordWarehouseLoad @BatchID,@StagingBatchID,N'staging.products + staging.materials',
       N'dim.Item','HASH_COMPARISON',@StartedAt,@N,@I,@U,@Unchanged;

    EXEC etl.usp_ValidateDimensionHistory;
END;
GO
PRINT 'Warehouse dimension loading procedures deployed.';
GO
