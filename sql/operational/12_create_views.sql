USE [IM_ERP];
GO

-- =============================================
-- 01. PURCHASE ORDER DETAILS
-- Grain: One row per purchase order item
-- =============================================

CREATE OR ALTER VIEW reporting.vw_purchase_order_details
AS

SELECT
    po.po_id,
    poi.po_item_id,
    poi.pr_id,
    po.order_date,
    po.expected_delivery_date,

    po.supplier_id,
    s.supplier_name,
    s.supplier_type,
    s.country AS supplier_country,

    po.warehouse_id,
    w.warehouse_name,
    w.factory_id,

    poi.material_id,
    m.material_name,
    m.material_category,

    poi.ordered_quantity,
    poi.received_quantity,
    poi.accepted_quantity,
    poi.rejected_quantity,
    poi.outstanding_quantity,
    poi.unit_of_measure,

    po.currency,
    po.exchange_rate,
    poi.unit_price,
    poi.unit_price_lkr,
    poi.line_amount,
    poi.line_amount_lkr,

    CAST(
        poi.received_quantity * 100.0
        / NULLIF(poi.ordered_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS receipt_completion_pct,

    CAST(
        poi.rejected_quantity * 100.0
        / NULLIF(poi.received_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS rejection_rate_pct,

    po.po_status,
    poi.item_status

FROM procurement.purchase_order_items AS poi

INNER JOIN procurement.purchase_orders AS po
    ON poi.po_id = po.po_id

INNER JOIN master.suppliers AS s
    ON po.supplier_id = s.supplier_id

INNER JOIN master.materials AS m
    ON poi.material_id = m.material_id

INNER JOIN master.warehouses AS w
    ON po.warehouse_id = w.warehouse_id;
GO


-- =============================================
-- 02. SUPPLIER PERFORMANCE
-- Grain: One row per supplier
-- =============================================

CREATE OR ALTER VIEW reporting.vw_supplier_performance
AS

WITH PurchaseTotals AS (

    SELECT
        supplier_id,
        COUNT(DISTINCT po_id) AS purchase_orders,
        SUM(line_amount_lkr) AS procurement_value_lkr,
        SUM(ordered_quantity) AS ordered_quantity,
        SUM(received_quantity) AS received_quantity,
        SUM(accepted_quantity) AS accepted_quantity,
        SUM(rejected_quantity) AS rejected_quantity,
        SUM(outstanding_quantity) AS outstanding_quantity

    FROM reporting.vw_purchase_order_details

    GROUP BY supplier_id

),

DeliveryTotals AS (

    SELECT
        supplier_id,

        COUNT_BIG(*) AS inbound_deliveries,

        SUM(
            CASE
                WHEN actual_delivery_date IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS completed_deliveries,

        SUM(
            CASE
                WHEN actual_delivery_date <= expected_delivery_date
                THEN 1 ELSE 0
            END
        ) AS on_time_deliveries,

        AVG(
            CAST(
                DATEDIFF(
                    DAY,
                    dispatch_date,
                    actual_delivery_date
                ) AS DECIMAL(12, 4)
            )
        ) AS average_transit_days

    FROM procurement.inbound_deliveries

    GROUP BY supplier_id

),

SupplierMetrics AS (

    SELECT
        s.supplier_id,
        s.supplier_name,
        s.supplier_type,
        s.country,
        s.supplier_rating,

        COALESCE(p.purchase_orders, 0)
            AS purchase_orders,

        COALESCE(p.procurement_value_lkr, 0)
            AS procurement_value_lkr,

        COALESCE(p.ordered_quantity, 0)
            AS ordered_quantity,

        COALESCE(p.received_quantity, 0)
            AS received_quantity,

        COALESCE(p.accepted_quantity, 0)
            AS accepted_quantity,

        COALESCE(p.rejected_quantity, 0)
            AS rejected_quantity,

        COALESCE(p.outstanding_quantity, 0)
            AS outstanding_quantity,

        COALESCE(d.inbound_deliveries, 0)
            AS inbound_deliveries,

        COALESCE(d.completed_deliveries, 0)
            AS completed_deliveries,

        COALESCE(d.on_time_deliveries, 0)
            AS on_time_deliveries,

        CAST(
            d.on_time_deliveries * 100.0
            / NULLIF(d.completed_deliveries, 0)
            AS DECIMAL(12, 4)
        ) AS on_time_delivery_pct,

        CAST(
            p.rejected_quantity * 100.0
            / NULLIF(p.received_quantity, 0)
            AS DECIMAL(12, 4)
        ) AS rejection_rate_pct,

        d.average_transit_days

    FROM master.suppliers AS s

    LEFT JOIN PurchaseTotals AS p
        ON s.supplier_id = p.supplier_id

    LEFT JOIN DeliveryTotals AS d
        ON s.supplier_id = d.supplier_id

)

SELECT
    *,

    CASE
        WHEN on_time_delivery_pct IS NULL
          OR rejection_rate_pct IS NULL
            THEN 'Insufficient Data'

        WHEN on_time_delivery_pct < 85
          OR rejection_rate_pct > 5
            THEN 'Needs Review'

        ELSE 'Acceptable'
    END AS performance_classification

FROM SupplierMetrics;
GO


-- =============================================
-- 03. OPEN PURCHASE ORDERS
-- Grain: One row per outstanding PO item
-- =============================================

CREATE OR ALTER VIEW reporting.vw_open_purchase_orders
AS

SELECT
    po_id,
    po_item_id,
    supplier_id,
    supplier_name,
    warehouse_id,
    material_id,
    material_name,

    order_date,
    expected_delivery_date,

    CAST('2025-12-31' AS DATE) AS as_of_date,

    ordered_quantity,
    received_quantity,
    outstanding_quantity,
    unit_of_measure,

    CAST(
        outstanding_quantity * unit_price_lkr
        AS DECIMAL(19, 2)
    ) AS outstanding_value_lkr,

    CASE
        WHEN expected_delivery_date < '2025-12-31'
        THEN DATEDIFF(
            DAY,
            expected_delivery_date,
            '2025-12-31'
        )
        ELSE 0
    END AS overdue_days,

    CASE
        WHEN expected_delivery_date < '2025-12-31'
            THEN 'Overdue'
        ELSE 'Not Yet Overdue'
    END AS delivery_risk,

    po_status,
    item_status

FROM reporting.vw_purchase_order_details

WHERE outstanding_quantity > 0;
GO

-- =============================================
-- 04. INVENTORY POSITION
-- Grain: One row per warehouse and item
-- =============================================

CREATE OR ALTER VIEW reporting.vw_inventory_position
AS

WITH RankedSnapshots AS (

    SELECT
        *,

        ROW_NUMBER() OVER (
            PARTITION BY
                warehouse_id,
                item_type,
                item_id

            ORDER BY
                snapshot_date DESC,
                snapshot_id DESC
        ) AS snapshot_rank

    FROM inventory.inventory_snapshots

)

SELECT
    rs.snapshot_date,
    rs.warehouse_id,
    w.warehouse_name,
    w.warehouse_type,
    w.factory_id,

    rs.item_type,
    rs.item_id,

    CASE
        WHEN rs.item_type = 'MATERIAL'
            THEN m.material_name
        ELSE p.product_name
    END AS item_name,

    CASE
        WHEN rs.item_type = 'MATERIAL'
            THEN m.material_category
        ELSE p.product_category
    END AS item_category,

    CASE
        WHEN rs.item_type = 'MATERIAL'
            THEN m.unit_of_measure
        ELSE p.unit_of_measure
    END AS unit_of_measure,

    rs.stock_quantity,
    rs.average_unit_cost_lkr,
    rs.inventory_value_lkr,

    CASE
        WHEN rs.stock_quantity = 0
            THEN 'Out of Stock'
        ELSE 'In Stock'
    END AS stock_status

FROM RankedSnapshots AS rs

INNER JOIN master.warehouses AS w
    ON rs.warehouse_id = w.warehouse_id

LEFT JOIN master.materials AS m
    ON rs.item_type = 'MATERIAL'
   AND rs.item_id = m.material_id

LEFT JOIN master.products AS p
    ON rs.item_type = 'PRODUCT'
   AND rs.item_id = p.product_id

WHERE rs.snapshot_rank = 1;
GO


-- =============================================
-- 05. INVENTORY REPLENISHMENT
-- Grain: One row per active material policy
-- =============================================

CREATE OR ALTER VIEW reporting.vw_inventory_replenishment
AS

WITH OpenPurchases AS (

    SELECT
        warehouse_id,
        material_id,
        SUM(outstanding_quantity) AS open_purchase_quantity

    FROM reporting.vw_open_purchase_orders

    GROUP BY
        warehouse_id,
        material_id

),

InventoryPolicy AS (

    SELECT
        ip.policy_id,
        ip.warehouse_id,
        w.warehouse_name,
        ip.material_id,
        m.material_name,
        m.material_category,

        ip.preferred_supplier_id,
        ip.average_daily_demand,
        ip.lead_time_days,
        ip.target_service_level,

        ip.safety_stock,
        ip.reorder_point,
        ip.target_stock,
        ip.minimum_order_quantity,
        ip.unit_of_measure,

        COALESCE(pos.stock_quantity, 0)
            AS on_hand_quantity,

        COALESCE(op.open_purchase_quantity, 0)
            AS open_purchase_quantity,

        COALESCE(pos.stock_quantity, 0)
            + COALESCE(op.open_purchase_quantity, 0)
            AS inventory_position,

        COALESCE(pos.inventory_value_lkr, 0)
            AS inventory_value_lkr

    FROM inventory.inventory_policies AS ip

    INNER JOIN master.warehouses AS w
        ON ip.warehouse_id = w.warehouse_id

    INNER JOIN master.materials AS m
        ON ip.material_id = m.material_id

    LEFT JOIN reporting.vw_inventory_position AS pos
        ON ip.warehouse_id = pos.warehouse_id
       AND ip.material_id = pos.item_id
       AND pos.item_type = 'MATERIAL'

    LEFT JOIN OpenPurchases AS op
        ON ip.warehouse_id = op.warehouse_id
       AND ip.material_id = op.material_id

    WHERE ip.policy_status = 'Active'

)

SELECT
    *,

    CAST(
        on_hand_quantity
        / NULLIF(average_daily_demand, 0)
        AS DECIMAL(19, 4)
    ) AS days_of_stock,

    CASE
        WHEN on_hand_quantity = 0
            THEN 'Stockout'

        WHEN on_hand_quantity < safety_stock
            THEN 'Below Safety Stock'

        WHEN inventory_position <= reorder_point
            THEN 'Reorder Required'

        WHEN on_hand_quantity > target_stock
            THEN 'Excess Stock'

        ELSE 'Healthy'
    END AS inventory_status,

    CASE
        WHEN inventory_position <= reorder_point
        THEN
            CASE
                WHEN target_stock - inventory_position
                     < minimum_order_quantity
                    THEN minimum_order_quantity

                ELSE target_stock - inventory_position
            END

        ELSE 0
    END AS recommended_order_quantity

FROM InventoryPolicy;
GO

-- =============================================
-- 06. PRODUCTION DETAILS
-- Grain: One row per production order
-- =============================================

CREATE OR ALTER VIEW reporting.vw_production_details
AS

WITH OperationTotals AS (

    SELECT
        production_order_id,

        SUM(planned_minutes) AS planned_minutes,
        SUM(operating_minutes) AS operating_minutes,
        SUM(downtime_minutes) AS downtime_minutes,
        SUM(idle_minutes) AS idle_minutes,

        SUM(
            ideal_cycle_time_minutes * produced_quantity
        ) AS ideal_production_minutes,

        SUM(
            ideal_cycle_time_minutes * accepted_quantity
        ) AS ideal_good_minutes

    FROM production.production_operations

    GROUP BY production_order_id

)

SELECT
    po.production_order_id,
    po.plan_id,
    po.production_date,

    po.factory_id,
    f.factory_name,

    po.line_id,
    pl.line_name,

    po.product_id,
    p.product_name,
    p.product_category,

    po.planned_quantity,
    po.produced_quantity,
    po.accepted_quantity,
    po.rejected_quantity,

    op.planned_minutes,
    op.operating_minutes,
    op.downtime_minutes,
    op.idle_minutes,
    op.ideal_production_minutes,
    op.ideal_good_minutes,

    CAST(
        po.produced_quantity * 100.0
        / NULLIF(po.planned_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS plan_attainment_pct,

    CAST(
        op.operating_minutes * 100.0
        / NULLIF(op.planned_minutes, 0)
        AS DECIMAL(12, 4)
    ) AS availability_pct,

    CAST(
        op.ideal_production_minutes * 100.0
        / NULLIF(op.operating_minutes, 0)
        AS DECIMAL(12, 4)
    ) AS performance_pct,

    CAST(
        po.accepted_quantity * 100.0
        / NULLIF(po.produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS quality_pct,

    CAST(
        op.ideal_production_minutes * 100.0
        / NULLIF(op.planned_minutes, 0)
        * po.accepted_quantity
        / NULLIF(po.produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS oee_pct,

    po.material_cost_lkr,
    po.labour_cost_lkr,
    po.overhead_cost_lkr,
    po.total_production_cost_lkr,
    po.actual_unit_cost_lkr,
    po.production_loss_lkr,

    p.standard_unit_cost_lkr,

    po.production_status

FROM production.production_orders AS po

INNER JOIN master.factories AS f
    ON po.factory_id = f.factory_id

INNER JOIN master.production_lines AS pl
    ON po.line_id = pl.line_id

INNER JOIN master.products AS p
    ON po.product_id = p.product_id

LEFT JOIN OperationTotals AS op
    ON po.production_order_id = op.production_order_id;
GO


-- =============================================
-- 07. FACTORY PERFORMANCE
-- Grain: One row per factory
-- =============================================

CREATE OR ALTER VIEW reporting.vw_factory_performance
AS

WITH FactoryTotals AS (

    SELECT
        factory_id,
        factory_name,

        COUNT_BIG(*) AS production_orders,
        COUNT(DISTINCT line_id) AS production_lines,

        SUM(CAST(planned_quantity AS BIGINT))
            AS planned_quantity,

        SUM(CAST(produced_quantity AS BIGINT))
            AS produced_quantity,

        SUM(CAST(accepted_quantity AS BIGINT))
            AS accepted_quantity,

        SUM(CAST(rejected_quantity AS BIGINT))
            AS rejected_quantity,

        SUM(planned_minutes) AS planned_minutes,
        SUM(operating_minutes) AS operating_minutes,
        SUM(downtime_minutes) AS downtime_minutes,
        SUM(idle_minutes) AS idle_minutes,

        SUM(ideal_production_minutes)
            AS ideal_production_minutes,

        SUM(material_cost_lkr) AS material_cost_lkr,
        SUM(labour_cost_lkr) AS labour_cost_lkr,
        SUM(overhead_cost_lkr) AS overhead_cost_lkr,

        SUM(total_production_cost_lkr)
            AS total_production_cost_lkr

    FROM reporting.vw_production_details

    GROUP BY
        factory_id,
        factory_name

)

SELECT
    *,

    CAST(
        produced_quantity * 100.0
        / NULLIF(planned_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS plan_attainment_pct,

    CAST(
        operating_minutes * 100.0
        / NULLIF(planned_minutes, 0)
        AS DECIMAL(12, 4)
    ) AS availability_pct,

    CAST(
        ideal_production_minutes * 100.0
        / NULLIF(operating_minutes, 0)
        AS DECIMAL(12, 4)
    ) AS performance_pct,

    CAST(
        accepted_quantity * 100.0
        / NULLIF(produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS quality_pct,

    CAST(
        ideal_production_minutes * 100.0
        / NULLIF(planned_minutes, 0)
        * accepted_quantity
        / NULLIF(produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS oee_pct,

    CAST(
        rejected_quantity * 100.0
        / NULLIF(produced_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS rejection_rate_pct,

    CAST(
        total_production_cost_lkr
        / NULLIF(accepted_quantity, 0)
        AS DECIMAL(19, 2)
    ) AS cost_per_good_unit_lkr

FROM FactoryTotals;
GO


-- =============================================
-- 08. QUALITY PERFORMANCE
-- Grain: Factory and inspection type
-- =============================================

CREATE OR ALTER VIEW reporting.vw_quality_performance
AS

SELECT
    qi.factory_id,
    f.factory_name,
    qi.inspection_type,
    qi.unit_of_measure,

    COUNT_BIG(*) AS inspections,

    SUM(qi.inspected_quantity) AS inspected_quantity,
    SUM(qi.accepted_quantity) AS accepted_quantity,
    SUM(qi.rejected_quantity) AS rejected_quantity,

    CAST(
        SUM(qi.accepted_quantity) * 100.0
        / NULLIF(SUM(qi.inspected_quantity), 0)
        AS DECIMAL(12, 4)
    ) AS acceptance_rate_pct,

    CAST(
        SUM(qi.rejected_quantity) * 100.0
        / NULLIF(SUM(qi.inspected_quantity), 0)
        AS DECIMAL(12, 4)
    ) AS rejection_rate_pct

FROM quality.quality_inspections AS qi

INNER JOIN master.factories AS f
    ON qi.factory_id = f.factory_id

GROUP BY
    qi.factory_id,
    f.factory_name,
    qi.inspection_type,
    qi.unit_of_measure;
GO


-- =============================================
-- 09. DEFECT PARETO ANALYSIS
-- Grain: Inspection type, UOM and defect category
-- =============================================

CREATE OR ALTER VIEW reporting.vw_defect_pareto
AS

WITH DefectTotals AS (

    SELECT
        qi.inspection_type,
        qd.unit_of_measure,
        qd.defect_category,

        SUM(qd.defect_quantity) AS defect_quantity

    FROM quality.quality_defects AS qd

    INNER JOIN quality.quality_inspections AS qi
        ON qd.inspection_id = qi.inspection_id

    GROUP BY
        qi.inspection_type,
        qd.unit_of_measure,
        qd.defect_category

)

SELECT
    inspection_type,
    unit_of_measure,
    defect_category,
    defect_quantity,

    ROW_NUMBER() OVER (
        PARTITION BY inspection_type, unit_of_measure

        ORDER BY
            defect_quantity DESC,
            defect_category
    ) AS defect_rank,

    CAST(
        defect_quantity * 100.0
        / NULLIF(
            SUM(defect_quantity) OVER (
                PARTITION BY inspection_type, unit_of_measure
            ),
            0
        )
        AS DECIMAL(12, 4)
    ) AS defect_share_pct,

    CAST(
        SUM(defect_quantity) OVER (
            PARTITION BY inspection_type, unit_of_measure

            ORDER BY
                defect_quantity DESC,
                defect_category

            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) * 100.0

        / NULLIF(
            SUM(defect_quantity) OVER (
                PARTITION BY inspection_type, unit_of_measure
            ),
            0
        )
        AS DECIMAL(12, 4)
    ) AS cumulative_defect_pct

FROM DefectTotals;
GO

-- =============================================
-- 10. SALES INVOICE DETAILS
-- Grain: One row per invoice
-- =============================================

CREATE OR ALTER VIEW reporting.vw_sales_invoice_details
AS

SELECT
    si.invoice_id,
    si.invoice_date,
    si.payment_due_date,
    si.so_id,
    si.obd_id,

    si.customer_id,
    c.customer_name,
    c.customer_segment,
    c.market_type,
    c.country,

    si.currency,
    si.exchange_rate,
    si.invoiced_quantity,
    si.invoice_amount,

    si.revenue_lkr,
    si.cogs_lkr,
    si.gross_profit_lkr,

    CAST(
        si.gross_profit_lkr * 100.0
        / NULLIF(si.revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS gross_margin_pct,

    si.invoice_status

FROM sales.sales_invoices AS si

INNER JOIN master.customers AS c
    ON si.customer_id = c.customer_id;
GO


-- =============================================
-- 11. CUSTOMER PERFORMANCE
-- Grain: One row per customer
-- =============================================

CREATE OR ALTER VIEW reporting.vw_customer_performance
AS

WITH OrderTotals AS (

    SELECT
        customer_id,
        COUNT_BIG(*) AS sales_orders,
        SUM(order_amount_lkr) AS order_value_lkr,
        MAX(order_date) AS last_order_date

    FROM sales.sales_orders

    GROUP BY customer_id

),

InvoiceTotals AS (

    SELECT
        customer_id,
        COUNT_BIG(*) AS invoice_count,

        SUM(CAST(invoiced_quantity AS BIGINT))
            AS invoiced_quantity,

        SUM(revenue_lkr) AS revenue_lkr,
        SUM(cogs_lkr) AS cogs_lkr,
        SUM(gross_profit_lkr) AS gross_profit_lkr

    FROM sales.sales_invoices

    GROUP BY customer_id

)

SELECT
    c.customer_id,
    c.customer_name,
    c.customer_segment,
    c.market_type,
    c.country,

    COALESCE(o.sales_orders, 0) AS sales_orders,
    COALESCE(o.order_value_lkr, 0) AS order_value_lkr,

    o.last_order_date,

    DATEDIFF(
        DAY,
        o.last_order_date,
        '2025-12-31'
    ) AS recency_days,

    COALESCE(i.invoice_count, 0) AS invoice_count,
    COALESCE(i.invoiced_quantity, 0) AS invoiced_quantity,

    COALESCE(i.revenue_lkr, 0) AS revenue_lkr,
    COALESCE(i.cogs_lkr, 0) AS cogs_lkr,
    COALESCE(i.gross_profit_lkr, 0) AS gross_profit_lkr,

    CAST(
        i.gross_profit_lkr * 100.0
        / NULLIF(i.revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS gross_margin_pct,

    CAST(
        o.order_value_lkr
        / NULLIF(o.sales_orders, 0)
        AS DECIMAL(19, 2)
    ) AS average_order_value_lkr

FROM master.customers AS c

LEFT JOIN OrderTotals AS o
    ON c.customer_id = o.customer_id

LEFT JOIN InvoiceTotals AS i
    ON c.customer_id = i.customer_id;
GO


-- =============================================
-- 12. PRODUCT DEMAND
-- Grain: One row per product
-- =============================================

CREATE OR ALTER VIEW reporting.vw_product_demand
AS

WITH DemandTotals AS (

    SELECT
        product_id,

        COUNT(DISTINCT so_id) AS sales_orders,

        SUM(CAST(ordered_quantity AS BIGINT))
            AS ordered_quantity,

        SUM(CAST(dispatched_quantity AS BIGINT))
            AS dispatched_quantity,

        SUM(CAST(delivered_quantity AS BIGINT))
            AS delivered_quantity,

        SUM(CAST(outstanding_quantity AS BIGINT))
            AS outstanding_quantity,

        SUM(line_amount_lkr) AS order_value_lkr

    FROM sales.sales_order_items

    GROUP BY product_id

),

ProductionTotals AS (

    SELECT
        product_id,

        SUM(CAST(accepted_quantity AS BIGINT))
            AS accepted_production_quantity

    FROM production.production_orders

    GROUP BY product_id

)

SELECT
    p.product_id,
    p.sku,
    p.product_name,
    p.product_category,

    COALESCE(d.sales_orders, 0) AS sales_orders,

    COALESCE(d.ordered_quantity, 0)
        AS ordered_quantity,

    COALESCE(d.dispatched_quantity, 0)
        AS dispatched_quantity,

    COALESCE(d.delivered_quantity, 0)
        AS delivered_quantity,

    COALESCE(d.outstanding_quantity, 0)
        AS outstanding_quantity,

    COALESCE(d.order_value_lkr, 0)
        AS order_value_lkr,

    COALESCE(pr.accepted_production_quantity, 0)
        AS accepted_production_quantity,

    CAST(
        d.dispatched_quantity * 100.0
        / NULLIF(d.ordered_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS dispatch_rate_pct,

    CAST(
        d.delivered_quantity * 100.0
        / NULLIF(d.ordered_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS delivery_rate_pct,

    CAST(
        COALESCE(pr.accepted_production_quantity, 0) * 100.0
        / NULLIF(d.ordered_quantity, 0)
        AS DECIMAL(12, 4)
    ) AS production_demand_coverage_pct

FROM master.products AS p

LEFT JOIN DemandTotals AS d
    ON p.product_id = d.product_id

LEFT JOIN ProductionTotals AS pr
    ON p.product_id = pr.product_id;
GO

-- =============================================
-- 13. ORDER FULFILLMENT AND OTIF
-- Grain: One row per sales order
-- =============================================

CREATE OR ALTER VIEW reporting.vw_order_fulfillment
AS

WITH OrderQuantities AS (

    SELECT
        so_id,

        SUM(CAST(ordered_quantity AS BIGINT))
            AS ordered_quantity,

        SUM(CAST(dispatched_quantity AS BIGINT))
            AS dispatched_quantity,

        SUM(CAST(delivered_quantity AS BIGINT))
            AS delivered_quantity,

        SUM(CAST(outstanding_quantity AS BIGINT))
            AS outstanding_quantity

    FROM sales.sales_order_items

    GROUP BY so_id

),

DeliveryQuantities AS (

    SELECT
        obd.so_id,

        SUM(
            CASE
                WHEN sh.actual_arrival_date IS NOT NULL
                 AND sh.actual_arrival_date
                     <= obd.requested_delivery_date

                THEN CAST(obi.dispatched_quantity AS BIGINT)

                ELSE 0
            END
        ) AS on_time_delivered_quantity,

        MAX(sh.actual_arrival_date)
            AS last_delivery_date

    FROM logistics.outbound_deliveries AS obd

    INNER JOIN logistics.outbound_delivery_items AS obi
        ON obd.obd_id = obi.obd_id

    LEFT JOIN logistics.shipments AS sh
        ON obd.obd_id = sh.obd_id

    GROUP BY obd.so_id

)

SELECT
    so.so_id,
    so.customer_id,
    c.customer_name,
    c.market_type,

    so.order_date,
    so.requested_delivery_date,

    CAST('2025-12-31' AS DATE) AS as_of_date,

    oq.ordered_quantity,
    oq.dispatched_quantity,
    oq.delivered_quantity,
    oq.outstanding_quantity,

    oq.dispatched_quantity - oq.delivered_quantity
        AS in_transit_quantity,

    COALESCE(dq.on_time_delivered_quantity, 0)
        AS on_time_delivered_quantity,

    dq.last_delivery_date,

    so.order_amount_lkr,

    CASE
        WHEN so.requested_delivery_date <= '2025-12-31'
            THEN 1
        ELSE 0
    END AS otif_eligible,

    CASE
        WHEN so.requested_delivery_date > '2025-12-31'
            THEN NULL

        WHEN COALESCE(dq.on_time_delivered_quantity, 0)
             >= oq.ordered_quantity
            THEN 1

        ELSE 0
    END AS otif_pass,

    CASE
        WHEN so.requested_delivery_date > '2025-12-31'
            THEN 'Not Yet Due'

        WHEN COALESCE(dq.on_time_delivered_quantity, 0)
             >= oq.ordered_quantity
            THEN 'OTIF Pass'

        ELSE 'OTIF Fail'
    END AS otif_status,

    CASE
        WHEN so.requested_delivery_date < '2025-12-31'
        THEN oq.ordered_quantity - oq.delivered_quantity
        ELSE 0
    END AS overdue_undelivered_quantity,

    so.sales_status

FROM sales.sales_orders AS so

INNER JOIN master.customers AS c
    ON so.customer_id = c.customer_id

INNER JOIN OrderQuantities AS oq
    ON so.so_id = oq.so_id

LEFT JOIN DeliveryQuantities AS dq
    ON so.so_id = dq.so_id;
GO


-- =============================================
-- 14. SHIPMENT PERFORMANCE
-- Grain: One row per transport mode
-- =============================================

CREATE OR ALTER VIEW reporting.vw_shipment_performance
AS

WITH ShipmentTotals AS (

    SELECT
        transport_mode,

        COUNT_BIG(*) AS shipments,

        SUM(
            CASE
                WHEN actual_arrival_date IS NOT NULL
                THEN 1 ELSE 0
            END
        ) AS completed_shipments,

        SUM(
            CASE
                WHEN actual_arrival_date IS NULL
                THEN 1 ELSE 0
            END
        ) AS incomplete_shipments,

        SUM(
            CASE
                WHEN actual_arrival_date <= expected_arrival_date
                THEN 1 ELSE 0
            END
        ) AS on_time_shipments,

        AVG(
            CAST(
                DATEDIFF(
                    DAY,
                    shipment_date,
                    actual_arrival_date
                ) AS DECIMAL(12, 4)
            )
        ) AS average_lead_time_days,

        SUM(freight_cost_lkr) AS freight_cost_lkr

    FROM logistics.shipments

    GROUP BY transport_mode

)

SELECT
    *,

    CAST(
        on_time_shipments * 100.0
        / NULLIF(completed_shipments, 0)
        AS DECIMAL(12, 4)
    ) AS on_time_delivery_pct,

    CAST(
        freight_cost_lkr
        / NULLIF(shipments, 0)
        AS DECIMAL(19, 2)
    ) AS average_freight_cost_lkr

FROM ShipmentTotals;
GO

-- =============================================
-- 15. BUDGET VARIANCE
-- Grain: One row per budget record
-- =============================================

CREATE OR ALTER VIEW reporting.vw_budget_variance
AS

WITH ExpenseTotals AS (

    SELECT
        budget_id,

        COUNT_BIG(*) AS expense_records,

        SUM(expense_amount_lkr)
            AS actual_expense_lkr

    FROM finance.operating_expenses

    GROUP BY budget_id

)

SELECT
    b.budget_id,
    b.budget_month,
    b.fiscal_year,

    b.factory_id,
    f.factory_name,
    b.department,
    b.expense_category,
    b.budget_version,

    b.budget_amount_lkr,

    COALESCE(e.actual_expense_lkr, 0)
        AS actual_expense_lkr,

    COALESCE(e.expense_records, 0)
        AS expense_records,

    COALESCE(e.actual_expense_lkr, 0)
        - b.budget_amount_lkr
        AS budget_variance_lkr,

    CAST(
        (
            COALESCE(e.actual_expense_lkr, 0)
            - b.budget_amount_lkr
        ) * 100.0
        / NULLIF(b.budget_amount_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS budget_variance_pct,

    CASE
        WHEN COALESCE(e.actual_expense_lkr, 0)
             > b.budget_amount_lkr
            THEN 'Over Budget'

        WHEN COALESCE(e.actual_expense_lkr, 0)
             < b.budget_amount_lkr
            THEN 'Under Budget'

        ELSE 'On Budget'
    END AS budget_status

FROM finance.department_budgets AS b

INNER JOIN master.factories AS f
    ON b.factory_id = f.factory_id

LEFT JOIN ExpenseTotals AS e
    ON b.budget_id = e.budget_id;
GO


-- =============================================
-- 16. MONTHLY MANAGEMENT FINANCIALS
-- Grain: One row per calendar month
-- =============================================

CREATE OR ALTER VIEW reporting.vw_monthly_financials
AS

WITH CalendarMonths AS (

    SELECT DISTINCT
        DATEFROMPARTS(
            YEAR(rate_date),
            MONTH(rate_date),
            1
        ) AS month_start

    FROM finance.exchange_rates

),

MonthlySales AS (

    SELECT
        DATEFROMPARTS(
            YEAR(invoice_date),
            MONTH(invoice_date),
            1
        ) AS month_start,

        SUM(revenue_lkr) AS revenue_lkr,
        SUM(cogs_lkr) AS cogs_lkr,
        SUM(gross_profit_lkr) AS gross_profit_lkr

    FROM sales.sales_invoices

    GROUP BY
        YEAR(invoice_date),
        MONTH(invoice_date)

),

MonthlyFreight AS (

    SELECT
        DATEFROMPARTS(
            YEAR(shipment_date),
            MONTH(shipment_date),
            1
        ) AS month_start,

        SUM(freight_cost_lkr) AS freight_cost_lkr

    FROM logistics.shipments

    GROUP BY
        YEAR(shipment_date),
        MONTH(shipment_date)

),

MonthlyExpenses AS (

    SELECT
        DATEFROMPARTS(
            YEAR(expense_date),
            MONTH(expense_date),
            1
        ) AS month_start,

        SUM(expense_amount_lkr)
            AS operating_expenses_lkr

    FROM finance.operating_expenses

    GROUP BY
        YEAR(expense_date),
        MONTH(expense_date)

),

MonthlyProductionLoss AS (

    SELECT
        DATEFROMPARTS(
            YEAR(production_date),
            MONTH(production_date),
            1
        ) AS month_start,

        SUM(production_loss_lkr)
            AS production_loss_lkr

    FROM production.production_orders

    GROUP BY
        YEAR(production_date),
        MONTH(production_date)

),

MonthlyBudget AS (

    SELECT
        DATEFROMPARTS(
            YEAR(budget_month),
            MONTH(budget_month),
            1
        ) AS month_start,

        SUM(budget_amount_lkr) AS budget_lkr

    FROM finance.department_budgets

    GROUP BY
        YEAR(budget_month),
        MONTH(budget_month)

),

FinancialTotals AS (

    SELECT
        cm.month_start,

        YEAR(cm.month_start) AS fiscal_year,
        MONTH(cm.month_start) AS month_number,

        CAST(
            COALESCE(s.revenue_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS revenue_lkr,

        CAST(
            COALESCE(s.cogs_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS cogs_lkr,

        CAST(
            COALESCE(s.gross_profit_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS gross_profit_lkr,

        CAST(
            COALESCE(f.freight_cost_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS freight_cost_lkr,

        CAST(
            COALESCE(e.operating_expenses_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS operating_expenses_lkr,

        CAST(
            COALESCE(p.production_loss_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS production_loss_lkr,

        CAST(
            COALESCE(b.budget_lkr, 0)
            AS DECIMAL(28, 2)
        ) AS budget_lkr

    FROM CalendarMonths AS cm

    LEFT JOIN MonthlySales AS s
        ON cm.month_start = s.month_start

    LEFT JOIN MonthlyFreight AS f
        ON cm.month_start = f.month_start

    LEFT JOIN MonthlyExpenses AS e
        ON cm.month_start = e.month_start

    LEFT JOIN MonthlyProductionLoss AS p
        ON cm.month_start = p.month_start

    LEFT JOIN MonthlyBudget AS b
        ON cm.month_start = b.month_start

),

Profitability AS (

    SELECT
        *,

        gross_profit_lkr
            - freight_cost_lkr
            - operating_expenses_lkr
            - production_loss_lkr
            AS operating_profit_lkr,

        operating_expenses_lkr - budget_lkr
            AS budget_variance_lkr

    FROM FinancialTotals

)

SELECT
    *,

    CAST(
        gross_profit_lkr * 100.0
        / NULLIF(revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS gross_margin_pct,

    CAST(
        operating_profit_lkr * 100.0
        / NULLIF(revenue_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS operating_margin_pct,

    CAST(
        budget_variance_lkr * 100.0
        / NULLIF(budget_lkr, 0)
        AS DECIMAL(12, 4)
    ) AS budget_variance_pct

FROM Profitability;
GO

PRINT 'All 16 operational reporting views initialized.';
GO

