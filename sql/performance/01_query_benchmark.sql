USE [IM_ERP];
GO

SET NOCOUNT ON;
SET STATISTICS IO ON;
SET STATISTICS TIME ON;
GO


-- Q01: Supplier purchase order analysis

PRINT 'Q01 - Supplier Purchase Orders';

SELECT
    supplier_id,
    COUNT(*) AS purchase_orders,
    SUM(order_amount_lkr) AS procurement_value_lkr
FROM procurement.purchase_orders
WHERE supplier_id = 'SUP001'
  AND order_date >= '2025-01-01'
  AND order_date < '2026-01-01'
GROUP BY supplier_id;
GO


-- Q02: Warehouse inventory movement analysis

PRINT 'Q02 - Warehouse Inventory Movements';

SELECT
    movement_date,
    movement_type,
    SUM(quantity) AS movement_quantity,
    SUM(movement_value_lkr) AS movement_value_lkr
FROM inventory.inventory_movements
WHERE warehouse_id = 'WH001'
  AND movement_date >= '2025-12-01'
  AND movement_date < '2026-01-01'
GROUP BY
    movement_date,
    movement_type
ORDER BY
    movement_date,
    movement_type;
GO


-- Q03: Factory production performance

PRINT 'Q03 - Factory Production Performance';

SELECT
    factory_id,
    SUM(planned_quantity) AS planned_quantity,
    SUM(produced_quantity) AS produced_quantity,
    SUM(accepted_quantity) AS accepted_quantity,
    SUM(rejected_quantity) AS rejected_quantity,
    SUM(total_production_cost_lkr) AS production_cost_lkr
FROM production.production_orders
WHERE factory_id = 'FAC001'
  AND production_date >= '2025-01-01'
  AND production_date < '2026-01-01'
GROUP BY factory_id;
GO


-- Q04: Customer revenue and profitability

PRINT 'Q04 - Customer Revenue and Profitability';

SELECT
    customer_id,
    COUNT(*) AS invoice_count,
    SUM(revenue_lkr) AS revenue_lkr,
    SUM(cogs_lkr) AS cogs_lkr,
    SUM(gross_profit_lkr) AS gross_profit_lkr
FROM sales.sales_invoices
WHERE customer_id = 'CUS001'
  AND invoice_date >= '2025-01-01'
  AND invoice_date < '2026-01-01'
GROUP BY customer_id;
GO


-- Q05: Shipment performance

PRINT 'Q05 - Shipment Performance';

SELECT
    transport_mode,
    COUNT(*) AS shipment_count,
    SUM(freight_cost_lkr) AS freight_cost_lkr,
    SUM(
        CASE
            WHEN actual_arrival_date IS NOT NULL
            THEN 1
            ELSE 0
        END
    ) AS completed_shipments,
    SUM(
        CASE
            WHEN actual_arrival_date <= expected_arrival_date
            THEN 1
            ELSE 0
        END
    ) AS on_time_shipments
FROM logistics.shipments
WHERE transport_mode = 'Air'
  AND shipment_date >= '2025-01-01'
  AND shipment_date < '2026-01-01'
GROUP BY transport_mode;
GO


-- Q06: Product demand analysis

PRINT 'Q06 - Product Demand Analysis';

SELECT
    soi.product_id,
    COUNT(*) AS order_lines,
    SUM(soi.ordered_quantity) AS ordered_quantity,
    SUM(soi.dispatched_quantity) AS dispatched_quantity,
    SUM(soi.outstanding_quantity) AS outstanding_quantity,
    SUM(soi.line_amount_lkr) AS order_value_lkr
FROM sales.sales_order_items AS soi
INNER JOIN sales.sales_orders AS so
    ON soi.so_id = so.so_id
WHERE soi.product_id = (
    SELECT MIN(product_id)
    FROM master.products
)
  AND so.order_date >= '2025-01-01'
  AND so.order_date < '2026-01-01'
GROUP BY soi.product_id;
GO


SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
GO