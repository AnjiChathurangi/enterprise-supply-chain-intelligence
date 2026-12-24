SET NOCOUNT ON;

WITH Procurement AS (

    SELECT
        COUNT(DISTINCT po_id) AS purchase_orders,

        SUM(line_amount_lkr)
            AS procurement_value_lkr

    FROM reporting.vw_purchase_order_details

),

Inventory AS (

    SELECT
        SUM(inventory_value_lkr)
            AS inventory_value_lkr

    FROM reporting.vw_inventory_position

),

Production AS (

    SELECT
        SUM(planned_quantity) AS planned_quantity,
        SUM(produced_quantity) AS produced_quantity,
        SUM(accepted_quantity) AS accepted_quantity,
        SUM(rejected_quantity) AS rejected_quantity,

        SUM(planned_minutes) AS planned_minutes,
        SUM(operating_minutes) AS operating_minutes,

        SUM(ideal_production_minutes)
            AS ideal_production_minutes

    FROM reporting.vw_factory_performance

),

Sales AS (

    SELECT
        COUNT_BIG(*) AS sales_orders,
        SUM(ordered_quantity) AS ordered_quantity,
        SUM(dispatched_quantity) AS dispatched_quantity,
        SUM(delivered_quantity) AS delivered_quantity,
        SUM(outstanding_quantity) AS outstanding_quantity,

        SUM(otif_eligible) AS otif_eligible_orders,

        SUM(
            CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
        ) AS otif_passed_orders

    FROM reporting.vw_order_fulfillment

),

Logistics AS (

    SELECT
        SUM(shipments) AS shipments,

        SUM(completed_shipments)
            AS completed_shipments,

        SUM(on_time_shipments)
            AS on_time_shipments

    FROM reporting.vw_shipment_performance

),

Finance AS (

    SELECT
        SUM(revenue_lkr) AS revenue_lkr,
        SUM(cogs_lkr) AS cogs_lkr,
        SUM(gross_profit_lkr) AS gross_profit_lkr,
        SUM(operating_profit_lkr) AS operating_profit_lkr,
        SUM(budget_lkr) AS budget_lkr,
        SUM(budget_variance_lkr) AS budget_variance_lkr

    FROM reporting.vw_monthly_financials

)

SELECT
    CAST('2025-12-31' AS DATE) AS reporting_cutoff,

    p.purchase_orders,
    p.procurement_value_lkr,

    i.inventory_value_lkr,

    pr.planned_quantity,
    pr.produced_quantity,
    pr.accepted_quantity,
    pr.rejected_quantity,

    CAST(
        pr.produced_quantity * 100.0
        / NULLIF(pr.planned_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS plan_attainment_pct,

    CAST(
        pr.ideal_production_minutes * 100.0
        / NULLIF(pr.planned_minutes, 0)
        * pr.accepted_quantity
        / NULLIF(pr.produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS oee_pct,

    CAST(
        pr.rejected_quantity * 100.0
        / NULLIF(pr.produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS rejection_rate_pct,

    s.sales_orders,
    s.ordered_quantity,
    s.dispatched_quantity,
    s.delivered_quantity,
    s.outstanding_quantity,

    CAST(
        s.dispatched_quantity * 100.0
        / NULLIF(s.ordered_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS dispatch_rate_pct,

    CAST(
        s.otif_passed_orders * 100.0
        / NULLIF(s.otif_eligible_orders, 0)
        AS DECIMAL(12, 4)
    ) AS otif_pct,

    l.shipments,

    CAST(
        l.on_time_shipments * 100.0
        / NULLIF(l.completed_shipments, 0)
        AS DECIMAL(12, 4)
    ) AS shipment_on_time_pct,

    f.revenue_lkr,
    f.cogs_lkr,
    f.gross_profit_lkr,
    f.operating_profit_lkr,

    CAST(
        f.gross_profit_lkr * 100.0
        / NULLIF(f.revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS gross_margin_pct,

    CAST(
        f.operating_profit_lkr * 100.0
        / NULLIF(f.revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS operating_margin_pct,

    f.budget_lkr,
    f.budget_variance_lkr,

    CAST(
        f.budget_variance_lkr * 100.0
        / NULLIF(f.budget_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS budget_variance_pct

FROM Procurement AS p
CROSS JOIN Inventory AS i
CROSS JOIN Production AS pr
CROSS JOIN Sales AS s
CROSS JOIN Logistics AS l
CROSS JOIN Finance AS f;