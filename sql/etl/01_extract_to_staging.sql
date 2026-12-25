-- Phase 08: full, atomic extraction into a raw staging snapshot.
-- Run while IM_ERP is not being updated by another process.
:ON ERROR EXIT
USE [IM_DW];
GO
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO
CREATE OR ALTER PROCEDURE etl.usp_RefreshStaging
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    SET ANSI_PADDING ON;
    SET ANSI_WARNINGS ON;
    SET CONCAT_NULL_YIELDS_NULL ON;
    SET ARITHABORT ON;
    SET NUMERIC_ROUNDABORT OFF;

    IF @@TRANCOUNT <> 0
        THROW 50800, 'Call the staging refresh outside an existing transaction.', 1;
    IF SCHEMA_ID(N'staging') IS NULL
        THROW 50801, 'The staging schema has not been created.', 1;
    IF DB_ID(N'IM_ERP') IS NULL
        THROW 50802, 'IM_ERP is unavailable.', 1;

    -- Only the 33 validated ERP tables are extracted; audit tables are excluded.
    DECLARE @Registry TABLE (SourceSchema SYSNAME, TableName SYSNAME PRIMARY KEY);
    INSERT INTO @Registry VALUES
        (N'master',N'factories'),
        (N'master',N'warehouses'),
        (N'master',N'production_lines'),
        (N'master',N'suppliers'),
        (N'master',N'customers'),
        (N'master',N'products'),
        (N'master',N'materials'),
        (N'master',N'supplier_materials'),
        (N'master',N'bill_of_materials'),
        (N'procurement',N'purchase_requisitions'),
        (N'procurement',N'purchase_orders'),
        (N'procurement',N'purchase_order_items'),
        (N'procurement',N'inbound_deliveries'),
        (N'procurement',N'goods_receipts'),
        (N'procurement',N'goods_receipt_items'),
        (N'inventory',N'inventory_movements'),
        (N'inventory',N'inventory_snapshots'),
        (N'inventory',N'inventory_policies'),
        (N'production',N'production_plans'),
        (N'production',N'production_orders'),
        (N'production',N'material_consumption'),
        (N'production',N'production_operations'),
        (N'quality',N'quality_inspections'),
        (N'quality',N'quality_defects'),
        (N'sales',N'sales_orders'),
        (N'sales',N'sales_order_items'),
        (N'sales',N'sales_invoices'),
        (N'logistics',N'outbound_deliveries'),
        (N'logistics',N'outbound_delivery_items'),
        (N'logistics',N'shipments'),
        (N'finance',N'exchange_rates'),
        (N'finance',N'department_budgets'),
        (N'finance',N'operating_expenses');

    DECLARE @Result TABLE (
        SourceSchema SYSNAME, TableName SYSNAME,
        SourceRows BIGINT, StagedRows BIGINT,
        PRIMARY KEY (TableName)
    );
    DECLARE @BatchID BIGINT, @ExtractedAtUTC DATETIME2(3)=SYSUTCDATETIME(),
            @LockResult INT, @LockTaken BIT=0, @Total BIGINT=0,
            @Schema SYSNAME, @Table SYSNAME, @SourceID INT, @StageID INT,
            @Source NVARCHAR(400), @Stage NVARCHAR(300),
            @Columns NVARCHAR(MAX), @PK NVARCHAR(MAX), @SQL NVARCHAR(MAX),
            @SourceRows BIGINT, @StagedRows BIGINT, @Message NVARCHAR(2048),
            @IndexName SYSNAME;

    BEGIN TRY
        -- All staging and future warehouse writer procedures should use this same lock.
        EXEC @LockResult=sys.sp_getapplock
            @Resource=N'IM_DW_ETL_WRITER', @LockMode='Exclusive',
            @LockOwner='Session', @LockTimeout=10000;
        IF @LockResult<0
            THROW 50803, 'Another ETL writer is running.', 1;
        SET @LockTaken=1;

        -- Keep batch history even if the refresh transaction rolls back.
        INSERT INTO etl.BatchExecution(BatchName, LoadType)
        VALUES (N'Staging full refresh', N'FULL');
        SET @BatchID=CONVERT(BIGINT,SCOPE_IDENTITY());

        BEGIN TRANSACTION;

        DECLARE extract_cur CURSOR LOCAL FAST_FORWARD FOR
            SELECT SourceSchema,TableName FROM @Registry ORDER BY SourceSchema,TableName;
        OPEN extract_cur;
        FETCH NEXT FROM extract_cur INTO @Schema,@Table;

        WHILE @@FETCH_STATUS=0
        BEGIN
            SET @Source=N'[IM_ERP].'+QUOTENAME(@Schema)+N'.'+QUOTENAME(@Table);
            SET @Stage=N'[staging].'+QUOTENAME(@Table);
            SET @SourceID=NULL;
            SELECT @SourceID=t.object_id
            FROM IM_ERP.sys.tables t
            JOIN IM_ERP.sys.schemas s ON s.schema_id=t.schema_id
            WHERE s.name=@Schema AND t.name=@Table;

            IF @SourceID IS NULL
            BEGIN
                SET @Message=N'Missing ERP table: '+@Source;
                THROW 50804,@Message,1;
            END;

            IF EXISTS (SELECT 1 FROM IM_ERP.sys.columns
                       WHERE object_id=@SourceID
                         AND name IN (N'StagingBatchID',N'ExtractedAtUTC'))
                THROW 50805,'Source table conflicts with reserved staging columns.',1;

            SELECT @Columns=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(name)),N',')
                           WITHIN GROUP (ORDER BY column_id)
            FROM IM_ERP.sys.columns WHERE object_id=@SourceID;

            SELECT @PK=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(c.name)),N',')
                       WITHIN GROUP (ORDER BY ic.key_ordinal)
            FROM IM_ERP.sys.indexes i
            JOIN IM_ERP.sys.index_columns ic
              ON i.object_id=ic.object_id AND i.index_id=ic.index_id
            JOIN IM_ERP.sys.columns c
              ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE i.object_id=@SourceID AND i.is_primary_key=1 AND ic.key_ordinal>0;

            IF @PK IS NULL
            BEGIN
                SET @Message=N'Source primary key missing: '+@Source;
                THROW 50806,@Message,1;
            END;

            IF OBJECT_ID(@Stage,N'U') IS NULL
            BEGIN
                -- The cross join deliberately prevents identity inheritance.
                -- Source column types/values are preserved, with two ETL columns.
                SET @SQL=N'SELECT TOP (0) src.*,
                    ISNULL(CONVERT(BIGINT,@b),CONVERT(BIGINT,0)) AS StagingBatchID,
                    ISNULL(CONVERT(DATETIME2(3),@u),CONVERT(DATETIME2(3),''19000101'')) AS ExtractedAtUTC
                    INTO '+@Stage+
                    N' FROM '+@Source+N' AS src CROSS JOIN (SELECT 1 AS marker) AS q;';
                EXEC sys.sp_executesql @SQL,N'@b BIGINT,@u DATETIME2(3)',
                     @b=@BatchID,@u=@ExtractedAtUTC;
            END;

            SET @StageID=OBJECT_ID(@Stage,N'U');

            -- Fail closed on schema drift instead of silently discarding columns,
            -- narrowing numeric precision, or dropping an existing snapshot.
            IF EXISTS (
                SELECT name COLLATE DATABASE_DEFAULT,system_type_id,max_length,precision,scale,
                    collation_name COLLATE DATABASE_DEFAULT
                FROM IM_ERP.sys.columns WHERE object_id=@SourceID
                EXCEPT
                SELECT name,system_type_id,max_length,precision,scale,collation_name
                FROM sys.columns
                WHERE object_id=@StageID AND name NOT IN (N'StagingBatchID',N'ExtractedAtUTC')
            ) OR EXISTS (
                SELECT name,system_type_id,max_length,precision,scale,collation_name
                FROM sys.columns
                WHERE object_id=@StageID AND name NOT IN (N'StagingBatchID',N'ExtractedAtUTC')
                EXCEPT
                SELECT name COLLATE DATABASE_DEFAULT,system_type_id,max_length,precision,scale,
                    collation_name COLLATE DATABASE_DEFAULT
                FROM IM_ERP.sys.columns WHERE object_id=@SourceID
            ) OR EXISTS (
                SELECT 1 FROM sys.columns
                WHERE object_id=@StageID AND (is_identity=1 OR is_computed=1)
            ) OR NOT EXISTS (
                SELECT 1 FROM sys.columns WHERE object_id=@StageID AND name=N'StagingBatchID'
                  AND system_type_id=127 AND is_nullable=0
            ) OR NOT EXISTS (
                SELECT 1 FROM sys.columns WHERE object_id=@StageID AND name=N'ExtractedAtUTC'
                  AND system_type_id=42 AND scale=3 AND is_nullable=0
            )
            BEGIN
                SET @Message=N'Staging schema mismatch: '+@Stage;
                THROW 50807,@Message,1;
            END;

            SET @IndexName=N'UX_Staging_'+@Table+N'_SourceKey';
            IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id=@StageID AND name=@IndexName)
            BEGIN
                SET @SQL=N'CREATE UNIQUE CLUSTERED INDEX '+QUOTENAME(@IndexName)+
                         N' ON '+@Stage+N'('+@PK+N');';
                EXEC sys.sp_executesql @SQL;
            END;

            IF NOT EXISTS (
                SELECT 1 FROM sys.indexes WHERE object_id=@StageID AND name=@IndexName
                   AND is_unique=1 AND is_disabled=0 AND has_filter=0
            ) THROW 50808,'Staging source-key index is invalid.',1;

            -- Verify the index still contains the exact source PK columns.
            DECLARE @StagePK NVARCHAR(MAX);
            SELECT @StagePK=STRING_AGG(CONVERT(NVARCHAR(MAX),QUOTENAME(c.name)),N',')
                            WITHIN GROUP (ORDER BY ic.key_ordinal)
            FROM sys.indexes i JOIN sys.index_columns ic
              ON i.object_id=ic.object_id AND i.index_id=ic.index_id
            JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
            WHERE i.object_id=@StageID AND i.name=@IndexName AND ic.key_ordinal>0;
            IF @StagePK IS NULL OR @StagePK<>@PK
                THROW 50809,'Staging index does not match the ERP primary key.',1;

            SET @SQL=N'SELECT @n=COUNT_BIG(*) FROM '+@Source+N' WITH (TABLOCK,HOLDLOCK);';
            EXEC sys.sp_executesql @SQL,N'@n BIGINT OUTPUT',@n=@SourceRows OUTPUT;

            -- TRUNCATE and INSERT are both covered by the transaction.
            SET @SQL=N'TRUNCATE TABLE '+@Stage+N';
                INSERT INTO '+@Stage+N' ('+@Columns+N',[StagingBatchID],[ExtractedAtUTC])
                SELECT '+@Columns+N',@b,@u FROM '+@Source+N' WITH (TABLOCK,HOLDLOCK);
                SELECT @n=COUNT_BIG(*) FROM '+@Stage+N' WHERE StagingBatchID=@b;';
            EXEC sys.sp_executesql @SQL,N'@b BIGINT,@u DATETIME2(3),@n BIGINT OUTPUT',
                @b=@BatchID,@u=@ExtractedAtUTC,@n=@StagedRows OUTPUT;

            IF @SourceRows<>@StagedRows
            BEGIN
                SET @Message=N'Row count mismatch: '+@Stage;
                THROW 50810,@Message,1;
            END;

            INSERT INTO @Result VALUES(@Schema,@Table,@SourceRows,@StagedRows);
            SET @Total+=@StagedRows;
            SET @Message=CONCAT(N'Extracted ',@Schema,N'.',@Table,N': ',@StagedRows,N' rows');
            RAISERROR(N'%s',0,1,@Message) WITH NOWAIT;
            FETCH NEXT FROM extract_cur INTO @Schema,@Table;
        END;

        CLOSE extract_cur;
        DEALLOCATE extract_cur;

        IF (SELECT COUNT(*) FROM @Result)<>33
            THROW 50811,'Expected all 33 ERP tables.',1;

        UPDATE etl.BatchExecution
        SET CompletedAtUTC=SYSUTCDATETIME(),ExecutionStatus=N'SUCCESS',
            RecordsExtracted=@Total,RecordsInserted=@Total
        WHERE BatchID=@BatchID;

        COMMIT TRANSACTION;
        EXEC sys.sp_releaseapplock @Resource=N'IM_DW_ETL_WRITER',@LockOwner='Session';
        SET @LockTaken=0;

        SELECT SourceSchema,TableName,SourceRows,StagedRows,
               StagedRows-SourceRows AS Difference,N'PASS' AS ValidationStatus
        FROM @Result ORDER BY SourceSchema,TableName;
        SELECT @BatchID AS StagingBatchID,COUNT(*) AS TablesExtracted,
               SUM(SourceRows) AS SourceRecords,SUM(StagedRows) AS StagedRecords,
               SUM(StagedRows-SourceRows) AS RecordDifference,
               N'SUCCESS' AS ExecutionStatus
        FROM @Result;
    END TRY
    BEGIN CATCH
        IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
        IF CURSOR_STATUS('local','extract_cur')>=0 CLOSE extract_cur;
        IF CURSOR_STATUS('local','extract_cur')>=-1 DEALLOCATE extract_cur;
        IF @BatchID IS NOT NULL
            UPDATE etl.BatchExecution
                SET CompletedAtUTC=SYSUTCDATETIME(),ExecutionStatus=N'FAILED',
                    ErrorMessage=LEFT(ERROR_MESSAGE(),4000)
                WHERE BatchID=@BatchID;
        IF @LockTaken=1
            EXEC sys.sp_releaseapplock @Resource=N'IM_DW_ETL_WRITER',@LockOwner='Session';
        THROW;
    END CATCH;
END;
GO
EXEC etl.usp_RefreshStaging;
GO
