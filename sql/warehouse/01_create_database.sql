USE [master];
GO

SET NOCOUNT ON;

-- Verify the operational source database exists

IF DB_ID(N'IM_ERP') IS NULL
BEGIN
    THROW 50300,
        'Source database IM_ERP does not exist.',
        1;
END;


-- Retrieve the operational database collation

DECLARE @SourceCollation SYSNAME;

SELECT
    @SourceCollation = collation_name
FROM sys.databases
WHERE name = N'IM_ERP';


-- Validate the collation name

IF @SourceCollation IS NULL
    OR NOT EXISTS
    (
        SELECT 1
        FROM sys.fn_helpcollations()
        WHERE name = @SourceCollation
    )
BEGIN
    THROW 50302,
        'Source database collation is invalid.',
        1;
END;


-- Create the warehouse only if it does not exist

IF DB_ID(N'IM_DW') IS NULL
BEGIN

    BEGIN TRY

        DECLARE @CreateDatabaseSQL NVARCHAR(MAX);

        SET @CreateDatabaseSQL =
            N'CREATE DATABASE [IM_DW] COLLATE '
            + @SourceCollation
            + N';';

        EXEC sys.sp_executesql
            @CreateDatabaseSQL;

        IF DB_ID(N'IM_DW') IS NULL
        BEGIN
            THROW 50303,
                'Warehouse database creation failed.',
                1;
        END;

        PRINT 'Database IM_DW created successfully.';

    END TRY

    BEGIN CATCH

        THROW;

    END CATCH;

END;
ELSE
BEGIN

    PRINT 'Database IM_DW already exists.';

END;

GO

-- Verify database collation compatibility

IF
(
    SELECT collation_name
    FROM sys.databases
    WHERE name = N'IM_DW'
)
<>
(
    SELECT collation_name
    FROM sys.databases
    WHERE name = N'IM_ERP'
)
BEGIN
    THROW 50301,
        'IM_DW and IM_ERP database collations differ.',
        1;
END;

GO


-- Configure the warehouse database

ALTER DATABASE [IM_DW]
SET COMPATIBILITY_LEVEL = 160;

ALTER DATABASE [IM_DW]
SET RECOVERY SIMPLE;

ALTER DATABASE [IM_DW]
SET AUTO_CLOSE OFF;

ALTER DATABASE [IM_DW]
SET AUTO_SHRINK OFF;

ALTER DATABASE [IM_DW]
SET AUTO_CREATE_STATISTICS ON;

ALTER DATABASE [IM_DW]
SET AUTO_UPDATE_STATISTICS ON;

ALTER DATABASE [IM_DW]
SET QUERY_STORE = ON;

ALTER DATABASE [IM_DW]
SET QUERY_STORE
(
    OPERATION_MODE = READ_WRITE,
    CLEANUP_POLICY =
    (
        STALE_QUERY_THRESHOLD_DAYS = 30
    ),
    DATA_FLUSH_INTERVAL_SECONDS = 900,
    INTERVAL_LENGTH_MINUTES = 60,
    MAX_STORAGE_SIZE_MB = 100,
    QUERY_CAPTURE_MODE = AUTO,
    SIZE_BASED_CLEANUP_MODE = AUTO
);

GO

PRINT 'Warehouse database configuration completed.';
GO


-- Create warehouse schemas

USE [IM_DW];
GO

IF SCHEMA_ID(N'staging') IS NULL
    EXEC(N'CREATE SCHEMA staging AUTHORIZATION dbo;');

IF SCHEMA_ID(N'dim') IS NULL
    EXEC(N'CREATE SCHEMA dim AUTHORIZATION dbo;');

IF SCHEMA_ID(N'fact') IS NULL
    EXEC(N'CREATE SCHEMA fact AUTHORIZATION dbo;');

IF SCHEMA_ID(N'ref') IS NULL
    EXEC(N'CREATE SCHEMA ref AUTHORIZATION dbo;');

IF SCHEMA_ID(N'etl') IS NULL
    EXEC(N'CREATE SCHEMA etl AUTHORIZATION dbo;');

IF SCHEMA_ID(N'reporting') IS NULL
    EXEC(N'CREATE SCHEMA reporting AUTHORIZATION dbo;');

GO

PRINT 'Warehouse schemas created successfully.';
GO


-- Display database configuration

SELECT
    name AS DatabaseName,
    state_desc AS DatabaseState,
    compatibility_level AS CompatibilityLevel,
    recovery_model_desc AS RecoveryModel,
    collation_name AS DatabaseCollation,
    is_auto_close_on AS AutoCloseEnabled,
    is_auto_shrink_on AS AutoShrinkEnabled,
    is_auto_create_stats_on AS AutoCreateStatistics,
    is_auto_update_stats_on AS AutoUpdateStatistics,
    is_query_store_on AS QueryStoreEnabled
FROM sys.databases
WHERE name = N'IM_DW';


-- Display warehouse schemas

SELECT
    name AS SchemaName
FROM sys.schemas
WHERE name IN
(
    'staging',
    'dim',
    'fact',
    'ref',
    'etl',
    'reporting'
)
ORDER BY name;

GO