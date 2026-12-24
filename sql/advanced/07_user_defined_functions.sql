USE [IM_ERP];
GO

-- =============================================
-- FN01: Safe percentage calculation
-- =============================================

CREATE OR ALTER FUNCTION reporting.fn_safe_percentage
(
    @Numerator DECIMAL(28, 6),
    @Denominator DECIMAL(28, 6)
)
RETURNS DECIMAL(19, 6)

WITH SCHEMABINDING

AS
BEGIN

    RETURN CAST(

        @Numerator * 100.0
        / NULLIF(@Denominator, 0)

        AS DECIMAL(19, 6)

    );

END;
GO


-- =============================================
-- FN02: Inventory reorder quantity
-- =============================================

CREATE OR ALTER FUNCTION reporting.fn_reorder_quantity
(
    @InventoryPosition DECIMAL(19, 3),
    @ReorderPoint DECIMAL(19, 3),
    @TargetStock DECIMAL(19, 3),
    @MinimumOrderQuantity DECIMAL(19, 3)
)
RETURNS DECIMAL(19, 3)

WITH SCHEMABINDING

AS
BEGIN

    RETURN

        CASE

            WHEN @InventoryPosition IS NULL
              OR @ReorderPoint IS NULL
              OR @TargetStock IS NULL
              OR @MinimumOrderQuantity IS NULL

                THEN NULL

            WHEN @InventoryPosition < 0
              OR @ReorderPoint < 0
              OR @TargetStock < @ReorderPoint
              OR @MinimumOrderQuantity < 0

                THEN NULL

            WHEN @InventoryPosition > @ReorderPoint

                THEN 0

            WHEN @TargetStock - @InventoryPosition
                 < @MinimumOrderQuantity

                THEN @MinimumOrderQuantity

            ELSE

                @TargetStock - @InventoryPosition

        END;

END;
GO


-- =============================================
-- FN03: Delivery performance classification
-- =============================================

CREATE OR ALTER FUNCTION reporting.fn_delivery_status
(
    @ExpectedDate DATE,
    @ActualDate DATE,
    @AsOfDate DATE
)
RETURNS VARCHAR(20)

WITH SCHEMABINDING

AS
BEGIN

    RETURN

        CASE

            WHEN @ExpectedDate IS NULL
              OR @AsOfDate IS NULL

                THEN NULL

            WHEN @ActualDate > @AsOfDate

                THEN NULL

            WHEN @ActualDate IS NOT NULL
             AND @ActualDate <= @ExpectedDate

                THEN 'On Time'

            WHEN @ActualDate IS NOT NULL
             AND @ActualDate > @ExpectedDate

                THEN 'Late'

            WHEN @ExpectedDate < @AsOfDate

                THEN 'Overdue'

            ELSE

                'Pending'

        END;

END;
GO


-- =============================================
-- FN04: Parameterized procurement analytics
-- =============================================

CREATE OR ALTER FUNCTION reporting.fn_procurement_performance
(
    @StartDate DATE,
    @EndDate DATE,
    @SupplierID VARCHAR(30)
)
RETURNS TABLE

AS
RETURN
(
    WITH PurchaseMetrics AS
    (
        SELECT
            supplier_id,

            COUNT_BIG(*) AS purchase_orders,

            SUM(order_amount_lkr)
                AS procurement_value_lkr

        FROM procurement.purchase_orders

        WHERE order_date BETWEEN @StartDate AND @EndDate

          AND (
              @SupplierID IS NULL
              OR supplier_id = @SupplierID
          )

        GROUP BY supplier_id
    ),

    DeliveryMetrics AS
    (
        SELECT
            supplier_id,

            COUNT_BIG(*) AS completed_deliveries,

            SUM(
                CAST(
                    CASE
                        WHEN actual_delivery_date
                             <= expected_delivery_date
                        THEN 1
                        ELSE 0
                    END
                    AS BIGINT
                )
            ) AS on_time_deliveries

        FROM procurement.inbound_deliveries

        WHERE actual_delivery_date
              BETWEEN @StartDate AND @EndDate

          AND (
              @SupplierID IS NULL
              OR supplier_id = @SupplierID
          )

        GROUP BY supplier_id
    )

    SELECT
        p.supplier_id,
        s.supplier_name,
        s.country,
        s.supplier_rating,

        p.purchase_orders,
        p.procurement_value_lkr,

        COALESCE(d.completed_deliveries, 0)
            AS completed_deliveries,

        COALESCE(d.on_time_deliveries, 0)
            AS on_time_deliveries,

        reporting.fn_safe_percentage(
            d.on_time_deliveries,
            d.completed_deliveries
        ) AS on_time_delivery_pct

    FROM PurchaseMetrics AS p

    INNER JOIN master.suppliers AS s
        ON p.supplier_id = s.supplier_id

    LEFT JOIN DeliveryMetrics AS d
        ON p.supplier_id = d.supplier_id

);
GO


-- =============================================
-- FN05: Parameterized production analytics
-- =============================================

CREATE OR ALTER FUNCTION reporting.fn_production_performance
(
    @StartDate DATE,
    @EndDate DATE,
    @FactoryID VARCHAR(30),
    @LineID VARCHAR(30)
)
RETURNS TABLE

AS
RETURN
(
    WITH SelectedOrders AS
    (
        SELECT
            production_order_id,
            factory_id,
            line_id,
            planned_quantity,
            produced_quantity,
            accepted_quantity,
            rejected_quantity,
            total_production_cost_lkr

        FROM production.production_orders

        WHERE production_date
              BETWEEN @StartDate AND @EndDate

          AND (
              @FactoryID IS NULL
              OR factory_id = @FactoryID
          )

          AND (
              @LineID IS NULL
              OR line_id = @LineID
          )
    ),

    OperationTotals AS
    (
        SELECT
            op.production_order_id,

            SUM(op.planned_minutes)
                AS planned_minutes,

            SUM(op.operating_minutes)
                AS operating_minutes,

            SUM(
                op.ideal_cycle_time_minutes
                * op.produced_quantity
            ) AS ideal_production_minutes,

            SUM(
                op.ideal_cycle_time_minutes
                * op.accepted_quantity
            ) AS productive_ideal_minutes

        FROM production.production_operations AS op

        INNER JOIN SelectedOrders AS so
            ON op.production_order_id
               = so.production_order_id

        GROUP BY op.production_order_id
    ),

    LineMetrics AS
    (
        SELECT
            so.factory_id,
            so.line_id,

            COUNT_BIG(*) AS production_orders,

            SUM(CAST(so.planned_quantity AS BIGINT))
                AS planned_quantity,

            SUM(CAST(so.produced_quantity AS BIGINT))
                AS produced_quantity,

            SUM(CAST(so.accepted_quantity AS BIGINT))
                AS accepted_quantity,

            SUM(CAST(so.rejected_quantity AS BIGINT))
                AS rejected_quantity,

            SUM(op.planned_minutes)
                AS planned_minutes,

            SUM(op.operating_minutes)
                AS operating_minutes,

            SUM(op.ideal_production_minutes)
                AS ideal_production_minutes,

            SUM(op.productive_ideal_minutes)
                AS productive_ideal_minutes,

            SUM(so.total_production_cost_lkr)
                AS total_production_cost_lkr

        FROM SelectedOrders AS so

        INNER JOIN OperationTotals AS op
            ON so.production_order_id
               = op.production_order_id

        GROUP BY
            so.factory_id,
            so.line_id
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

        reporting.fn_safe_percentage(
            lm.produced_quantity,
            lm.planned_quantity
        ) AS plan_attainment_pct,

        reporting.fn_safe_percentage(
            lm.operating_minutes,
            lm.planned_minutes
        ) AS availability_pct,

        reporting.fn_safe_percentage(
            lm.ideal_production_minutes,
            lm.operating_minutes
        ) AS performance_pct,

        reporting.fn_safe_percentage(
            lm.accepted_quantity,
            lm.produced_quantity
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

        reporting.fn_safe_percentage(
            lm.rejected_quantity,
            lm.produced_quantity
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
);
GO

PRINT 'All 5 user-defined functions initialized.';
GO


