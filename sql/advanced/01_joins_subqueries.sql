USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- Q01: Alternative supplier price comparison
-- Technique: Self-join
-- =============================================

SELECT
    preferred.material_id,
    m.material_name,
    m.unit_of_measure,

    preferred.supplier_id AS preferred_supplier_id,
    ps.supplier_name AS preferred_supplier_name,

    alternative.supplier_id AS alternative_supplier_id,
    als.supplier_name AS alternative_supplier_name,

    preferred.unit_price_lkr AS preferred_unit_price_lkr,
    alternative.unit_price_lkr AS alternative_unit_price_lkr,

    preferred.lead_time_days AS preferred_lead_time_days,
    alternative.lead_time_days AS alternative_lead_time_days,

    ps.delivery_reliability AS preferred_reliability,
    als.delivery_reliability AS alternative_reliability,

    preferred.unit_price_lkr
        - alternative.unit_price_lkr
        AS potential_saving_per_unit_lkr,

    CAST(
        (
            preferred.unit_price_lkr
            - alternative.unit_price_lkr
        ) * 100.0
        / NULLIF(preferred.unit_price_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS potential_saving_pct

FROM master.supplier_materials AS preferred

INNER JOIN master.supplier_materials AS alternative
    ON preferred.material_id = alternative.material_id
   AND preferred.supplier_id <> alternative.supplier_id

INNER JOIN master.materials AS m
    ON preferred.material_id = m.material_id

INNER JOIN master.suppliers AS ps
    ON preferred.supplier_id = ps.supplier_id

INNER JOIN master.suppliers AS als
    ON alternative.supplier_id = als.supplier_id

WHERE preferred.is_preferred_supplier = 1
  AND alternative.is_preferred_supplier = 0
  AND preferred.supplier_material_status = 'Active'
  AND alternative.supplier_material_status = 'Active'
  AND ps.supplier_status = 'Active'
  AND als.supplier_status = 'Active'
  AND alternative.unit_price_lkr < preferred.unit_price_lkr

ORDER BY
    potential_saving_pct DESC,
    preferred.material_id,
    alternative.supplier_id;
GO


-- =============================================
-- Q02: Single-source material risk
-- Technique: Anti-join using NOT EXISTS
-- =============================================

SELECT
    sm.material_id,
    m.material_name,
    m.material_category,

    sm.supplier_id AS preferred_supplier_id,
    s.supplier_name,

    sm.lead_time_days,
    sm.minimum_order_quantity,
    sm.unit_price_lkr

FROM master.supplier_materials AS sm

INNER JOIN master.materials AS m
    ON sm.material_id = m.material_id

INNER JOIN master.suppliers AS s
    ON sm.supplier_id = s.supplier_id

WHERE sm.is_preferred_supplier = 1
  AND sm.supplier_material_status = 'Active'
  AND s.supplier_status = 'Active'

  AND NOT EXISTS (

        SELECT 1

        FROM master.supplier_materials AS alternative

        INNER JOIN master.suppliers AS als
            ON alternative.supplier_id = als.supplier_id

        WHERE alternative.material_id = sm.material_id
          AND alternative.supplier_id <> sm.supplier_id
          AND alternative.supplier_material_status = 'Active'
          AND als.supplier_status = 'Active'

  )

ORDER BY sm.material_id;
GO


-- =============================================
-- Q03: Supplier pricing above peer average
-- Technique: Correlated subquery
-- =============================================

WITH SupplierPriceComparison AS (

    SELECT
        sm.material_id,
        sm.supplier_id,
        sm.unit_price_lkr,

        (
            SELECT AVG(peer.unit_price_lkr)

            FROM master.supplier_materials AS peer

            INNER JOIN master.suppliers AS ps
                ON peer.supplier_id = ps.supplier_id

            WHERE peer.material_id = sm.material_id
              AND peer.supplier_id <> sm.supplier_id
              AND peer.supplier_material_status = 'Active'
              AND ps.supplier_status = 'Active'

        ) AS peer_average_price_lkr

    FROM master.supplier_materials AS sm

    INNER JOIN master.suppliers AS s
        ON sm.supplier_id = s.supplier_id

    WHERE sm.supplier_material_status = 'Active'
      AND s.supplier_status = 'Active'

)

SELECT
    sp.material_id,
    m.material_name,

    sp.supplier_id,
    s.supplier_name,

    sp.unit_price_lkr,
    sp.peer_average_price_lkr,

    sp.unit_price_lkr
        - sp.peer_average_price_lkr
        AS price_difference_lkr,

    CAST(
        (
            sp.unit_price_lkr
            - sp.peer_average_price_lkr
        ) * 100.0
        / NULLIF(sp.peer_average_price_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS price_premium_pct

FROM SupplierPriceComparison AS sp

INNER JOIN master.materials AS m
    ON sp.material_id = m.material_id

INNER JOIN master.suppliers AS s
    ON sp.supplier_id = s.supplier_id

WHERE sp.unit_price_lkr > sp.peer_average_price_lkr

ORDER BY price_premium_pct DESC;
GO


-- =============================================
-- Q04: Above-average purchase order values
-- Technique: Non-correlated subquery
-- =============================================

SELECT
    po.po_id,
    po.order_date,
    po.supplier_id,
    s.supplier_name,

    po.order_amount_lkr,
    po.currency,
    po.po_status

FROM procurement.purchase_orders AS po

INNER JOIN master.suppliers AS s
    ON po.supplier_id = s.supplier_id

WHERE po.order_date >= '2025-01-01'
  AND po.order_date < '2026-01-01'

  AND po.order_amount_lkr > (

        SELECT AVG(order_amount_lkr)

        FROM procurement.purchase_orders

        WHERE order_date >= '2025-01-01'
          AND order_date < '2026-01-01'

  )

ORDER BY po.order_amount_lkr DESC;
GO


-- =============================================
-- Q05: Materials without annual consumption
-- Technique: NOT EXISTS
-- =============================================

SELECT
    m.material_id,
    m.material_name,
    m.material_category,
    m.unit_of_measure,
    m.standard_unit_cost_lkr

FROM master.materials AS m

WHERE m.material_status = 'Active'

  AND NOT EXISTS (

        SELECT 1

        FROM production.material_consumption AS mc

        WHERE mc.material_id = m.material_id
          AND mc.consumption_date >= '2025-01-01'
          AND mc.consumption_date < '2026-01-01'

  )

ORDER BY
    m.material_category,
    m.material_id;
GO


-- =============================================
-- Q06: Export customers with invoiced sales
-- Technique: Semi-join using EXISTS
-- =============================================

SELECT
    c.customer_id,
    c.customer_name,
    c.country,
    c.customer_segment,
    c.currency

FROM master.customers AS c

WHERE c.market_type = 'Export'

  AND EXISTS (

        SELECT 1

        FROM sales.sales_invoices AS si

        WHERE si.customer_id = c.customer_id
          AND si.invoice_date >= '2025-01-01'
          AND si.invoice_date < '2026-01-01'

  )

ORDER BY
    c.country,
    c.customer_id;
GO


-- =============================================
-- Q07: Above-average production unit costs
-- Technique: Derived table
-- =============================================

SELECT
    po.production_order_id,
    po.production_date,

    po.factory_id,
    f.factory_name,

    po.product_id,
    p.product_name,

    po.accepted_quantity,
    po.actual_unit_cost_lkr,

    averages.average_unit_cost_lkr,

    po.actual_unit_cost_lkr
        - averages.average_unit_cost_lkr
        AS unit_cost_variance_lkr,

    CAST(
        (
            po.actual_unit_cost_lkr
            - averages.average_unit_cost_lkr
        ) * 100.0
        / NULLIF(averages.average_unit_cost_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS unit_cost_variance_pct

FROM production.production_orders AS po

INNER JOIN (

    SELECT
        product_id,

        AVG(actual_unit_cost_lkr)
            AS average_unit_cost_lkr

    FROM production.production_orders

    WHERE accepted_quantity > 0
      AND actual_unit_cost_lkr IS NOT NULL

    GROUP BY product_id

) AS averages

    ON po.product_id = averages.product_id

INNER JOIN master.products AS p
    ON po.product_id = p.product_id

INNER JOIN master.factories AS f
    ON po.factory_id = f.factory_id

WHERE po.accepted_quantity > 0
  AND po.actual_unit_cost_lkr
      > averages.average_unit_cost_lkr

ORDER BY unit_cost_variance_pct DESC;
GO


-- =============================================
-- Q08: Highest-value customer order
-- Technique: CROSS APPLY
-- =============================================

SELECT
    c.customer_id,
    c.customer_name,
    c.country,
    c.customer_segment,

    highest_order.so_id,
    highest_order.order_date,
    highest_order.order_amount_lkr,
    highest_order.sales_status

FROM master.customers AS c

CROSS APPLY (

    SELECT TOP (1)
        so.so_id,
        so.order_date,
        so.order_amount_lkr,
        so.sales_status

    FROM sales.sales_orders AS so

    WHERE so.customer_id = c.customer_id

    ORDER BY
        so.order_amount_lkr DESC,
        so.order_date DESC,
        so.so_id DESC

) AS highest_order

ORDER BY highest_order.order_amount_lkr DESC;
GO


-- =============================================
-- Q09: Latest warehouse-item movement
-- Technique: OUTER APPLY
-- =============================================

SELECT
    pos.warehouse_id,
    pos.warehouse_name,
    pos.item_type,
    pos.item_id,
    pos.item_name,

    pos.stock_quantity,
    pos.inventory_value_lkr,

    latest.movement_id,
    latest.movement_date,
    latest.movement_type,
    latest.direction,
    latest.quantity AS movement_quantity,
    latest.closing_quantity,

    DATEDIFF(
        DAY,
        latest.movement_date,
        pos.snapshot_date
    ) AS days_since_last_movement

FROM reporting.vw_inventory_position AS pos

OUTER APPLY (

    SELECT TOP (1)
        im.movement_id,
        im.movement_date,
        im.movement_type,
        im.direction,
        im.quantity,
        im.closing_quantity

    FROM inventory.inventory_movements AS im

    WHERE im.warehouse_id = pos.warehouse_id
      AND im.item_type = pos.item_type
      AND im.item_id = pos.item_id
      AND im.movement_date <= pos.snapshot_date

    ORDER BY
        im.movement_date DESC,
        im.movement_id DESC

) AS latest

ORDER BY
    pos.warehouse_id,
    pos.item_type,
    pos.item_id;
GO


-- =============================================
-- Q10: Latest shipment per sales order
-- Technique: OUTER APPLY
-- =============================================

SELECT
    so.so_id,
    so.customer_id,
    so.order_date,
    so.requested_delivery_date,
    so.sales_status,

    latest.obd_id,
    latest.shipment_id,
    latest.shipment_date,
    latest.transport_mode,
    latest.actual_arrival_date,
    latest.shipment_status,

    CASE
        WHEN latest.shipment_id IS NULL
            THEN 'No Shipment'

        WHEN latest.actual_arrival_date IS NULL
            THEN 'In Transit'

        ELSE 'Delivered'
    END AS latest_shipment_state

FROM sales.sales_orders AS so

OUTER APPLY (

    SELECT TOP (1)
        obd.obd_id,
        sh.shipment_id,
        sh.shipment_date,
        sh.transport_mode,
        sh.actual_arrival_date,
        sh.shipment_status

    FROM logistics.outbound_deliveries AS obd

    INNER JOIN logistics.shipments AS sh
        ON obd.obd_id = sh.obd_id

    WHERE obd.so_id = so.so_id

    ORDER BY
        sh.shipment_date DESC,
        sh.shipment_id DESC

) AS latest

ORDER BY
    so.order_date DESC,
    so.so_id;
GO


-- =============================================
-- Q11: Sales orders without outbound deliveries
-- Technique: Anti-join
-- =============================================

SELECT
    so.so_id,
    so.customer_id,
    c.customer_name,

    so.order_date,
    so.requested_delivery_date,

    so.order_amount_lkr,
    so.sales_status,

    CASE
        WHEN so.requested_delivery_date < '2025-12-31'
            THEN 'Overdue'

        ELSE 'Not Yet Overdue'
    END AS fulfillment_risk

FROM sales.sales_orders AS so

INNER JOIN master.customers AS c
    ON so.customer_id = c.customer_id

WHERE NOT EXISTS (

    SELECT 1

    FROM logistics.outbound_deliveries AS obd

    WHERE obd.so_id = so.so_id

)

ORDER BY
    so.requested_delivery_date,
    so.order_amount_lkr DESC;
GO

PRINT 'Advanced joins and subqueries completed.';
GO


