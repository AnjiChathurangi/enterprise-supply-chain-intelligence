USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- R01: Enterprise OEE reconciliation
-- =============================================

WITH SourceMetrics AS
(
    SELECT
        SUM(planned_minutes)
            AS planned_minutes,

        SUM(operating_minutes)
            AS operating_minutes,

        SUM(
            ideal_cycle_time_minutes
            * produced_quantity
        ) AS ideal_production_minutes,

        SUM(CAST(produced_quantity AS BIGINT))
            AS produced_quantity,

        SUM(CAST(accepted_quantity AS BIGINT))
            AS accepted_quantity

    FROM production.production_operations
)

SELECT
    planned_minutes,
    operating_minutes,
    ideal_production_minutes,
    produced_quantity,
    accepted_quantity,

    CAST(
        CAST(operating_minutes AS FLOAT)
        / NULLIF(planned_minutes, 0)
        * 100.0
        AS DECIMAL(19, 6)
    ) AS availability_pct,

    CAST(
        CAST(ideal_production_minutes AS FLOAT)
        / NULLIF(operating_minutes, 0)
        * 100.0
        AS DECIMAL(19, 6)
    ) AS performance_pct,

    CAST(
        CAST(accepted_quantity AS FLOAT)
        / NULLIF(produced_quantity, 0)
        * 100.0
        AS DECIMAL(19, 6)
    ) AS quality_pct,

    CAST(
        CAST(ideal_production_minutes AS FLOAT)
        / NULLIF(planned_minutes, 0)
        *
        CAST(accepted_quantity AS FLOAT)
        / NULLIF(produced_quantity, 0)
        * 100.0
        AS DECIMAL(19, 6)
    ) AS enterprise_oee_pct

FROM SourceMetrics;
GO


-- =============================================
-- R02: Factory OEE cross-layer reconciliation
-- =============================================

WITH FunctionMetrics AS
(
    SELECT
        factory_id,

        SUM(planned_minutes)
            AS planned_minutes,

        SUM(ideal_production_minutes)
            AS ideal_production_minutes,

        SUM(produced_quantity)
            AS produced_quantity,

        SUM(accepted_quantity)
            AS accepted_quantity

    FROM reporting.fn_production_performance(
        '20230101',
        '20251231',
        NULL,
        NULL
    )

    GROUP BY factory_id
),

FunctionOEE AS
(
    SELECT
        factory_id,

        CAST(
            CAST(ideal_production_minutes AS FLOAT)
            / NULLIF(planned_minutes, 0)
            *
            CAST(accepted_quantity AS FLOAT)
            / NULLIF(produced_quantity, 0)
            * 100.0
            AS DECIMAL(19, 6)
        ) AS oee_pct

    FROM FunctionMetrics
)

SELECT
    v.factory_id,
    v.factory_name,

    v.oee_pct AS reporting_view_oee_pct,

    f.oee_pct AS function_oee_pct,

    ABS(v.oee_pct - f.oee_pct)
        AS absolute_difference,

    CASE
        WHEN ABS(v.oee_pct - f.oee_pct) <= 0.01
        THEN 'PASS'
        ELSE 'FAIL'
    END AS reconciliation_status

FROM reporting.vw_factory_performance AS v

INNER JOIN FunctionOEE AS f
    ON v.factory_id = f.factory_id

ORDER BY v.factory_id;
GO


-- =============================================
-- R03: Operational and audit table counts
-- =============================================

SELECT
    CASE
        WHEN s.name = 'audit'
        THEN 'Audit'
        ELSE 'Operational'
    END AS table_category,

    COUNT(*) AS table_count

FROM sys.tables AS t

INNER JOIN sys.schemas AS s
    ON t.schema_id = s.schema_id

WHERE t.is_ms_shipped = 0

  AND s.name IN (
      'master',
      'procurement',
      'inventory',
      'production',
      'quality',
      'sales',
      'logistics',
      'finance',
      'audit'
  )

GROUP BY
    CASE
        WHEN s.name = 'audit'
        THEN 'Audit'
        ELSE 'Operational'
    END;
GO