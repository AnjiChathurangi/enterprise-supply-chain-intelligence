USE [IM_ERP];
GO

-- 01. Supplier performance

SELECT
    supplier_name,
    purchase_orders,
    procurement_value_lkr,
    on_time_delivery_pct,
    rejection_rate_pct,
    performance_classification

FROM reporting.vw_supplier_performance

ORDER BY procurement_value_lkr DESC;


-- 02. Highest-value overdue purchase orders

SELECT TOP (10)
    po_id,
    supplier_name,
    material_name,
    outstanding_quantity,
    unit_of_measure,
    outstanding_value_lkr,
    overdue_days

FROM reporting.vw_open_purchase_orders

WHERE delivery_risk = 'Overdue'

ORDER BY outstanding_value_lkr DESC;


-- 03. Inventory valuation

SELECT
    warehouse_name,
    item_type,
    COUNT_BIG(*) AS item_positions,
    SUM(inventory_value_lkr) AS inventory_value_lkr

FROM reporting.vw_inventory_position

GROUP BY
    warehouse_name,
    item_type

ORDER BY inventory_value_lkr DESC;


-- 04. Material replenishment recommendations

SELECT
    warehouse_name,
    material_name,
    on_hand_quantity,
    open_purchase_quantity,
    inventory_position,
    reorder_point,
    recommended_order_quantity,
    unit_of_measure,
    inventory_status

FROM reporting.vw_inventory_replenishment

WHERE recommended_order_quantity > 0

ORDER BY
    warehouse_name,
    material_name;


-- 05. Factory production performance

SELECT
    factory_name,
    production_orders,
    planned_quantity,
    accepted_quantity,
    plan_attainment_pct,
    availability_pct,
    performance_pct,
    quality_pct,
    oee_pct,
    rejection_rate_pct,
    cost_per_good_unit_lkr

FROM reporting.vw_factory_performance

ORDER BY oee_pct DESC;


-- 06. Finished-product defect Pareto

SELECT
    defect_rank,
    defect_category,
    defect_quantity,
    defect_share_pct,
    cumulative_defect_pct

FROM reporting.vw_defect_pareto

WHERE inspection_type = 'Finished Product'

ORDER BY
    unit_of_measure,
    defect_rank;


-- 07. Top 10 customers by revenue

SELECT TOP (10)
    customer_name,
    country,
    sales_orders,
    revenue_lkr,
    gross_profit_lkr,
    gross_margin_pct

FROM reporting.vw_customer_performance

ORDER BY revenue_lkr DESC;


-- 08. Product demand and fulfillment

SELECT TOP (10)
    product_name,
    ordered_quantity,
    accepted_production_quantity,
    outstanding_quantity,
    production_demand_coverage_pct,
    dispatch_rate_pct

FROM reporting.vw_product_demand

ORDER BY outstanding_quantity DESC;


-- 09. Overall order fulfillment

SELECT
    COUNT_BIG(*) AS total_orders,

    SUM(otif_eligible) AS eligible_orders,

    SUM(
        CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
    ) AS otif_passed_orders,

    SUM(
        CASE WHEN otif_pass = 0 THEN 1 ELSE 0 END
    ) AS otif_failed_orders,

    SUM(
        CASE WHEN otif_eligible = 0 THEN 1 ELSE 0 END
    ) AS not_yet_due_orders,

    CAST(
        SUM(
            CASE WHEN otif_pass = 1 THEN 1 ELSE 0 END
        ) * 100.0
        / NULLIF(SUM(otif_eligible), 0)
        AS DECIMAL(12, 4)
    ) AS otif_pct

FROM reporting.vw_order_fulfillment;


-- 10. Shipment performance

SELECT *
FROM reporting.vw_shipment_performance
ORDER BY freight_cost_lkr DESC;


-- 11. Department budget performance

SELECT
    department,

    SUM(budget_amount_lkr) AS budget_lkr,
    SUM(actual_expense_lkr) AS actual_expense_lkr,
    SUM(budget_variance_lkr) AS variance_lkr,

    CAST(
        SUM(budget_variance_lkr) * 100.0
        / NULLIF(SUM(budget_amount_lkr), 0)
        AS DECIMAL(12, 4)
    ) AS variance_pct

FROM reporting.vw_budget_variance

GROUP BY department

ORDER BY variance_lkr DESC;


-- 12. Annual financial performance

SELECT
    fiscal_year,

    SUM(revenue_lkr) AS revenue_lkr,
    SUM(cogs_lkr) AS cogs_lkr,
    SUM(gross_profit_lkr) AS gross_profit_lkr,
    SUM(operating_profit_lkr) AS operating_profit_lkr,

    CAST(
        SUM(operating_profit_lkr) * 100.0
        / NULLIF(SUM(revenue_lkr), 0)
        AS DECIMAL(12, 4)
    ) AS operating_margin_pct

FROM reporting.vw_monthly_financials

GROUP BY fiscal_year

ORDER BY fiscal_year;
GO