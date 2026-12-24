USE [IM_ERP];
GO

-- =============================================
-- SP01: Supplier performance
-- =============================================

CREATE OR ALTER PROCEDURE reporting.usp_supplier_performance

    @StartDate DATE = '20230101',
    @EndDate DATE = '20251231',
    @SupplierID VARCHAR(30) = NULL

AS
BEGIN

    SET NOCOUNT ON;

    IF @StartDate IS NULL
       OR @EndDate IS NULL
       OR @StartDate > @EndDate

        THROW 50001, 'Invalid reporting date range.', 1;

    IF @SupplierID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1
           FROM master.suppliers
           WHERE supplier_id = @SupplierID

       )

        THROW 50002, 'Supplier does not exist.', 1;

    WITH PurchaseMetrics AS (

        SELECT
            supplier_id,

            COUNT(*) AS purchase_orders,

            SUM(order_amount_lkr)
                AS procurement_value_lkr

        FROM procurement.purchase_orders

        WHERE order_date BETWEEN @StartDate AND @EndDate

        GROUP BY supplier_id

    ),

    DeliveryMetrics AS (

        SELECT
            supplier_id,

            COUNT(*) AS completed_deliveries,

            SUM(
                CASE
                    WHEN actual_delivery_date
                         <= expected_delivery_date
                    THEN 1
                    ELSE 0
                END
            ) AS on_time_deliveries,

            AVG(
                CAST(
                    DATEDIFF(
                        DAY,
                        dispatch_date,
                        actual_delivery_date
                    )
                    AS DECIMAL(12, 4)
                )
            ) AS average_transit_days

        FROM procurement.inbound_deliveries

        WHERE actual_delivery_date
              BETWEEN @StartDate AND @EndDate

        GROUP BY supplier_id

    )

    SELECT
        s.supplier_id,
        s.supplier_name,
        s.country,
        s.supplier_rating,

        COALESCE(p.purchase_orders, 0)
            AS purchase_orders,

        COALESCE(p.procurement_value_lkr, 0)
            AS procurement_value_lkr,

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
            d.average_transit_days
            AS DECIMAL(12, 4)
        ) AS average_transit_days,

        CASE

            WHEN COALESCE(d.completed_deliveries, 0) = 0
                THEN 'Insufficient Data'

            WHEN d.on_time_deliveries * 100.0
                 / NULLIF(d.completed_deliveries, 0) < 85
                THEN 'Needs Review'

            ELSE 'Meeting Delivery Target'

        END AS delivery_performance_status

    FROM master.suppliers AS s

    LEFT JOIN PurchaseMetrics AS p
        ON s.supplier_id = p.supplier_id

    LEFT JOIN DeliveryMetrics AS d
        ON s.supplier_id = d.supplier_id

    WHERE @SupplierID IS NULL
       OR s.supplier_id = @SupplierID

    ORDER BY
        procurement_value_lkr DESC,
        s.supplier_id;

END;
GO


-- =============================================
-- SP02: Material replenishment
-- =============================================

CREATE OR ALTER PROCEDURE reporting.usp_material_replenishment

    @WarehouseID VARCHAR(30) = NULL,
    @MaterialID VARCHAR(30) = NULL,
    @OnlyReorderRequired BIT = 0,
    @RecordCount INT = NULL OUTPUT

AS
BEGIN

    SET NOCOUNT ON;

    IF @WarehouseID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1

           FROM master.warehouses

           WHERE warehouse_id = @WarehouseID
             AND warehouse_type = 'Raw Materials'

       )

        THROW 50003, 'Invalid raw material warehouse.', 1;

    IF @MaterialID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1

           FROM master.materials

           WHERE material_id = @MaterialID

       )

        THROW 50004, 'Material does not exist.', 1;

    IF @OnlyReorderRequired IS NULL

        THROW 50005, 'Reorder filter cannot be NULL.', 1;

    SELECT
        r.*

    FROM reporting.vw_inventory_replenishment AS r

    WHERE
        (@WarehouseID IS NULL
         OR r.warehouse_id = @WarehouseID)

        AND

        (@MaterialID IS NULL
         OR r.material_id = @MaterialID)

        AND

        (@OnlyReorderRequired = 0
         OR r.recommended_order_quantity > 0)

    ORDER BY
        r.recommended_order_quantity DESC,
        r.warehouse_id,
        r.material_id;

    SET @RecordCount = @@ROWCOUNT;

END;
GO


-- =============================================
-- SP03: Production performance
-- =============================================

CREATE OR ALTER PROCEDURE reporting.usp_production_performance

    @StartDate DATE = '20230101',
    @EndDate DATE = '20251231',
    @FactoryID VARCHAR(30) = NULL,
    @LineID VARCHAR(30) = NULL

AS
BEGIN

    SET NOCOUNT ON;

    IF @StartDate IS NULL
       OR @EndDate IS NULL
       OR @StartDate > @EndDate

        THROW 50001, 'Invalid reporting date range.', 1;

    IF @FactoryID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1
           FROM master.factories
           WHERE factory_id = @FactoryID

       )

        THROW 50006, 'Factory does not exist.', 1;

    IF @LineID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1

           FROM master.production_lines

           WHERE line_id = @LineID

             AND (
                 @FactoryID IS NULL
                 OR factory_id = @FactoryID
             )

       )

        THROW 50007, 'Invalid production line for selected factory.', 1;

    WITH OperationTotals AS (

        SELECT
            production_order_id,

            SUM(planned_minutes)
                AS planned_minutes,

            SUM(operating_minutes)
                AS operating_minutes,

            SUM(
                ideal_cycle_time_minutes
                * produced_quantity
            ) AS ideal_production_minutes,

            SUM(
                ideal_cycle_time_minutes
                * accepted_quantity
            ) AS productive_ideal_minutes

        FROM production.production_operations

        GROUP BY production_order_id

    ),

    LineMetrics AS (

        SELECT
            po.factory_id,
            po.line_id,

            COUNT(*) AS production_orders,

            SUM(CAST(po.planned_quantity AS BIGINT))
                AS planned_quantity,

            SUM(CAST(po.produced_quantity AS BIGINT))
                AS produced_quantity,

            SUM(CAST(po.accepted_quantity AS BIGINT))
                AS accepted_quantity,

            SUM(CAST(po.rejected_quantity AS BIGINT))
                AS rejected_quantity,

            SUM(op.planned_minutes)
                AS planned_minutes,

            SUM(op.operating_minutes)
                AS operating_minutes,

            SUM(op.ideal_production_minutes)
                AS ideal_production_minutes,

            SUM(op.productive_ideal_minutes)
                AS productive_ideal_minutes,

            SUM(po.total_production_cost_lkr)
                AS total_production_cost_lkr

        FROM production.production_orders AS po

        INNER JOIN OperationTotals AS op
            ON po.production_order_id
               = op.production_order_id

        WHERE po.production_date
              BETWEEN @StartDate AND @EndDate

          AND (
              @FactoryID IS NULL
              OR po.factory_id = @FactoryID
          )

          AND (
              @LineID IS NULL
              OR po.line_id = @LineID
          )

        GROUP BY
            po.factory_id,
            po.line_id

    )

    SELECT
        lm.factory_id,
        f.factory_name,

        lm.line_id,
        pl.line_name,

        lm.production_orders,
        lm.planned_quantity,
        lm.produced_quantity,
        lm.accepted_quantity,
        lm.rejected_quantity,

        lm.planned_minutes,
        lm.operating_minutes,
        lm.ideal_production_minutes,
        lm.productive_ideal_minutes,

        CAST(
            lm.produced_quantity * 100.0
            / NULLIF(lm.planned_quantity, 0)
            AS DECIMAL(12, 4)
        ) AS plan_attainment_pct,

        CAST(
            lm.operating_minutes * 100.0
            / NULLIF(lm.planned_minutes, 0)
            AS DECIMAL(12, 4)
        ) AS availability_pct,

        CAST(
            lm.ideal_production_minutes * 100.0
            / NULLIF(lm.operating_minutes, 0)
            AS DECIMAL(12, 4)
        ) AS performance_pct,

        CAST(
            lm.accepted_quantity * 100.0
            / NULLIF(lm.produced_quantity, 0)
            AS DECIMAL(12, 4)
        ) AS quality_pct,

        CAST(
            (
                CAST(lm.ideal_production_minutes AS FLOAT)
                / NULLIF(lm.planned_minutes, 0)
            )
            *
            (
                CAST(lm.accepted_quantity AS FLOAT)
                / NULLIF(lm.produced_quantity, 0)
            )
            * 100.0

            AS DECIMAL(19, 6)
        ) AS oee_pct,

        CAST(
            lm.rejected_quantity * 100.0
            / NULLIF(lm.produced_quantity, 0)
            AS DECIMAL(12, 4)
        ) AS rejection_pct,

        lm.total_production_cost_lkr,

        CAST(
            lm.total_production_cost_lkr
            / NULLIF(lm.accepted_quantity, 0)
            AS DECIMAL(19, 4)
        ) AS cost_per_good_unit_lkr

    FROM LineMetrics AS lm

    INNER JOIN master.factories AS f
        ON lm.factory_id = f.factory_id

    INNER JOIN master.production_lines AS pl
        ON lm.line_id = pl.line_id

    ORDER BY
        lm.factory_id,
        oee_pct DESC,
        lm.line_id;

END;
GO


-- =============================================
-- SP04: Customer performance
-- =============================================

CREATE OR ALTER PROCEDURE reporting.usp_customer_performance

    @StartDate DATE = '20230101',
    @EndDate DATE = '20251231',
    @CustomerID VARCHAR(30) = NULL,
    @Country NVARCHAR(100) = NULL

AS
BEGIN

    SET NOCOUNT ON;

    IF @StartDate IS NULL
       OR @EndDate IS NULL
       OR @StartDate > @EndDate

        THROW 50001, 'Invalid reporting date range.', 1;

    IF @CustomerID IS NOT NULL
       AND NOT EXISTS (

           SELECT 1
           FROM master.customers
           WHERE customer_id = @CustomerID

       )

        THROW 50008, 'Customer does not exist.', 1;

    WITH OrderMetrics AS (

        SELECT
            customer_id,

            COUNT(*) AS sales_orders,

            SUM(order_amount_lkr)
                AS order_value_lkr

        FROM sales.sales_orders

        WHERE order_date BETWEEN @StartDate AND @EndDate

        GROUP BY customer_id

    ),

    InvoiceMetrics AS (

        SELECT
            customer_id,

            COUNT(*) AS invoices,

            COUNT(DISTINCT so_id)
                AS invoiced_orders,

            SUM(CAST(invoiced_quantity AS BIGINT))
                AS invoiced_quantity,

            SUM(revenue_lkr) AS revenue_lkr,

            SUM(cogs_lkr) AS cogs_lkr,

            SUM(gross_profit_lkr)
                AS gross_profit_lkr,

            MAX(invoice_date)
                AS last_invoice_date

        FROM sales.sales_invoices

        WHERE invoice_date BETWEEN @StartDate AND @EndDate

        GROUP BY customer_id

    )

    SELECT
        c.customer_id,
        c.customer_name,
        c.country,
        c.market_type,
        c.customer_segment,

        COALESCE(o.sales_orders, 0)
            AS sales_orders,

        COALESCE(o.order_value_lkr, 0)
            AS order_value_lkr,

        COALESCE(i.invoices, 0)
            AS invoices,

        COALESCE(i.invoiced_orders, 0)
            AS invoiced_orders,

        COALESCE(i.invoiced_quantity, 0)
            AS invoiced_quantity,

        COALESCE(i.revenue_lkr, 0)
            AS revenue_lkr,

        COALESCE(i.cogs_lkr, 0)
            AS cogs_lkr,

        COALESCE(i.gross_profit_lkr, 0)
            AS gross_profit_lkr,

        CAST(
            i.gross_profit_lkr * 100.0
            / NULLIF(i.revenue_lkr, 0)
            AS DECIMAL(12, 4)
        ) AS gross_margin_pct,

        CAST(
            i.revenue_lkr
            / NULLIF(i.invoiced_orders, 0)
            AS DECIMAL(19, 4)
        ) AS revenue_per_invoiced_order_lkr,

        i.last_invoice_date,

        DATEDIFF(
            DAY,
            i.last_invoice_date,
            @EndDate
        ) AS recency_days

    FROM master.customers AS c

    LEFT JOIN OrderMetrics AS o
        ON c.customer_id = o.customer_id

    LEFT JOIN InvoiceMetrics AS i
        ON c.customer_id = i.customer_id

    WHERE
        (@CustomerID IS NULL
         OR c.customer_id = @CustomerID)

        AND

        (@Country IS NULL
         OR c.country = @Country)

    ORDER BY
        revenue_lkr DESC,
        c.customer_id;

END;
GO


-- =============================================
-- SP05: Financial performance
-- =============================================

CREATE OR ALTER PROCEDURE reporting.usp_financial_performance

    @StartDate DATE = '20230101',
    @EndDate DATE = '20251231',
    @OperatingProfit DECIMAL(28, 2) = NULL OUTPUT

AS
BEGIN

    SET NOCOUNT ON;

    IF @StartDate IS NULL
       OR @EndDate IS NULL
       OR @StartDate > @EndDate

        THROW 50001, 'Invalid reporting date range.', 1;

    DECLARE
        @Revenue DECIMAL(28, 2),
        @COGS DECIMAL(28, 2),
        @GrossProfit DECIMAL(28, 2),
        @Freight DECIMAL(28, 2),
        @OperatingExpenses DECIMAL(28, 2),
        @ProductionLoss DECIMAL(28, 2),
        @Budget DECIMAL(28, 2),
        @BudgetVariance DECIMAL(28, 2);

    SELECT
        @Revenue = COALESCE(SUM(revenue_lkr), 0),

        @COGS = COALESCE(SUM(cogs_lkr), 0),

        @GrossProfit = COALESCE(SUM(gross_profit_lkr), 0)

    FROM sales.sales_invoices

    WHERE invoice_date BETWEEN @StartDate AND @EndDate;

    SELECT

        @Freight = COALESCE(SUM(freight_cost_lkr), 0)

    FROM logistics.shipments

    WHERE shipment_date BETWEEN @StartDate AND @EndDate;

    SELECT

        @OperatingExpenses =
            COALESCE(SUM(expense_amount_lkr), 0)

    FROM finance.operating_expenses

    WHERE expense_date BETWEEN @StartDate AND @EndDate;

    SELECT

        @ProductionLoss =
            COALESCE(SUM(production_loss_lkr), 0)

    FROM production.production_orders

    WHERE production_date BETWEEN @StartDate AND @EndDate;

    -- Prorate monthly budgets for partial-month reporting.

    SELECT

        @Budget = COALESCE(

            SUM(

                CAST(budget_amount_lkr AS DECIMAL(28, 8))

                *

                CAST(

                    DATEDIFF(

                        DAY,

                        CASE
                            WHEN budget_month < @StartDate
                                THEN @StartDate
                            ELSE budget_month
                        END,

                        CASE
                            WHEN EOMONTH(budget_month) > @EndDate
                                THEN @EndDate
                            ELSE EOMONTH(budget_month)
                        END

                    ) + 1

                    AS DECIMAL(10, 4)

                )

                / DAY(EOMONTH(budget_month))

            ),

            0

        )

    FROM finance.department_budgets

    WHERE budget_month <= @EndDate
      AND EOMONTH(budget_month) >= @StartDate;

    SET @OperatingProfit =

        @GrossProfit
        - @Freight
        - @OperatingExpenses
        - @ProductionLoss;

    SET @BudgetVariance =

        @OperatingExpenses - @Budget;

    SELECT
        @StartDate AS start_date,
        @EndDate AS end_date,

        @Revenue AS revenue_lkr,
        @COGS AS cogs_lkr,
        @GrossProfit AS gross_profit_lkr,

        @Freight AS freight_cost_lkr,

        @OperatingExpenses AS operating_expenses_lkr,

        @ProductionLoss AS production_loss_lkr,

        @OperatingProfit AS operating_profit_lkr,

        @Budget AS budget_lkr,

        @BudgetVariance AS budget_variance_lkr,

        CAST(
            @GrossProfit * 100.0
            / NULLIF(@Revenue, 0)
            AS DECIMAL(12, 4)
        ) AS gross_margin_pct,

        CAST(
            @OperatingProfit * 100.0
            / NULLIF(@Revenue, 0)
            AS DECIMAL(12, 4)
        ) AS operating_margin_pct,

        CAST(
            @BudgetVariance * 100.0
            / NULLIF(@Budget, 0)
            AS DECIMAL(19, 4)
        ) AS budget_variance_pct;

END;
GO

PRINT 'All 5 reporting stored procedures initialized.';
GO


