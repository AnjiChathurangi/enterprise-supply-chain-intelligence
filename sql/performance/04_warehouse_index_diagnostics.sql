USE [IM_DW];
GO

SET NOCOUNT ON;


-- =============================================
-- D01. DATABASE CONFIGURATION
-- =============================================

PRINT 'D01 - Database configuration';

SELECT
    name AS DatabaseName,
    compatibility_level AS CompatibilityLevel,
    recovery_model_desc AS RecoveryModel,
    is_auto_create_stats_on AS AutoCreateStatistics,
    is_auto_update_stats_on AS AutoUpdateStatistics,
    is_query_store_on AS QueryStoreEnabled

FROM sys.databases
WHERE database_id = DB_ID();


-- =============================================
-- D02. QUERY STORE STATUS
-- =============================================

PRINT 'D02 - Query Store configuration';

SELECT
    actual_state_desc AS ActualState,
    desired_state_desc AS DesiredState,
    current_storage_size_mb AS CurrentStorageMB,
    max_storage_size_mb AS MaximumStorageMB,
    query_capture_mode_desc AS CaptureMode,
    readonly_reason AS ReadOnlyReason

FROM sys.database_query_store_options;


-- =============================================
-- D03. TABLE AND INDEX COUNTS
-- =============================================

PRINT 'D03 - Table and index inventory';

SELECT
    s.name AS SchemaName,
    t.name AS TableName,

    SUM(CASE
        WHEN i.type = 1
        THEN 1 ELSE 0 END)
        AS ClusteredIndexes,

    SUM(CASE
        WHEN i.type = 2
        THEN 1 ELSE 0 END)
        AS NonclusteredIndexes,

    SUM(CASE
        WHEN i.is_unique = 1
        THEN 1 ELSE 0 END)
        AS UniqueIndexes,

    SUM(CASE
        WHEN i.has_filter = 1
        THEN 1 ELSE 0 END)
        AS FilteredIndexes

FROM sys.tables AS t

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

INNER JOIN sys.indexes AS i
    ON t.object_id = i.object_id

WHERE s.name IN ('dim', 'fact', 'ref', 'etl')
  AND i.index_id > 0

GROUP BY s.name, t.name
ORDER BY s.name, t.name;


-- =============================================
-- D04. INDEX STORAGE AND ROW COUNTS
-- =============================================

PRINT 'D04 - Index storage';

SELECT
    s.name AS SchemaName,
    t.name AS TableName,
    i.name AS IndexName,
    i.type_desc AS IndexType,

    SUM(p.row_count) AS IndexRows,

    CAST(
        SUM(p.reserved_page_count) * 8.0 / 1024
        AS DECIMAL(18,3)
    ) AS ReservedMB,

    CAST(
        SUM(p.used_page_count) * 8.0 / 1024
        AS DECIMAL(18,3)
    ) AS UsedMB

FROM sys.dm_db_partition_stats AS p

INNER JOIN sys.tables AS t
    ON p.object_id = t.object_id

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

INNER JOIN sys.indexes AS i
    ON p.object_id = i.object_id
   AND p.index_id = i.index_id

WHERE s.name IN ('dim', 'fact', 'ref', 'etl')

GROUP BY
    s.name,
    t.name,
    i.name,
    i.type_desc

ORDER BY ReservedMB DESC;


-- =============================================
-- D05. INDEX USAGE
-- =============================================

PRINT 'D05 - Index usage statistics';

SELECT
    s.name AS SchemaName,
    t.name AS TableName,
    i.name AS IndexName,

    COALESCE(u.user_seeks, 0) AS UserSeeks,
    COALESCE(u.user_scans, 0) AS UserScans,
    COALESCE(u.user_lookups, 0) AS UserLookups,
    COALESCE(u.user_updates, 0) AS UserUpdates,

    u.last_user_seek AS LastUserSeek,
    u.last_user_scan AS LastUserScan

FROM sys.indexes AS i

INNER JOIN sys.tables AS t
    ON i.object_id = t.object_id

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

LEFT JOIN sys.dm_db_index_usage_stats AS u
    ON u.database_id = DB_ID()
   AND u.object_id = i.object_id
   AND u.index_id = i.index_id

WHERE s.name = 'fact'
  AND i.index_id > 0

ORDER BY
    COALESCE(u.user_seeks, 0)
    + COALESCE(u.user_scans, 0) DESC,
    t.name;


-- =============================================
-- D06. CONSTRAINT HEALTH
-- =============================================

PRINT 'D06 - Constraint health';

SELECT
    'CHECK' AS ConstraintType,
    COUNT(*) AS TotalConstraints,

    SUM(CASE
        WHEN is_disabled = 1
        THEN 1 ELSE 0 END)
        AS DisabledConstraints,

    SUM(CASE
        WHEN is_not_trusted = 1
        THEN 1 ELSE 0 END)
        AS UntrustedConstraints

FROM sys.check_constraints

UNION ALL

SELECT
    'FOREIGN KEY',
    COUNT(*),

    SUM(CASE
        WHEN is_disabled = 1
        THEN 1 ELSE 0 END),

    SUM(CASE
        WHEN is_not_trusted = 1
        THEN 1 ELSE 0 END)

FROM sys.foreign_keys;


-- =============================================
-- D07. DISABLED INDEXES
-- =============================================

PRINT 'D07 - Disabled indexes';

SELECT
    s.name AS SchemaName,
    t.name AS TableName,
    i.name AS IndexName

FROM sys.indexes AS i

INNER JOIN sys.tables AS t
    ON i.object_id = t.object_id

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

WHERE i.is_disabled = 1;


-- =============================================
-- D08. MOST EXPENSIVE CAPTURED QUERIES
-- =============================================

PRINT 'D08 - Query Store logical reads';

SELECT TOP (10)
    q.query_id AS QueryID,
    p.plan_id AS PlanID,

    SUM(rs.count_executions) AS ExecutionCount,

    CAST(
        SUM(
            rs.avg_logical_io_reads
            * rs.count_executions
        )
        / NULLIF(
            SUM(rs.count_executions),
            0
        )
        AS DECIMAL(19,2)
    ) AS AverageLogicalReads,

    CAST(
        SUM(
            rs.avg_duration
            * rs.count_executions
        )
        / NULLIF(
            SUM(rs.count_executions),
            0
        )
        / 1000.0
        AS DECIMAL(19,2)
    ) AS AverageDurationMS,

    LEFT(qt.query_sql_text, 250) AS QueryText

FROM sys.query_store_query AS q

INNER JOIN sys.query_store_query_text AS qt
    ON q.query_text_id = qt.query_text_id

INNER JOIN sys.query_store_plan AS p
    ON q.query_id = p.query_id

INNER JOIN sys.query_store_runtime_stats AS rs
    ON p.plan_id = rs.plan_id

WHERE rs.execution_type = 0

GROUP BY
    q.query_id,
    p.plan_id,
    LEFT(qt.query_sql_text, 250)

ORDER BY AverageLogicalReads DESC;

GO