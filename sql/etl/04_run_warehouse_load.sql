-- Phase 08: transactional warehouse orchestration.
-- Run after deploying 02_load_dimensions.sql and 03_load_facts_references.sql.
:ON ERROR EXIT
USE [IM_DW];
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO
CREATE OR ALTER PROCEDURE etl.usp_LoadWarehouseFromStaging
    @LoadType VARCHAR(20)='FULL',
    @EffectiveFrom DATETIME2(3)='2023-01-01T00:00:00',
    @StagingBatchID BIGINT=NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET ANSI_PADDING ON;
    SET ANSI_WARNINGS ON;
    SET CONCAT_NULL_YIELDS_NULL ON;
    SET ARITHABORT ON;
    SET NUMERIC_ROUNDABORT OFF;
    IF @@TRANCOUNT<>0 THROW 50840,'Call this procedure outside a caller transaction.',1;
    IF @LoadType IS NULL OR @LoadType NOT IN ('FULL','INCREMENTAL')
        THROW 50841,'Invalid warehouse load type.',1;
    IF @EffectiveFrom IS NULL OR @EffectiveFrom<'2023-01-01'
        THROW 50842,'Invalid SCD effective date.',1;

    DECLARE @LockResult INT,@LockTaken BIT=0,@BatchID BIGINT,
            @Table SYSNAME,@SQL NVARCHAR(MAX),@N BIGINT,@Matches BIGINT,
            @StageRows BIGINT=0,@ExpectedStageRows BIGINT,@Phase NVARCHAR(261)=N'Staging preflight',
            @BatchName NVARCHAR(200),@Mapped BIGINT,@Inserted BIGINT,@Updated BIGINT,@Unchanged BIGINT;
    DECLARE @Registry TABLE (TableName SYSNAME PRIMARY KEY);
    INSERT INTO @Registry VALUES
        (N'factories'),
        (N'warehouses'),
        (N'production_lines'),
        (N'suppliers'),
        (N'customers'),
        (N'products'),
        (N'materials'),
        (N'supplier_materials'),
        (N'bill_of_materials'),
        (N'purchase_requisitions'),
        (N'purchase_orders'),
        (N'purchase_order_items'),
        (N'inbound_deliveries'),
        (N'goods_receipts'),
        (N'goods_receipt_items'),
        (N'inventory_movements'),
        (N'inventory_snapshots'),
        (N'inventory_policies'),
        (N'production_plans'),
        (N'production_orders'),
        (N'material_consumption'),
        (N'production_operations'),
        (N'quality_inspections'),
        (N'quality_defects'),
        (N'sales_orders'),
        (N'sales_order_items'),
        (N'sales_invoices'),
        (N'outbound_deliveries'),
        (N'outbound_delivery_items'),
        (N'shipments'),
        (N'exchange_rates'),
        (N'department_budgets'),
        (N'operating_expenses');

    BEGIN TRY
        EXEC @LockResult=sys.sp_getapplock @Resource=N'IM_DW_ETL_WRITER',
            @LockMode='Exclusive',@LockOwner='Session',@LockTimeout=10000;
        IF @LockResult<0 THROW 50843,'Another ETL writer is running.',1;
        SET @LockTaken=1;

        IF @StagingBatchID IS NULL
            SELECT TOP(1) @StagingBatchID=BatchID
            FROM etl.BatchExecution
            WHERE BatchName=N'Staging full refresh' AND ExecutionStatus='SUCCESS'
            ORDER BY BatchID DESC;

        SELECT @ExpectedStageRows=RecordsExtracted
        FROM etl.BatchExecution
        WHERE BatchID=@StagingBatchID AND BatchName=N'Staging full refresh'
          AND ExecutionStatus='SUCCESS' AND RecordsExtracted=RecordsInserted;
        IF @ExpectedStageRows IS NULL
            THROW 50844,'No successful, reconciled staging batch available.',1;

        IF EXISTS(SELECT TableName FROM @Registry EXCEPT SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID(N'staging'))
           OR EXISTS(SELECT name FROM sys.tables WHERE schema_id=SCHEMA_ID(N'staging') EXCEPT SELECT TableName FROM @Registry)
           THROW 50845,'Staging registry mismatch.',1;

        DECLARE stage_cur CURSOR LOCAL FAST_FORWARD FOR SELECT TableName FROM @Registry;
        OPEN stage_cur;
        FETCH NEXT FROM stage_cur INTO @Table;
        WHILE @@FETCH_STATUS=0
        BEGIN
            SET @SQL=N'SELECT @n=COUNT_BIG(*),@m=COUNT_BIG(CASE WHEN StagingBatchID=@b THEN 1 END)
                       FROM staging.'+QUOTENAME(@Table)+N';';
            EXEC sys.sp_executesql @SQL,N'@b BIGINT,@n BIGINT OUTPUT,@m BIGINT OUTPUT',
                @b=@StagingBatchID,@n=@N OUTPUT,@m=@Matches OUTPUT;
            IF @N<>@Matches THROW 50846,'Staging batch mismatch: refresh all source tables.',1;
            SET @StageRows+=@N;
            FETCH NEXT FROM stage_cur INTO @Table;
        END;
        CLOSE stage_cur;
        DEALLOCATE stage_cur;

        IF @StageRows<>@ExpectedStageRows OR @StageRows=0
            THROW 50847,'Staging count does not reconcile with latest extract audit.',1;

        -- The batch row commits first, so a rolled-back load can still be audited.
        SET @BatchName=CONCAT(N'Warehouse load from staging batch ',@StagingBatchID);
        INSERT INTO etl.BatchExecution(BatchName,LoadType) VALUES(@BatchName,@LoadType);
        SET @BatchID=CONVERT(BIGINT,SCOPE_IDENTITY());

        BEGIN TRANSACTION;
        SET @Phase=N'Dimension loading';
        RAISERROR(N'Loading conformed dimensions and SCD versions...',0,1) WITH NOWAIT;
        EXEC etl.usp_LoadWarehouseDimensions @BatchID,@StagingBatchID,@EffectiveFrom;

        SET @Phase=N'Reference and fact loading';
        RAISERROR(N'Loading reference tables and fact tables...',0,1) WITH NOWAIT;
        EXEC etl.usp_LoadWarehouseFactsAndReferences @BatchID,@StagingBatchID;

        SET @Phase=N'Final checks before commit';
        IF (SELECT COUNT(*) FROM etl.TableLoadExecution WHERE BatchID=@BatchID AND ExecutionStatus='SUCCESS')<>37
            THROW 50848,'Expected 16 dimension and 21 fact/reference load results.',1;

        -- The full historical source observation window is 2023-2025.
        -- Reconcile core sales quantities and financial amounts at the current reporting cutoff.
        IF EXISTS (
            SELECT 1 FROM reporting.vw_OrderFulfillment
            WHERE HeaderConsistent<>1 OR DispatchedQuantity<>RecordedDispatchedQuantity
               OR DeliveredQuantity<>RecordedDeliveredQuantity
               OR OutstandingQuantity<>RecordedOutstandingQuantity
               OR OrderedQuantity<DispatchedQuantity OR DispatchedQuantity<DeliveredQuantity
        )
            THROW 50849,'Order fulfillment reconciliation failed.',1;
        IF EXISTS (
            SELECT 1 FROM reporting.vw_MonthlyFinancials
            WHERE OperatingProfitLKR<>GrossProfitLKR-FreightCostLKR-OperatingExpenseLKR-ProductionLossLKR
        )
            THROW 50850,'Financial identity reconciliation failed.',1;
        IF EXISTS(SELECT 1 FROM sys.foreign_keys WHERE is_disabled=1 OR is_not_trusted=1)
           OR EXISTS(SELECT 1 FROM sys.check_constraints WHERE is_disabled=1 OR is_not_trusted=1)
            THROW 50851,'A warehouse constraint is disabled or untrusted.',1;

        SELECT @Mapped=SUM(RecordsExtracted),@Inserted=SUM(RecordsInserted),
               @Updated=SUM(RecordsUpdated),@Unchanged=SUM(RecordsUnchanged)
        FROM etl.TableLoadExecution WHERE BatchID=@BatchID;
        IF @Mapped<>@Inserted+@Updated+@Unchanged
            THROW 50852,'Warehouse batch actions do not reconcile.',1;
        UPDATE etl.BatchExecution
        SET ExecutionStatus='SUCCESS',CompletedAtUTC=SYSUTCDATETIME(),
            RecordsExtracted=@Mapped,RecordsInserted=@Inserted,
            RecordsUpdated=@Updated,RecordsUnchanged=@Unchanged
        WHERE BatchID=@BatchID;

        COMMIT TRANSACTION;
        EXEC sys.sp_releaseapplock @Resource=N'IM_DW_ETL_WRITER',@LockOwner='Session';
        SET @LockTaken=0;

        SELECT SourceTable,TargetTable,RecordsExtracted AS MappedRecords,
               RecordsInserted,RecordsUpdated,RecordsUnchanged,ExecutionStatus
        FROM etl.TableLoadExecution WHERE BatchID=@BatchID ORDER BY TargetTable;
        SELECT @BatchID AS WarehouseBatchID,@StagingBatchID AS StagingBatchID,
               @StageRows AS RawStagingRows,37 AS TargetsProcessed,@Mapped AS MappedRecords,
               @Inserted AS NewBusinessRecords,@Updated AS UpdatedBusinessRecords,
               @Unchanged AS UnchangedBusinessRecords,N'SUCCESS' AS ExecutionStatus;
        SELECT s.name AS WarehouseSchema,COUNT(DISTINCT t.object_id) AS TableCount,
               SUM(p.rows) AS RecordCount
        FROM sys.tables t JOIN sys.schemas s ON t.schema_id=s.schema_id
        JOIN sys.partitions p ON p.object_id=t.object_id
        WHERE s.name IN ('dim','fact','ref') AND p.index_id IN (0,1)
        GROUP BY s.name ORDER BY s.name;
    END TRY
    BEGIN CATCH
        DECLARE @Error NVARCHAR(4000)=ERROR_MESSAGE();
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        IF CURSOR_STATUS('local','stage_cur')>=0 CLOSE stage_cur;
        IF CURSOR_STATUS('local','stage_cur')>=-1 DEALLOCATE stage_cur;
        IF @BatchID IS NOT NULL
        BEGIN
            UPDATE etl.BatchExecution SET ExecutionStatus='FAILED',
               CompletedAtUTC=SYSUTCDATETIME(),ErrorMessage=@Error WHERE BatchID=@BatchID;
            INSERT INTO etl.ErrorLog(BatchID,SourceTable,ErrorCategory,ErrorMessage)
               VALUES(@BatchID,@Phase,'WAREHOUSE_LOAD',@Error);
        END;
        IF @LockTaken=1
            EXEC sys.sp_releaseapplock @Resource=N'IM_DW_ETL_WRITER',@LockOwner='Session';
        THROW;
    END CATCH;
END;
GO
-- Initial load of current master attributes as the historical baseline.
EXEC etl.usp_LoadWarehouseFromStaging @LoadType='FULL',@EffectiveFrom='2023-01-01T00:00:00';
GO
