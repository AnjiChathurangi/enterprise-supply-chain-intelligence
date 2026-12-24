USE [IM_ERP];
GO

CREATE OR ALTER FUNCTION reporting.fn_order_fulfillment
(
    @StartDate DATE,
    @EndDate DATE,
    @AsOfDate DATE,
    @CustomerID VARCHAR(30)
)
RETURNS TABLE
AS
RETURN
(
    WITH OrderCohort AS
    (
        SELECT
            so.so_id,
            so.customer_id,
            c.customer_name,
            c.country,
            so.order_date,
            so.requested_delivery_date

        FROM sales.sales_orders AS so

        INNER JOIN master.customers AS c
            ON so.customer_id = c.customer_id

        WHERE @StartDate IS NOT NULL

          AND @EndDate IS NOT NULL

          AND @AsOfDate IS NOT NULL

          AND @StartDate <= @EndDate

          AND @EndDate <= @AsOfDate

          AND so.order_date BETWEEN
              @StartDate AND @EndDate

          AND
          (
              @CustomerID IS NULL

              OR so.customer_id = @CustomerID
          )
    ),

    OrderQuantities AS
    (
        SELECT
            oc.so_id,

            SUM(
                CAST(soi.ordered_quantity AS BIGINT)
            ) AS ordered_quantity,

            SUM(
                CAST(soi.line_amount_lkr AS DECIMAL(28, 2))
            ) AS order_value_lkr

        FROM OrderCohort AS oc

        INNER JOIN sales.sales_order_items AS soi
            ON oc.so_id = soi.so_id

        GROUP BY oc.so_id
    ),

    DispatchQuantities AS
    (
        SELECT
            oc.so_id,

            SUM(
                CAST(odi.dispatched_quantity AS BIGINT)
            ) AS dispatched_quantity

        FROM OrderCohort AS oc

        INNER JOIN logistics.outbound_deliveries AS obd
            ON oc.so_id = obd.so_id

        INNER JOIN logistics.outbound_delivery_items AS odi
            ON obd.obd_id = odi.obd_id

        WHERE obd.dispatch_date <= @AsOfDate

        GROUP BY oc.so_id
    ),

    DeliveryQuantities AS
    (
        SELECT
            oc.so_id,

            SUM(
                CAST(odi.dispatched_quantity AS BIGINT)
            ) AS delivered_quantity,

            SUM(
                CASE

                    WHEN sh.actual_arrival_date
                         <= oc.requested_delivery_date

                    THEN CAST(
                        odi.dispatched_quantity AS BIGINT
                    )

                    ELSE CAST(0 AS BIGINT)

                END
            ) AS on_time_delivered_quantity

        FROM OrderCohort AS oc

        INNER JOIN logistics.outbound_deliveries AS obd
            ON oc.so_id = obd.so_id

        INNER JOIN logistics.outbound_delivery_items AS odi
            ON obd.obd_id = odi.obd_id

        INNER JOIN logistics.shipments AS sh
            ON obd.obd_id = sh.obd_id

        WHERE obd.dispatch_date <= @AsOfDate

          AND sh.actual_arrival_date IS NOT NULL

          AND sh.actual_arrival_date <= @AsOfDate

        GROUP BY oc.so_id
    ),

    Fulfillment AS
    (
        SELECT
            oc.so_id,
            oc.customer_id,
            oc.customer_name,
            oc.country,
            oc.order_date,
            oc.requested_delivery_date,

            oq.ordered_quantity,
            oq.order_value_lkr,

            COALESCE(
                dq.dispatched_quantity, 0
            ) AS dispatched_quantity,

            COALESCE(
                dl.delivered_quantity, 0
            ) AS delivered_quantity,

            COALESCE(
                dl.on_time_delivered_quantity, 0
            ) AS on_time_delivered_quantity

        FROM OrderCohort AS oc

        INNER JOIN OrderQuantities AS oq
            ON oc.so_id = oq.so_id

        LEFT JOIN DispatchQuantities AS dq
            ON oc.so_id = dq.so_id

        LEFT JOIN DeliveryQuantities AS dl
            ON oc.so_id = dl.so_id
    )

    SELECT
        so_id,
        customer_id,
        customer_name,
        country,
        order_date,
        requested_delivery_date,

        @AsOfDate AS as_of_date,

        ordered_quantity,
        order_value_lkr,
        dispatched_quantity,
        delivered_quantity,
        on_time_delivered_quantity,

        ordered_quantity - dispatched_quantity
            AS outstanding_quantity,

        ordered_quantity - delivered_quantity
            AS undelivered_quantity,

        dispatched_quantity - delivered_quantity
            AS in_transit_quantity,

        reporting.fn_safe_percentage(
            dispatched_quantity,
            ordered_quantity
        ) AS dispatch_fulfillment_pct,

        reporting.fn_safe_percentage(
            delivered_quantity,
            ordered_quantity
        ) AS delivery_fulfillment_pct,

        CAST(
            CASE

                WHEN requested_delivery_date <= @AsOfDate
                THEN 1

                ELSE 0

            END AS BIT
        ) AS otif_eligible,

        CAST(
            CASE

                WHEN requested_delivery_date > @AsOfDate
                THEN NULL

                WHEN on_time_delivered_quantity
                     >= ordered_quantity
                THEN 1

                ELSE 0

            END AS BIT
        ) AS otif_pass,

        CASE

            WHEN requested_delivery_date < @AsOfDate

            THEN ordered_quantity - delivered_quantity

            ELSE CAST(0 AS BIGINT)

        END AS overdue_quantity,

        CASE

            WHEN delivered_quantity >= ordered_quantity
            THEN 'Delivered'

            WHEN requested_delivery_date < @AsOfDate
            THEN 'Overdue'

            WHEN dispatched_quantity >= ordered_quantity
            THEN 'In Transit'

            WHEN dispatched_quantity > 0
            THEN 'Partially Dispatched'

            ELSE 'Pending'

        END AS fulfillment_status

    FROM Fulfillment
);
GO

PRINT 'Period-based order fulfillment function initialized.';
GO