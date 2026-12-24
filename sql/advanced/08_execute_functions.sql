USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- D01: Safe percentage calculations
-- =============================================

SELECT

    reporting.fn_safe_percentage(850, 1000)
        AS normal_percentage,

    reporting.fn_safe_percentage(0, 1000)
        AS zero_percentage,

    reporting.fn_safe_percentage(100, 0)
        AS undefined_percentage,

    reporting.fn_safe_percentage(-50, 1000)
        AS negative_percentage,

    reporting.fn_safe_percentage(NULL, 1000)
        AS missing_percentage;
GO

-- =============================================
-- D02: Inventory reorder scenarios
-- =============================================

SELECT

    reporting.fn_reorder_quantity(
        500, 600, 1200, 250
    ) AS replenishment_required,

    reporting.fn_reorder_quantity(
        800, 600, 1200, 250
    ) AS no_replenishment,

    reporting.fn_reorder_quantity(
        550, 600, 700, 250
    ) AS minimum_order_applied,

    reporting.fn_reorder_quantity(
        500, 600, 400, 250
    ) AS invalid_policy;
GO

-- =============================================
-- D03: Inventory recommendation reconciliation
-- =============================================

SELECT
    COUNT(*) AS inventory_positions,

    SUM(
        CASE
            WHEN reporting.fn_reorder_quantity(
                inventory_position,
                reorder_point,
                target_stock,
                minimum_order_quantity
            ) = recommended_order_quantity

            THEN 0
            ELSE 1
        END
    ) AS mismatched_recommendations

FROM reporting.vw_inventory_replenishment;
GO

-- =============================================
-- D04: Delivery performance classification
-- =============================================

SELECT
    reporting.fn_delivery_status(
        '20251220', '20251218', '20251231'
    ) AS early_delivery,

    reporting.fn_delivery_status(
        '20251220', '20251220', '20251231'
    ) AS exact_delivery,

    reporting.fn_delivery_status(
        '20251220', '20251224', '20251231'
    ) AS late_delivery,

    reporting.fn_delivery_status(
        '20251220', NULL, '20251231'
    ) AS overdue_delivery,

    reporting.fn_delivery_status(
        '20260105', NULL, '20251231'
    ) AS pending_delivery;
GO

-- =============================================
-- D05: Actual inbound delivery classification
-- =============================================

SELECT
    reporting.fn_delivery_status(
        expected_delivery_date,
        actual_delivery_date,
        '20251231'
    ) AS delivery_classification,

    COUNT_BIG(*) AS delivery_count

FROM procurement.inbound_deliveries

GROUP BY
    reporting.fn_delivery_status(
        expected_delivery_date,
        actual_delivery_date,
        '20251231'
    );
GO

-- =============================================
-- D06: Procurement performance in 2025
-- =============================================

SELECT *

FROM reporting.fn_procurement_performance(
    '20250101',
    '20251231',
    NULL
)

ORDER BY procurement_value_lkr DESC;
GO

-- =============================================
-- D07: High-spend suppliers below delivery target
-- =============================================

SELECT TOP (10)
    supplier_id,
    supplier_name,
    procurement_value_lkr,
    on_time_delivery_pct

FROM reporting.fn_procurement_performance(
    '20230101',
    '20251231',
    NULL
)

WHERE on_time_delivery_pct < 85

ORDER BY
    procurement_value_lkr DESC,
    supplier_id;
GO

-- =============================================
-- D08: Join a TVF to master data
-- =============================================

SELECT
    p.supplier_id,
    p.supplier_name,
    s.supplier_type,
    s.payment_terms_days,
    p.procurement_value_lkr,
    p.on_time_delivery_pct

FROM reporting.fn_procurement_performance(
    '20250101',
    '20251231',
    NULL
) AS p

INNER JOIN master.suppliers AS s
    ON p.supplier_id = s.supplier_id

ORDER BY p.procurement_value_lkr DESC;
GO

-- =============================================
-- D09: Factory-specific production analytics
-- =============================================

SELECT *

FROM reporting.fn_production_performance(
    '20250101',
    '20251231',
    'FAC001',
    NULL
)

ORDER BY oee_pct DESC;
GO

-- =============================================
-- D10: Production line ranking using a TVF
-- =============================================

SELECT
    factory_name,
    line_id,
    line_name,
    oee_pct,

    RANK() OVER (
        PARTITION BY factory_id
        ORDER BY oee_pct DESC
    ) AS factory_rank

FROM reporting.fn_production_performance(
    '20230101',
    '20251231',
    NULL,
    NULL
)

ORDER BY factory_name, factory_rank;
GO

-- =============================================
-- D11: Factory performance using TVF results
-- =============================================

SELECT
    factory_id,
    factory_name,

    SUM(production_orders)
        AS production_orders,

    SUM(accepted_quantity)
        AS accepted_quantity,

    reporting.fn_safe_percentage(
        SUM(productive_ideal_minutes),
        SUM(planned_minutes)
    ) AS factory_oee_pct,

    SUM(total_production_cost_lkr)
        AS total_production_cost_lkr

FROM reporting.fn_production_performance(
    '20230101',
    '20251231',
    NULL,
    NULL
)

GROUP BY factory_id, factory_name

ORDER BY factory_oee_pct DESC;
GO

-- =============================================
-- D12: CROSS APPLY with a parameterized TVF
-- =============================================

SELECT
    f.factory_name,
    p.line_id,
    p.line_name,
    p.accepted_quantity,
    p.oee_pct

FROM master.factories AS f

CROSS APPLY reporting.fn_production_performance(
    '20250101',
    '20251231',
    f.factory_id,
    NULL
) AS p

ORDER BY
    f.factory_name,
    p.oee_pct DESC;
GO

PRINT 'All 12 function demonstrations completed.';
GO