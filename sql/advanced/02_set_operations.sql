USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- Q12: Customers active in 2024 or 2025
-- Technique: UNION
-- =============================================

WITH ActiveCustomers AS (

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2024-01-01'
      AND order_date < '2025-01-01'

    UNION

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2025-01-01'
      AND order_date < '2026-01-01'

)

SELECT
    c.customer_id,
    c.customer_name,
    c.country,
    c.customer_segment

FROM ActiveCustomers AS ac

INNER JOIN master.customers AS c
    ON ac.customer_id = c.customer_id

ORDER BY c.customer_id;
GO


-- =============================================
-- Q13: Consolidated operational event timeline
-- Technique: UNION ALL
-- =============================================

WITH OperationalEvents AS (

    SELECT
        order_date AS event_date,
        'Purchase Order' AS event_type,
        po_id AS reference_id,
        'Procurement' AS business_domain

    FROM procurement.purchase_orders

    UNION ALL

    SELECT
        production_date,
        'Production Order',
        production_order_id,
        'Production'

    FROM production.production_orders

    UNION ALL

    SELECT
        order_date,
        'Sales Order',
        so_id,
        'Sales'

    FROM sales.sales_orders

    UNION ALL

    SELECT
        shipment_date,
        'Shipment',
        shipment_id,
        'Logistics'

    FROM logistics.shipments

)

SELECT TOP (100)
    event_date,
    event_type,
    reference_id,
    business_domain

FROM OperationalEvents

ORDER BY
    event_date DESC,
    event_type,
    reference_id;
GO


-- =============================================
-- Q14: Returning customers
-- Technique: INTERSECT
-- =============================================

WITH ReturningCustomers AS (

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2024-01-01'
      AND order_date < '2025-01-01'

    INTERSECT

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2025-01-01'
      AND order_date < '2026-01-01'

)

SELECT
    c.customer_id,
    c.customer_name,
    c.country,
    c.customer_segment

FROM ReturningCustomers AS rc

INNER JOIN master.customers AS c
    ON rc.customer_id = c.customer_id

ORDER BY c.customer_id;
GO


-- =============================================
-- Q15: Customers inactive in 2025
-- Technique: EXCEPT
-- =============================================

WITH InactiveCustomers AS (

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2024-01-01'
      AND order_date < '2025-01-01'

    EXCEPT

    SELECT customer_id

    FROM sales.sales_orders

    WHERE order_date >= '2025-01-01'
      AND order_date < '2026-01-01'

)

SELECT
    c.customer_id,
    c.customer_name,
    c.country,
    c.customer_segment,

    cp.last_order_date,
    cp.sales_orders,
    cp.revenue_lkr

FROM InactiveCustomers AS ic

INNER JOIN master.customers AS c
    ON ic.customer_id = c.customer_id

INNER JOIN reporting.vw_customer_performance AS cp
    ON ic.customer_id = cp.customer_id

ORDER BY cp.revenue_lkr DESC;
GO


-- =============================================
-- Q16: Shared materials across product categories
-- Technique: INTERSECT
-- =============================================

WITH SharedMaterials AS (

    SELECT bom.material_id

    FROM master.bill_of_materials AS bom

    INNER JOIN master.products AS p
        ON bom.product_id = p.product_id

    WHERE p.product_category = 'T-Shirts'
      AND bom.bom_status = 'Active'

    INTERSECT

    SELECT bom.material_id

    FROM master.bill_of_materials AS bom

    INNER JOIN master.products AS p
        ON bom.product_id = p.product_id

    WHERE p.product_category = 'Polo Shirts'
      AND bom.bom_status = 'Active'

)

SELECT
    m.material_id,
    m.material_name,
    m.material_category,
    m.unit_of_measure,
    m.standard_unit_cost_lkr

FROM SharedMaterials AS sm

INNER JOIN master.materials AS m
    ON sm.material_id = m.material_id

ORDER BY
    m.material_category,
    m.material_id;
GO

PRINT 'Advanced set operations completed.';
GO


