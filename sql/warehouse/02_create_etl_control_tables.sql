USE [IM_DW];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY

    BEGIN TRANSACTION;


    -- ==================================================
    -- TABLE 01: ETL BATCH EXECUTION
    -- ==================================================

    IF OBJECT_ID(
        N'etl.BatchExecution', N'U'
    ) IS NULL
    BEGIN

        CREATE TABLE etl.BatchExecution
        (
            BatchID BIGINT IDENTITY(1,1)
                NOT NULL,

            BatchName NVARCHAR(200)
                NOT NULL,

            LoadType VARCHAR(20)
                NOT NULL,

            StartedAtUTC DATETIME2(3)
                NOT NULL
                CONSTRAINT DF_BatchExecution_StartedAt
                DEFAULT SYSUTCDATETIME(),

            CompletedAtUTC DATETIME2(3)
                NULL,

            ExecutionStatus VARCHAR(20)
                NOT NULL
                CONSTRAINT DF_BatchExecution_Status
                DEFAULT 'RUNNING',

            RecordsExtracted BIGINT
                NOT NULL DEFAULT 0,

            RecordsInserted BIGINT
                NOT NULL DEFAULT 0,

            RecordsUpdated BIGINT
                NOT NULL DEFAULT 0,

            RecordsUnchanged BIGINT
                NOT NULL DEFAULT 0,

            RecordsRejected BIGINT
                NOT NULL DEFAULT 0,

            ErrorMessage NVARCHAR(MAX)
                NULL,


            CONSTRAINT PK_BatchExecution
                PRIMARY KEY CLUSTERED (BatchID),


            CONSTRAINT CK_BatchExecution_LoadType
                CHECK
                (
                    LoadType IN
                    (
                        'FULL',
                        'INCREMENTAL'
                    )
                ),


            CONSTRAINT CK_BatchExecution_Status
                CHECK
                (
                    ExecutionStatus IN
                    (
                        'RUNNING',
                        'SUCCESS',
                        'FAILED',
                        'PARTIAL',
                        'CANCELLED'
                    )
                ),


            CONSTRAINT CK_BatchExecution_RecordCounts
                CHECK
                (
                    RecordsExtracted >= 0
                    AND RecordsInserted >= 0
                    AND RecordsUpdated >= 0
                    AND RecordsUnchanged >= 0
                    AND RecordsRejected >= 0
                ),


            CONSTRAINT CK_BatchExecution_Timestamps
                CHECK
                (
                    (
                        ExecutionStatus = 'RUNNING'
                        AND CompletedAtUTC IS NULL
                    )
                    OR
                    (
                        ExecutionStatus <> 'RUNNING'
                        AND CompletedAtUTC IS NOT NULL
                        AND CompletedAtUTC >= StartedAtUTC
                    )
                )

        );

    END;


    -- ==================================================
    -- TABLE 02: TABLE LOAD EXECUTION
    -- ==================================================

    IF OBJECT_ID(
        N'etl.TableLoadExecution', N'U'
    ) IS NULL
    BEGIN

        CREATE TABLE etl.TableLoadExecution
        (
            TableLoadID BIGINT IDENTITY(1,1)
                NOT NULL,

            BatchID BIGINT
                NOT NULL,

            SourceTable NVARCHAR(261)
                NOT NULL,

            TargetTable NVARCHAR(261)
                NOT NULL,

            StartedAtUTC DATETIME2(3)
                NOT NULL
                CONSTRAINT DF_TableLoadExecution_StartedAt
                DEFAULT SYSUTCDATETIME(),

            CompletedAtUTC DATETIME2(3)
                NULL,

            ExecutionStatus VARCHAR(20)
                NOT NULL
                CONSTRAINT DF_TableLoadExecution_Status
                DEFAULT 'RUNNING',

            RecordsExtracted BIGINT
                NOT NULL DEFAULT 0,

            RecordsInserted BIGINT
                NOT NULL DEFAULT 0,

            RecordsUpdated BIGINT
                NOT NULL DEFAULT 0,

            RecordsUnchanged BIGINT
                NOT NULL DEFAULT 0,

            RecordsRejected BIGINT
                NOT NULL DEFAULT 0,

            ErrorMessage NVARCHAR(MAX)
                NULL,


            CONSTRAINT PK_TableLoadExecution
                PRIMARY KEY CLUSTERED (TableLoadID),


            CONSTRAINT FK_TableLoadExecution_Batch
                FOREIGN KEY (BatchID)
                REFERENCES etl.BatchExecution (BatchID),


            CONSTRAINT UQ_TableLoadExecution_BatchLoad
                UNIQUE (BatchID, TableLoadID),


            CONSTRAINT CK_TableLoadExecution_Status
                CHECK
                (
                    ExecutionStatus IN
                    (
                        'RUNNING',
                        'SUCCESS',
                        'FAILED',
                        'PARTIAL',
                        'CANCELLED'
                    )
                ),


            CONSTRAINT CK_TableLoadExecution_RecordCounts
                CHECK
                (
                    RecordsExtracted >= 0
                    AND RecordsInserted >= 0
                    AND RecordsUpdated >= 0
                    AND RecordsUnchanged >= 0
                    AND RecordsRejected >= 0
                ),


            CONSTRAINT CK_TableLoadExecution_Timestamps
                CHECK
                (
                    (
                        ExecutionStatus = 'RUNNING'
                        AND CompletedAtUTC IS NULL
                    )
                    OR
                    (
                        ExecutionStatus <> 'RUNNING'
                        AND CompletedAtUTC IS NOT NULL
                        AND CompletedAtUTC >= StartedAtUTC
                    )
                )

        );

    END;


    -- ==================================================
    -- TABLE 03: INCREMENTAL LOAD WATERMARK
    -- ==================================================

    IF OBJECT_ID(
        N'etl.LoadWatermark', N'U'
    ) IS NULL
    BEGIN

        CREATE TABLE etl.LoadWatermark
        (
            WatermarkID BIGINT IDENTITY(1,1)
                NOT NULL,

            SourceTable NVARCHAR(261)
                NOT NULL,

            TargetTable NVARCHAR(261)
                NOT NULL,

            ChangeDetectionStrategy VARCHAR(30)
                NOT NULL,

            WatermarkColumn SYSNAME
                NULL,

            LastSuccessfulWatermark NVARCHAR(250)
                NULL,

            LastSuccessfulBatchID BIGINT
                NULL,

            UpdatedAtUTC DATETIME2(3)
                NOT NULL
                CONSTRAINT DF_LoadWatermark_UpdatedAt
                DEFAULT SYSUTCDATETIME(),


            CONSTRAINT PK_LoadWatermark
                PRIMARY KEY CLUSTERED (WatermarkID),


            CONSTRAINT UQ_LoadWatermark_SourceTarget
                UNIQUE
                (
                    SourceTable,
                    TargetTable
                ),


            CONSTRAINT FK_LoadWatermark_Batch
                FOREIGN KEY (LastSuccessfulBatchID)
                REFERENCES etl.BatchExecution (BatchID),


            CONSTRAINT CK_LoadWatermark_Strategy
                CHECK
                (
                    ChangeDetectionStrategy IN
                    (
                        'FULL_REFRESH',
                        'KEY_COMPARISON',
                        'HASH_COMPARISON',
                        'DATE_WATERMARK',
                        'ID_WATERMARK'
                    )
                ),


            CONSTRAINT CK_LoadWatermark_Column
                CHECK
                (
                    ChangeDetectionStrategy NOT IN
                    (
                        'DATE_WATERMARK',
                        'ID_WATERMARK'
                    )
                    OR WatermarkColumn IS NOT NULL
                ),


            CONSTRAINT CK_LoadWatermark_SuccessfulBatch
                CHECK
                (
                    LastSuccessfulWatermark IS NULL
                    OR LastSuccessfulBatchID IS NOT NULL
                )

        );

    END;


    -- ==================================================
    -- TABLE 04: ETL ERROR LOG
    -- ==================================================

    IF OBJECT_ID(
        N'etl.ErrorLog', N'U'
    ) IS NULL
    BEGIN

        CREATE TABLE etl.ErrorLog
        (
            ErrorID BIGINT IDENTITY(1,1)
                NOT NULL,

            BatchID BIGINT
                NOT NULL,

            TableLoadID BIGINT
                NULL,

            SourceTable NVARCHAR(261)
                NULL,

            SourceRecordID NVARCHAR(200)
                NULL,

            ErrorCategory VARCHAR(50)
                NOT NULL,

            ErrorMessage NVARCHAR(MAX)
                NOT NULL,

            SourceRecordDetails NVARCHAR(MAX)
                NULL,

            ErrorAtUTC DATETIME2(3)
                NOT NULL
                CONSTRAINT DF_ErrorLog_ErrorAt
                DEFAULT SYSUTCDATETIME(),


            CONSTRAINT PK_ErrorLog
                PRIMARY KEY CLUSTERED (ErrorID),


            CONSTRAINT FK_ErrorLog_Batch
                FOREIGN KEY (BatchID)
                REFERENCES etl.BatchExecution (BatchID),


            CONSTRAINT FK_ErrorLog_TableLoad
                FOREIGN KEY
                (
                    BatchID,
                    TableLoadID
                )
                REFERENCES etl.TableLoadExecution
                (
                    BatchID,
                    TableLoadID
                ),


            CONSTRAINT CK_ErrorLog_RecordDetails
                CHECK
                (
                    SourceRecordDetails IS NULL
                    OR ISJSON(SourceRecordDetails) = 1
                )

        );

    END;


    -- ==================================================
    -- ETL MONITORING INDEXES
    -- ==================================================

    IF NOT EXISTS
    (
        SELECT 1
        FROM sys.indexes
        WHERE object_id =
            OBJECT_ID(N'etl.BatchExecution')
        AND name =
            N'IX_BatchExecution_StatusStartedAt'
    )
    BEGIN

        CREATE NONCLUSTERED INDEX
            IX_BatchExecution_StatusStartedAt

        ON etl.BatchExecution
        (
            ExecutionStatus,
            StartedAtUTC DESC
        )

        INCLUDE
        (
            BatchName,
            LoadType,
            CompletedAtUTC
        );

    END;


    IF NOT EXISTS
    (
        SELECT 1
        FROM sys.indexes
        WHERE object_id =
            OBJECT_ID(N'etl.TableLoadExecution')
        AND name =
            N'IX_TableLoadExecution_BatchStatus'
    )
    BEGIN

        CREATE NONCLUSTERED INDEX
            IX_TableLoadExecution_BatchStatus

        ON etl.TableLoadExecution
        (
            BatchID,
            ExecutionStatus
        )

        INCLUDE
        (
            SourceTable,
            TargetTable,
            RecordsInserted,
            RecordsUpdated,
            RecordsRejected
        );

    END;


    IF NOT EXISTS
    (
        SELECT 1
        FROM sys.indexes
        WHERE object_id =
            OBJECT_ID(N'etl.ErrorLog')
        AND name =
            N'IX_ErrorLog_BatchErrorAt'
    )
    BEGIN

        CREATE NONCLUSTERED INDEX
            IX_ErrorLog_BatchErrorAt

        ON etl.ErrorLog
        (
            BatchID,
            ErrorAtUTC DESC
        )

        INCLUDE
        (
            TableLoadID,
            SourceTable,
            ErrorCategory
        );

    END;


    COMMIT TRANSACTION;

    PRINT 'ETL control tables and indexes created successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO


-- Display created ETL tables

SELECT
    s.name AS SchemaName,
    t.name AS TableName

FROM sys.tables AS t

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

WHERE s.name = N'etl'

ORDER BY t.name;

GO