USE [IM_ERP];
GO

-- Index storage and usage statistics

WITH IndexStorage AS (

    SELECT
        object_id,
        index_id,
        SUM(row_count) AS indexed_rows,
        SUM(reserved_page_count) AS reserved_pages,
        SUM(used_page_count) AS used_pages
    FROM sys.dm_db_partition_stats
    GROUP BY
        object_id,
        index_id
)

SELECT
    s.name AS schema_name,
    t.name AS table_name,
    i.name AS index_name,
    i.type_desc AS index_type,

    st.indexed_rows,

    CAST(
        st.reserved_pages * 8.0 / 1024
        AS DECIMAL(12, 2)
    ) AS reserved_mb,

    CAST(
        st.used_pages * 8.0 / 1024
        AS DECIMAL(12, 2)
    ) AS used_mb,

    COALESCE(us.user_seeks, 0) AS user_seeks,
    COALESCE(us.user_scans, 0) AS user_scans,
    COALESCE(us.user_lookups, 0) AS user_lookups,
    COALESCE(us.user_updates, 0) AS user_updates,

    us.last_user_seek,
    us.last_user_scan

FROM sys.indexes AS i

INNER JOIN sys.tables AS t
    ON i.object_id = t.object_id

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

INNER JOIN IndexStorage AS st
    ON i.object_id = st.object_id
   AND i.index_id = st.index_id

LEFT JOIN sys.dm_db_index_usage_stats AS us
    ON us.database_id = DB_ID()
   AND us.object_id = i.object_id
   AND us.index_id = i.index_id

WHERE t.is_ms_shipped = 0
  AND i.index_id > 0

ORDER BY
    reserved_mb DESC,
    schema_name,
    table_name;
GO


-- Storage by index category

SELECT
    CASE
        WHEN i.is_primary_key = 1
            THEN 'Primary Key'
        WHEN i.is_unique_constraint = 1
            THEN 'Unique Constraint'
        ELSE 'Additional Index'
    END AS index_category,

    COUNT(DISTINCT CONCAT(
        i.object_id, ':', i.index_id
    )) AS index_count,

    CAST(
        SUM(ps.reserved_page_count) * 8.0 / 1024
        AS DECIMAL(12, 2)
    ) AS reserved_mb

FROM sys.indexes AS i

INNER JOIN sys.dm_db_partition_stats AS ps
    ON i.object_id = ps.object_id
   AND i.index_id = ps.index_id

INNER JOIN sys.tables AS t
    ON i.object_id = t.object_id

WHERE t.is_ms_shipped = 0
  AND i.index_id > 0

GROUP BY
    CASE
        WHEN i.is_primary_key = 1
            THEN 'Primary Key'
        WHEN i.is_unique_constraint = 1
            THEN 'Unique Constraint'
        ELSE 'Additional Index'
    END;
GO