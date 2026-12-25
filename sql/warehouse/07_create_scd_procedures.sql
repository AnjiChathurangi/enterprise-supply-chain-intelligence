USE [IM_DW];
GO

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO

CREATE OR ALTER PROCEDURE etl.usp_UpsertDimension
    @Dimension SYSNAME,
    @Record NVARCHAR(MAX),
    @EffectiveFrom DATETIME2(3),
    @BatchID BIGINT,
    @DimensionKey INT OUTPUT,
    @Action VARCHAR(30) OUTPUT,
    @InternalItem BIT = 0
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    SET ANSI_PADDING ON;
    SET ANSI_WARNINGS ON;
    SET CONCAT_NULL_YIELDS_NULL ON;
    SET ARITHABORT ON;
    SET NUMERIC_ROUNDABORT OFF;

    DECLARE @OpenEnd DATETIME2(3) =
        '9999-12-31T23:59:59.999';

    SET @DimensionKey = NULL;
    SET @Action = NULL;

    -- Supported dimension registry

    DECLARE @Registry TABLE
    (
        DimensionName SYSNAME PRIMARY KEY,
        KeyColumn SYSNAME,
        BusinessKey SYSNAME,
        IsHistorical BIT,
        Type1Columns NVARCHAR(MAX)
    );

    INSERT INTO @Registry
    VALUES
    (
        'Factory',
        'FactoryKey',
        'FactoryID',
        0,
        NULL
    ),
    (
        'Warehouse',
        'WarehouseKey',
        'WarehouseID',
        0,
        NULL
    ),
    (
        'ProductionLine',
        'ProductionLineKey',
        'LineID',
        0,
        NULL
    ),
    (
        'Supplier',
        'SupplierKey',
        'SupplierID',
        1,
        'SupplierName,DeliveryReliability,BaselineRejectionRate'
    ),
    (
        'Customer',
        'CustomerKey',
        'CustomerID',
        1,
        'CustomerName,DemandWeight'
    ),
    (
        'Product',
        'ProductKey',
        'ProductID',
        1,
        'ProductName,DemandWeight'
    ),
    (
        'Material',
        'MaterialKey',
        'MaterialID',
        1,
        'MaterialName'
    ),
    (
        'Item',
        'ItemKey',
        'ItemID',
        1,
        'ItemName'
    );

    DECLARE @KeyColumn SYSNAME;
    DECLARE @BusinessKey SYSNAME;
    DECLARE @IsHistorical BIT;
    DECLARE @Type1Columns NVARCHAR(MAX);

    SELECT
        @KeyColumn = KeyColumn,
        @BusinessKey = BusinessKey,
        @IsHistorical = IsHistorical,
        @Type1Columns = Type1Columns
    FROM @Registry
    WHERE DimensionName = @Dimension;

    IF @KeyColumn IS NULL
        THROW 50700, 'Unsupported dimension.', 1;

    IF @Dimension = 'Item' AND @InternalItem = 0
        THROW 50701, 'Item must be synchronized from Product or Material.', 1;

    IF @Record IS NULL OR ISJSON(@Record, OBJECT) <> 1
        THROW 50702, 'A valid JSON object is required.', 1;

    IF @EffectiveFrom IS NULL
       OR @EffectiveFrom < '2023-01-01'
       OR @EffectiveFrom >= @OpenEnd
        THROW 50703, 'Invalid effective timestamp.', 1;

    IF @BatchID IS NULL
        THROW 50704, 'A valid ETL batch is required.', 1;

    DECLARE @QualifiedTable NVARCHAR(300) =
        N'dim.' + QUOTENAME(@Dimension);

    DECLARE @ObjectID INT =
        OBJECT_ID(@QualifiedTable, 'U');

    DECLARE @BusinessID NVARCHAR(4000) =
        JSON_VALUE(@Record, '$.' + @BusinessKey);

    DECLARE @ItemType VARCHAR(15) =
        JSON_VALUE(@Record, '$.ItemType');

    IF @BusinessID IS NULL
       OR LEN(TRIM(@BusinessID)) = 0
       OR DATALENGTH(CONVERT(VARCHAR(MAX), @BusinessID)) > 30
        THROW 50705, 'Invalid business identifier.', 1;

    IF @Dimension = 'Item'
       AND
       (
           @ItemType IS NULL
           OR @ItemType NOT IN ('MATERIAL', 'PRODUCT')
       )
        THROW 50706, 'Invalid ItemType.', 1;


    -- Build the attribute registry from the existing schema.

    DECLARE @Columns TABLE
    (
        ColumnID INT PRIMARY KEY,
        ColumnName SYSNAME,
        TypeDeclaration NVARCHAR(100),
        IsBusinessKey BIT,
        IsType1 BIT,
        IsNullable BIT
    );

    INSERT INTO @Columns
    SELECT
        c.column_id,
        c.name,

        CASE
            WHEN t.name IN ('varchar', 'char')
                THEN t.name + '('
                     + CONVERT(VARCHAR(10), c.max_length)
                     + ')'

            WHEN t.name IN ('nvarchar', 'nchar')
                THEN t.name + '('
                     + CONVERT(VARCHAR(10), c.max_length / 2)
                     + ')'

            WHEN t.name IN ('decimal', 'numeric')
                THEN t.name + '('
                     + CONVERT(VARCHAR(10), c.precision)
                     + ','
                     + CONVERT(VARCHAR(10), c.scale)
                     + ')'

            ELSE t.name
        END,

        CASE
            WHEN c.name = @BusinessKey
                 OR
                 (
                     @Dimension = 'Item'
                     AND c.name = 'ItemType'
                 )
                THEN 1
            ELSE 0
        END,

        CASE
            WHEN @IsHistorical = 0 THEN 1

            WHEN EXISTS
            (
                SELECT 1
                FROM STRING_SPLIT(@Type1Columns, ',')
                WHERE value = c.name
            )
                THEN 1

            ELSE 0
        END,

        c.is_nullable

    FROM sys.columns AS c

    INNER JOIN sys.types AS t
        ON c.user_type_id = t.user_type_id

    WHERE c.object_id = @ObjectID
      AND c.is_identity = 0
      AND c.name NOT IN
      (
          'SourceSystem',
          'CreatedAtUTC',
          'UpdatedAtUTC',
          'BatchID',
          'RowHash',
          'EffectiveFrom',
          'EffectiveTo',
          'IsCurrent',
          'VersionNumber'
      );


    -- Require complete records and reject unexpected properties.

    IF EXISTS
    (
        SELECT 1
        FROM @Columns AS c
        WHERE NOT EXISTS
        (
            SELECT 1
            FROM OPENJSON(@Record) AS j
            WHERE j.[key] COLLATE Latin1_General_100_BIN2 =
                  c.ColumnName COLLATE Latin1_General_100_BIN2
        )
    )
        THROW 50707, 'Required dimension attribute is missing.', 1;

    IF EXISTS
    (
        SELECT 1
        FROM OPENJSON(@Record) AS j
        WHERE NOT EXISTS
        (
            SELECT 1
            FROM @Columns AS c
            WHERE j.[key] COLLATE Latin1_General_100_BIN2 =
                  c.ColumnName COLLATE Latin1_General_100_BIN2
        )
    )
        THROW 50708, 'Unexpected dimension attribute.', 1;

    IF EXISTS
    (
        SELECT 1
        FROM OPENJSON(@Record)
        GROUP BY [key] COLLATE Latin1_General_100_BIN2
        HAVING COUNT(*) > 1
    )
        THROW 50709, 'Duplicate JSON property.', 1;

    IF EXISTS
    (
        SELECT 1
        FROM @Columns AS c
        INNER JOIN OPENJSON(@Record) AS j
            ON j.[key] COLLATE Latin1_General_100_BIN2 =
               c.ColumnName COLLATE Latin1_General_100_BIN2
        WHERE
            (c.IsNullable = 0 AND j.type = 0)
            OR j.type IN (4, 5)
    )
        THROW 50710, 'Invalid dimension attribute value.', 1;


    -- Validate character lengths before typed conversion.

    IF EXISTS
    (
        SELECT 1
        FROM sys.columns AS c
        INNER JOIN OPENJSON(@Record) AS j
            ON j.[key] COLLATE Latin1_General_100_BIN2 =
               c.name COLLATE Latin1_General_100_BIN2
        WHERE c.object_id = @ObjectID
          AND
          (
              (
                  TYPE_NAME(c.user_type_id)
                      IN ('nvarchar', 'nchar')
                  AND DATALENGTH(j.value) > c.max_length
              )
              OR
              (
                  TYPE_NAME(c.user_type_id)
                      IN ('varchar', 'char')
                  AND DATALENGTH(
                      CONVERT(VARCHAR(MAX), j.value)
                  ) > c.max_length
              )
          )
    )
        THROW 50711, 'Dimension attribute exceeds column length.', 1;


    -- Generate SQL expressions from trusted schema metadata.

    DECLARE @ColumnList NVARCHAR(MAX);
    DECLARE @SourceList NVARCHAR(MAX);
    DECLARE @JsonSchema NVARCHAR(MAX);
    DECLARE @Type1Set NVARCHAR(MAX);
    DECLARE @Type1Source NVARCHAR(MAX);
    DECLARE @Type1Target NVARCHAR(MAX);
    DECLARE @HashColumns NVARCHAR(MAX);
    DECLARE @TargetHashColumns NVARCHAR(MAX);

    SELECT
        @ColumnList = STRING_AGG(
            CONVERT(NVARCHAR(MAX), QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID),

        @SourceList = STRING_AGG(
            CONVERT(NVARCHAR(MAX), 's.' + QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID),

        @JsonSchema = STRING_AGG(
            CONVERT(
                NVARCHAR(MAX),
                QUOTENAME(ColumnName)
                + ' ' + TypeDeclaration
                + ' ''$.' + ColumnName + ''''
            ),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID)

    FROM @Columns;

    SELECT
        @Type1Set = STRING_AGG(
            CONVERT(
                NVARCHAR(MAX),
                QUOTENAME(ColumnName)
                + '=s.' + QUOTENAME(ColumnName)
            ),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID),

        @Type1Source = STRING_AGG(
            CONVERT(NVARCHAR(MAX), 's.' + QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID),

        @Type1Target = STRING_AGG(
            CONVERT(NVARCHAR(MAX), 'd.' + QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID)

    FROM @Columns
    WHERE IsBusinessKey = 0
      AND IsType1 = 1;

    SELECT
        @HashColumns = STRING_AGG(
            CONVERT(NVARCHAR(MAX), 's.' + QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID),

        @TargetHashColumns = STRING_AGG(
            CONVERT(NVARCHAR(MAX), 'd.' + QUOTENAME(ColumnName)),
            ','
        ) WITHIN GROUP (ORDER BY ColumnID)

    FROM @Columns
    WHERE IsBusinessKey = 0
      AND
      (
          @IsHistorical = 0
          OR IsType1 = 0
      );

    DECLARE @Join NVARCHAR(MAX) =
        N'd.' + QUOTENAME(@BusinessKey)
        + N'=s.' + QUOTENAME(@BusinessKey);

    IF @Dimension = 'Item'
        SET @Join += N' AND d.ItemType=s.ItemType';

    DECLARE @SQL NVARCHAR(MAX);
    DECLARE @OwnTransaction BIT =
        CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;

    DECLARE @LockResult INT;

    BEGIN TRY

        IF @OwnTransaction = 1
            BEGIN TRANSACTION;
        ELSE
            SAVE TRANSACTION DimensionUpsertSave;


        -- Serialize dimension changes to avoid concurrent version races.

        EXEC @LockResult = sys.sp_getapplock
            @Resource = N'IM_DW_DIMENSION_SCD',
            @LockMode = 'Exclusive',
            @LockOwner = 'Transaction',
            @LockTimeout = 15000;

        IF @LockResult < 0
            THROW 50712, 'Unable to acquire dimension processing lock.', 1;

        IF NOT EXISTS
        (
            SELECT 1
            FROM etl.BatchExecution
            WHERE BatchID = @BatchID
              AND ExecutionStatus = 'RUNNING'
        )
            THROW 50713, 'ETL batch must exist and be running.', 1;


        -- Reject attempts to modify reserved dimension members.

        SET @SQL = N'
            IF EXISTS
            (
                SELECT 1
                FROM ' + @QualifiedTable + N' AS d
                CROSS JOIN OPENJSON(@Record)
                WITH (' + @JsonSchema + N') AS s
                WHERE ' + @Join + N'
                  AND d.' + QUOTENAME(@KeyColumn) + N' <= 0
            )
                THROW 50714, ''Reserved dimension member.'', 1;
        ';

        EXEC sys.sp_executesql
            @SQL,
            N'@Record NVARCHAR(MAX)',
            @Record;


        -- Canonical typed source record and SHA-256 hash.

        SET @SQL = N'
            SELECT *
            INTO #Incoming
            FROM OPENJSON(@Record)
            WITH (' + @JsonSchema + N');

            DECLARE @NewHash BINARY(32);

            SELECT @NewHash =
                HASHBYTES
                (
                    ''SHA2_256'',
                    (
                        SELECT ' + @HashColumns + N'
                        FOR JSON PATH,
                        INCLUDE_NULL_VALUES,
                        WITHOUT_ARRAY_WRAPPER
                    )
                )
            FROM #Incoming AS s;

            DECLARE @CurrentKey INT;
            DECLARE @CurrentHash BINARY(32);
            DECLARE @CurrentFrom DATETIME2(3);
            DECLARE @CurrentVersion INT;
            DECLARE @Type1Changed BIT = 0;

            SELECT
                @CurrentKey = d.' + QUOTENAME(@KeyColumn) + N',
                @CurrentHash = HASHBYTES
                (
                    ''SHA2_256'',
                    (
                        SELECT ' + @TargetHashColumns + N'
                        FOR JSON PATH,
                        INCLUDE_NULL_VALUES,
                        WITHOUT_ARRAY_WRAPPER
                    )
                )'
                +
                CASE WHEN @IsHistorical = 1 THEN N',
                    @CurrentFrom = d.EffectiveFrom,
                    @CurrentVersion = d.VersionNumber'
                ELSE N'' END
                + N'
            FROM ' + @QualifiedTable + N' AS d
            WITH (UPDLOCK, HOLDLOCK)
            INNER JOIN #Incoming AS s
                ON ' + @Join
                +
                CASE WHEN @IsHistorical = 1
                    THEN N' WHERE d.IsCurrent = 1'
                    ELSE N''
                END
                + N';

            IF @CurrentKey IS NULL
            BEGIN
                '
                +
                CASE WHEN @IsHistorical = 1 THEN N'
                    IF EXISTS
                    (
                        SELECT 1
                        FROM ' + @QualifiedTable + N' AS d
                        INNER JOIN #Incoming AS s
                            ON ' + @Join + N'
                    )
                        THROW 50715,
                            ''Historical entity has no current version.'',
                            1;
                '
                ELSE N'' END
                + N'

                INSERT INTO ' + @QualifiedTable + N'
                (
                    ' + @ColumnList + N',
                    BatchID,
                    RowHash'
                    +
                    CASE WHEN @IsHistorical = 1 THEN N',
                        EffectiveFrom,
                        EffectiveTo,
                        IsCurrent,
                        VersionNumber'
                    ELSE N'' END
                    + N'
                )
                SELECT
                    ' + @SourceList + N',
                    @BatchID,
                    @NewHash'
                    +
                    CASE WHEN @IsHistorical = 1 THEN N',
                        @EffectiveFrom,
                        @OpenEnd,
                        1,
                        1'
                    ELSE N'' END
                    + N'
                FROM #Incoming AS s;

                SET @DimensionKey =
                    CONVERT(INT, SCOPE_IDENTITY());

                SET @Action = ''INSERTED'';
                RETURN;
            END;

            SET @DimensionKey = @CurrentKey;
        ';


        IF @IsHistorical = 0
        BEGIN

            SET @SQL += N'
                IF @CurrentHash = @NewHash
                BEGIN
                    SET @Action = ''UNCHANGED'';
                    RETURN;
                END;

                UPDATE d
                SET
                    ' + @Type1Set + N',
                    RowHash = @NewHash,
                    BatchID = @BatchID,
                    UpdatedAtUTC = SYSUTCDATETIME()
                FROM ' + @QualifiedTable + N' AS d
                INNER JOIN #Incoming AS s
                    ON ' + @Join + N';

                SET @Action = ''TYPE1_UPDATED'';
            ';

        END;

        ELSE
        BEGIN

            SET @SQL += N'

                -- Reject retroactive changes.
                IF @EffectiveFrom < @CurrentFrom
                    THROW 50716,
                        ''Retroactive dimension changes are unsupported.'',
                        1;

                IF @CurrentHash <> @NewHash
                   AND @EffectiveFrom <= @CurrentFrom
                    THROW 50717,
                        ''New version must begin after current version.'',
                        1;


                -- Type 1 corrections apply across all versions.

                UPDATE d
                SET
                    ' + @Type1Set + N',
                    BatchID = @BatchID,
                    UpdatedAtUTC = SYSUTCDATETIME()
                FROM ' + @QualifiedTable + N' AS d
                INNER JOIN #Incoming AS s
                    ON ' + @Join + N'
                WHERE EXISTS
                (
                    SELECT ' + @Type1Source + N'
                    EXCEPT
                    SELECT ' + @Type1Target + N'
                );

                IF @@ROWCOUNT > 0
                    SET @Type1Changed = 1;


                IF @CurrentHash = @NewHash
                BEGIN
                    SET @Action =
                        CASE WHEN @Type1Changed = 1
                            THEN ''TYPE1_UPDATED''
                            ELSE ''UNCHANGED''
                        END;

                    RETURN;
                END;


                -- Expire current version.

                UPDATE ' + @QualifiedTable + N'
                SET
                    EffectiveTo = @EffectiveFrom,
                    IsCurrent = 0,
                    BatchID = @BatchID,
                    UpdatedAtUTC = SYSUTCDATETIME()
                WHERE ' + QUOTENAME(@KeyColumn) + N' = @CurrentKey;


                -- Create the new historical version.

                INSERT INTO ' + @QualifiedTable + N'
                (
                    ' + @ColumnList + N',
                    BatchID,
                    RowHash,
                    EffectiveFrom,
                    EffectiveTo,
                    IsCurrent,
                    VersionNumber
                )
                SELECT
                    ' + @SourceList + N',
                    @BatchID,
                    @NewHash,
                    @EffectiveFrom,
                    @OpenEnd,
                    1,
                    @CurrentVersion + 1
                FROM #Incoming AS s;

                SET @DimensionKey =
                    CONVERT(INT, SCOPE_IDENTITY());

                SET @Action =
                    CASE WHEN @Type1Changed = 1
                        THEN ''TYPE1_TYPE2_UPDATED''
                        ELSE ''TYPE2_UPDATED''
                    END;
            ';

        END;


        EXEC sys.sp_executesql
            @SQL,
            N'
                @Record NVARCHAR(MAX),
                @BatchID BIGINT,
                @EffectiveFrom DATETIME2(3),
                @OpenEnd DATETIME2(3),
                @DimensionKey INT OUTPUT,
                @Action VARCHAR(30) OUTPUT
            ',
            @Record = @Record,
            @BatchID = @BatchID,
            @EffectiveFrom = @EffectiveFrom,
            @OpenEnd = @OpenEnd,
            @DimensionKey = @DimensionKey OUTPUT,
            @Action = @Action OUTPUT;


        -- Synchronize Product and Material with Item.

        IF @Dimension IN ('Product', 'Material')
        BEGIN

            DECLARE @ItemRecord NVARCHAR(MAX);
            DECLARE @ItemKey INT;
            DECLARE @ItemAction VARCHAR(30);

            IF @Dimension = 'Product'
            BEGIN

                SELECT @ItemRecord =
                (
                    SELECT
                        'PRODUCT' AS ItemType,
                        ProductID AS ItemID,
                        SKU AS ItemCode,
                        ProductName AS ItemName,
                        ProductCategory AS ItemCategory,
                        UnitOfMeasure,
                        StandardUnitCostLKR,
                        ProductStatus AS ItemStatus

                    FROM dim.Product
                    WHERE ProductKey = @DimensionKey

                    FOR JSON PATH,
                        INCLUDE_NULL_VALUES,
                        WITHOUT_ARRAY_WRAPPER
                );

            END;

            ELSE
            BEGIN

                SELECT @ItemRecord =
                (
                    SELECT
                        'MATERIAL' AS ItemType,
                        MaterialID AS ItemID,
                        MaterialCode AS ItemCode,
                        MaterialName AS ItemName,
                        MaterialCategory AS ItemCategory,
                        UnitOfMeasure,
                        StandardUnitCostLKR,
                        MaterialStatus AS ItemStatus

                    FROM dim.Material
                    WHERE MaterialKey = @DimensionKey

                    FOR JSON PATH,
                        INCLUDE_NULL_VALUES,
                        WITHOUT_ARRAY_WRAPPER
                );

            END;

            EXEC etl.usp_UpsertDimension
                @Dimension = 'Item',
                @Record = @ItemRecord,
                @EffectiveFrom = @EffectiveFrom,
                @BatchID = @BatchID,
                @DimensionKey = @ItemKey OUTPUT,
                @Action = @ItemAction OUTPUT,
                @InternalItem = 1;

        END;


        IF @OwnTransaction = 1
            COMMIT TRANSACTION;

    END TRY

    BEGIN CATCH

        IF @OwnTransaction = 1 AND XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        ELSE IF @OwnTransaction = 0 AND XACT_STATE() = 1
            ROLLBACK TRANSACTION DimensionUpsertSave;

        THROW;

    END CATCH;

END;
GO


CREATE OR ALTER PROCEDURE etl.usp_ResolveDimensionKey
    @Dimension SYSNAME,
    @BusinessID VARCHAR(30),
    @AsOfDate DATETIME2(3),
    @DimensionKey INT OUTPUT,
    @ItemType VARCHAR(15) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Registry TABLE
    (
        DimensionName SYSNAME PRIMARY KEY,
        KeyColumn SYSNAME,
        BusinessKey SYSNAME,
        IsHistorical BIT
    );

    INSERT INTO @Registry
    VALUES
        ('Factory', 'FactoryKey', 'FactoryID', 0),
        ('Warehouse', 'WarehouseKey', 'WarehouseID', 0),
        ('ProductionLine', 'ProductionLineKey', 'LineID', 0),
        ('Supplier', 'SupplierKey', 'SupplierID', 1),
        ('Customer', 'CustomerKey', 'CustomerID', 1),
        ('Product', 'ProductKey', 'ProductID', 1),
        ('Material', 'MaterialKey', 'MaterialID', 1),
        ('Item', 'ItemKey', 'ItemID', 1);

    DECLARE @KeyColumn SYSNAME;
    DECLARE @BusinessKey SYSNAME;
    DECLARE @IsHistorical BIT;

    SELECT
        @KeyColumn = KeyColumn,
        @BusinessKey = BusinessKey,
        @IsHistorical = IsHistorical
    FROM @Registry
    WHERE DimensionName = @Dimension;

    IF @KeyColumn IS NULL
        THROW 50720, 'Unsupported dimension lookup.', 1;

    IF @IsHistorical = 1 AND @AsOfDate IS NULL
        THROW 50721, 'Historical lookup requires an effective date.', 1;

    IF @Dimension = 'Item'
       AND
       (
           @ItemType IS NULL
           OR @ItemType NOT IN ('PRODUCT', 'MATERIAL')
       )
        THROW 50722, 'Item lookup requires a valid ItemType.', 1;

    SET @DimensionKey = -1;

    DECLARE @MatchCount INT;

    DECLARE @SQL NVARCHAR(MAX) =
        N'SELECT
            @MatchCount = COUNT(*),
            @DimensionKey = COALESCE(
                MAX(' + QUOTENAME(@KeyColumn) + N'),
                -1
            )
          FROM dim.' + QUOTENAME(@Dimension) + N'
          WHERE ' + QUOTENAME(@BusinessKey) + N' = @BusinessID
            AND ' + QUOTENAME(@KeyColumn) + N' > 0';

    IF @IsHistorical = 1
        SET @SQL += N'
            AND EffectiveFrom <= @AsOfDate
            AND @AsOfDate < EffectiveTo';

    IF @Dimension = 'Item'
        SET @SQL += N'
            AND ItemType = @ItemType';

    EXEC sys.sp_executesql
        @SQL,
        N'
            @BusinessID VARCHAR(30),
            @AsOfDate DATETIME2(3),
            @ItemType VARCHAR(15),
            @MatchCount INT OUTPUT,
            @DimensionKey INT OUTPUT
        ',
        @BusinessID = @BusinessID,
        @AsOfDate = @AsOfDate,
        @ItemType = @ItemType,
        @MatchCount = @MatchCount OUTPUT,
        @DimensionKey = @DimensionKey OUTPUT;

    IF @MatchCount > 1
        THROW 50723, 'Overlapping dimension versions detected.', 1;

END;
GO


CREATE OR ALTER PROCEDURE etl.usp_ValidateDimensionHistory
AS
BEGIN
    SET NOCOUNT ON;

    CREATE TABLE #Results
    (
        DimensionName SYSNAME,
        ValidationCheck VARCHAR(50),
        FailedRecords BIGINT
    );

    DECLARE @Registry TABLE
    (
        DimensionName SYSNAME,
        KeyColumn SYSNAME,
        BusinessKeys NVARCHAR(200)
    );

    INSERT INTO @Registry
    VALUES
        ('Supplier', 'SupplierKey', 'SupplierID'),
        ('Customer', 'CustomerKey', 'CustomerID'),
        ('Product', 'ProductKey', 'ProductID'),
        ('Material', 'MaterialKey', 'MaterialID'),
        ('Item', 'ItemKey', 'ItemType, ItemID');

    DECLARE @Dimension SYSNAME;
    DECLARE @KeyColumn SYSNAME;
    DECLARE @BusinessKeys NVARCHAR(200);
    DECLARE @SQL NVARCHAR(MAX);

    DECLARE history_cursor CURSOR LOCAL FAST_FORWARD
    FOR
        SELECT
            DimensionName,
            KeyColumn,
            BusinessKeys
        FROM @Registry;

    OPEN history_cursor;

    FETCH NEXT FROM history_cursor
    INTO @Dimension, @KeyColumn, @BusinessKeys;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        SET @SQL = N'

            INSERT INTO #Results
            SELECT
                @Dimension,
                ''Exactly one current version'',
                COUNT_BIG(*)
            FROM
            (
                SELECT ' + @BusinessKeys + N'
                FROM dim.' + QUOTENAME(@Dimension) + N'
                WHERE ' + QUOTENAME(@KeyColumn) + N' > 0
                GROUP BY ' + @BusinessKeys + N'
                HAVING SUM(CONVERT(INT, IsCurrent)) <> 1
            ) AS Invalid;


            ;WITH History AS
            (
                SELECT
                    EffectiveFrom,
                    EffectiveTo,
                    MAX(EffectiveTo) OVER
                    (
                        PARTITION BY ' + @BusinessKeys + N'
                        ORDER BY EffectiveFrom, VersionNumber
                        ROWS BETWEEN UNBOUNDED PRECEDING
                        AND 1 PRECEDING
                    ) AS PreviousMaximumEnd
                FROM dim.' + QUOTENAME(@Dimension) + N'
                WHERE ' + QUOTENAME(@KeyColumn) + N' > 0
            )
            INSERT INTO #Results
            SELECT
                @Dimension,
                ''No overlapping periods'',
                COUNT_BIG(*)
            FROM History
            WHERE PreviousMaximumEnd > EffectiveFrom;


            ;WITH History AS
            (
                SELECT
                    EffectiveFrom,
                    LAG(EffectiveTo) OVER
                    (
                        PARTITION BY ' + @BusinessKeys + N'
                        ORDER BY VersionNumber
                    ) AS PreviousEnd
                FROM dim.' + QUOTENAME(@Dimension) + N'
                WHERE ' + QUOTENAME(@KeyColumn) + N' > 0
            )
            INSERT INTO #Results
            SELECT
                @Dimension,
                ''Continuous effective periods'',
                COUNT_BIG(*)
            FROM History
            WHERE PreviousEnd IS NOT NULL
              AND PreviousEnd <> EffectiveFrom;


            ;WITH Versions AS
            (
                SELECT
                    VersionNumber,
                    ROW_NUMBER() OVER
                    (
                        PARTITION BY ' + @BusinessKeys + N'
                        ORDER BY EffectiveFrom, VersionNumber
                    ) AS ExpectedVersion
                FROM dim.' + QUOTENAME(@Dimension) + N'
                WHERE ' + QUOTENAME(@KeyColumn) + N' > 0
            )
            INSERT INTO #Results
            SELECT
                @Dimension,
                ''Sequential version numbers'',
                COUNT_BIG(*)
            FROM Versions
            WHERE VersionNumber <> ExpectedVersion;


            INSERT INTO #Results
            SELECT
                @Dimension,
                ''Required change detection metadata'',
                COUNT_BIG(*)
            FROM dim.' + QUOTENAME(@Dimension) + N'
            WHERE ' + QUOTENAME(@KeyColumn) + N' > 0
              AND
              (
                  RowHash IS NULL
                  OR BatchID IS NULL
              );
        ';

        EXEC sys.sp_executesql
            @SQL,
            N'@Dimension SYSNAME',
            @Dimension;

        FETCH NEXT FROM history_cursor
        INTO @Dimension, @KeyColumn, @BusinessKeys;

    END;

    CLOSE history_cursor;
    DEALLOCATE history_cursor;

    SELECT
        DimensionName,
        ValidationCheck,
        FailedRecords,
        CASE WHEN FailedRecords = 0
            THEN 'PASS'
            ELSE 'FAIL'
        END AS ValidationStatus
    FROM #Results
    ORDER BY DimensionName, ValidationCheck;

    IF EXISTS
    (
        SELECT 1
        FROM #Results
        WHERE FailedRecords > 0
    )
        THROW 50724, 'Dimension history validation failed.', 1;

END;
GO

SELECT
    SCHEMA_NAME(schema_id) AS SchemaName,
    name AS ProcedureName
FROM sys.procedures
WHERE schema_id = SCHEMA_ID('etl')
  AND name IN
  (
      'usp_UpsertDimension',
      'usp_ResolveDimensionKey',
      'usp_ValidateDimensionHistory'
  )
ORDER BY name;
GO