USE [IM_ERP];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY

    BEGIN TRANSACTION;

    DECLARE @Indexes TABLE (
        schema_name SYSNAME,
        table_name SYSNAME,
        index_name SYSNAME,
        key_columns NVARCHAR(500),
        include_columns NVARCHAR(1000)
    );

    INSERT INTO @Indexes
    VALUES

    -- ==========================================
    -- PROCUREMENT
    -- ==========================================

    ('procurement', 'purchase_orders',
     'IX_purchase_orders_supplier_date',
     '[supplier_id], [order_date]',
     '[order_amount_lkr], [po_status],
      [expected_delivery_date], [warehouse_id]'),

    ('procurement', 'purchase_order_items',
     'IX_purchase_order_items_po',
     '[po_id]',
     '[material_id], [ordered_quantity],
      [received_quantity], [accepted_quantity],
      [outstanding_quantity], [line_amount_lkr]'),

    ('procurement', 'purchase_order_items',
     'IX_purchase_order_items_material',
     '[material_id]',
     '[po_id], [ordered_quantity],
      [outstanding_quantity], [unit_price_lkr]'),

    ('procurement', 'inbound_deliveries',
     'IX_inbound_deliveries_po',
     '[po_id]',
     '[supplier_id], [expected_delivery_date],
      [actual_delivery_date], [delivery_status]'),

    ('procurement', 'goods_receipts',
     'IX_goods_receipts_ibd',
     '[ibd_id]',
     '[receipt_date], [warehouse_id]'),

    ('procurement', 'goods_receipt_items',
     'IX_goods_receipt_items_po_item',
     '[po_item_id]',
     '[grn_id], [received_quantity],
      [accepted_quantity], [rejected_quantity]'),

    ('procurement', 'goods_receipt_items',
     'IX_goods_receipt_items_grn',
     '[grn_id]',
     '[material_id], [accepted_quantity],
      [accepted_value_lkr]'),


    -- ==========================================
    -- INVENTORY
    -- ==========================================

    ('inventory', 'inventory_movements',
     'IX_inventory_movements_warehouse_date',
     '[warehouse_id], [movement_date]',
     '[movement_type], [item_type], [item_id],
      [direction], [quantity], [movement_value_lkr]'),

    ('inventory', 'inventory_movements',
     'IX_inventory_movements_item_date',
     '[item_type], [item_id], [movement_date]',
     '[warehouse_id], [movement_type],
      [direction], [quantity],
      [movement_value_lkr], [closing_quantity]'),

    ('inventory', 'inventory_snapshots',
     'IX_inventory_snapshots_item_history',
     '[warehouse_id], [item_type],
      [item_id], [snapshot_date]',
     '[stock_quantity], [average_unit_cost_lkr],
      [inventory_value_lkr]'),


    -- ==========================================
    -- PRODUCTION
    -- ==========================================

    ('production', 'production_orders',
     'IX_production_orders_factory_date',
     '[factory_id], [production_date]',
     '[line_id], [product_id], [planned_quantity],
      [produced_quantity], [accepted_quantity],
      [rejected_quantity], [total_production_cost_lkr]'),

    ('production', 'production_orders',
     'IX_production_orders_product_date',
     '[product_id], [production_date]',
     '[factory_id], [accepted_quantity],
      [total_production_cost_lkr]'),

    ('production', 'production_operations',
     'IX_production_operations_order',
     '[production_order_id]',
     '[planned_minutes], [operating_minutes],
      [downtime_minutes], [idle_minutes],
      [produced_quantity], [accepted_quantity],
      [ideal_cycle_time_minutes]'),

    ('production', 'material_consumption',
     'IX_material_consumption_order',
     '[production_order_id]',
     '[material_id], [consumed_quantity],
      [consumption_cost_lkr]'),

    ('production', 'material_consumption',
     'IX_material_consumption_material_date',
     '[material_id], [consumption_date]',
     '[warehouse_id], [consumed_quantity],
      [consumption_cost_lkr]'),


    -- ==========================================
    -- QUALITY
    -- ==========================================

    ('quality', 'quality_inspections',
     'IX_quality_inspections_factory_date',
     '[factory_id], [inspection_date]',
     '[inspection_type], [inspected_quantity],
      [accepted_quantity], [rejected_quantity]'),

    ('quality', 'quality_defects',
     'IX_quality_defects_inspection',
     '[inspection_id]',
     '[defect_category], [defect_quantity]'),


    -- ==========================================
    -- SALES
    -- ==========================================

    ('sales', 'sales_orders',
     'IX_sales_orders_customer_date',
     '[customer_id], [order_date]',
     '[requested_delivery_date], [order_amount_lkr],
      [sales_status]'),

    ('sales', 'sales_order_items',
     'IX_sales_order_items_product',
     '[product_id], [so_id]',
     '[ordered_quantity], [dispatched_quantity],
      [delivered_quantity], [outstanding_quantity],
      [line_amount_lkr]'),

    ('sales', 'sales_order_items',
     'IX_sales_order_items_order',
     '[so_id]',
     '[product_id], [ordered_quantity],
      [dispatched_quantity], [outstanding_quantity]'),

    ('sales', 'sales_invoices',
     'IX_sales_invoices_customer_date',
     '[customer_id], [invoice_date]',
     '[revenue_lkr], [cogs_lkr], [gross_profit_lkr],
      [invoiced_quantity]'),

    ('sales', 'sales_invoices',
     'IX_sales_invoices_outbound_delivery',
     '[obd_id]',
     '[so_id], [invoice_date], [revenue_lkr],
      [cogs_lkr], [gross_profit_lkr]'),


    -- ==========================================
    -- LOGISTICS
    -- ==========================================

    ('logistics', 'outbound_deliveries',
     'IX_outbound_deliveries_order',
     '[so_id]',
     '[customer_id], [warehouse_id],
      [dispatch_date], [requested_delivery_date]'),

    ('logistics', 'outbound_delivery_items',
     'IX_outbound_delivery_items_delivery',
     '[obd_id]',
     '[product_id], [sales_order_item_id],
      [dispatched_quantity], [cogs_lkr]'),

    ('logistics', 'outbound_delivery_items',
     'IX_outbound_delivery_items_sales_item',
     '[sales_order_item_id]',
     '[obd_id], [dispatched_quantity]'),

    ('logistics', 'shipments',
     'IX_shipments_transport_date',
     '[transport_mode], [shipment_date]',
     '[expected_arrival_date], [actual_arrival_date],
      [freight_cost_lkr], [shipment_status]'),

    ('logistics', 'shipments',
     'IX_shipments_outbound_delivery',
     '[obd_id]',
     '[transport_mode], [actual_arrival_date],
      [expected_arrival_date], [freight_cost_lkr]'),


    -- ==========================================
    -- FINANCE
    -- ==========================================

    ('finance', 'operating_expenses',
     'IX_operating_expenses_budget',
     '[budget_id]',
     '[expense_amount_lkr], [expense_date]'),

    ('finance', 'operating_expenses',
     'IX_operating_expenses_factory_date',
     '[factory_id], [expense_date]',
     '[department], [expense_category],
      [expense_amount_lkr]');


    DECLARE
        @SchemaName SYSNAME,
        @TableName SYSNAME,
        @IndexName SYSNAME,
        @KeyColumns NVARCHAR(500),
        @IncludeColumns NVARCHAR(1000),
        @SQL NVARCHAR(MAX);

    DECLARE index_cursor CURSOR LOCAL FAST_FORWARD FOR

        SELECT
            schema_name,
            table_name,
            index_name,
            key_columns,
            include_columns
        FROM @Indexes;

    OPEN index_cursor;

    FETCH NEXT FROM index_cursor INTO
        @SchemaName,
        @TableName,
        @IndexName,
        @KeyColumns,
        @IncludeColumns;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF NOT EXISTS (
            SELECT 1
            FROM sys.indexes
            WHERE name = @IndexName
              AND object_id = OBJECT_ID(
                  QUOTENAME(@SchemaName) + N'.' +
                  QUOTENAME(@TableName)
              )
        )
        BEGIN

            SET @SQL =
                N'CREATE NONCLUSTERED INDEX ' +
                QUOTENAME(@IndexName) +
                N' ON ' +
                QUOTENAME(@SchemaName) + N'.' +
                QUOTENAME(@TableName) +
                N' (' + @KeyColumns + N')' +
                CASE
                    WHEN @IncludeColumns IS NOT NULL
                    THEN N' INCLUDE (' +
                         @IncludeColumns + N')'
                    ELSE N''
                END +
                N';';

            EXEC sys.sp_executesql @SQL;

            PRINT 'Created: ' + @IndexName;

        END
        ELSE
        BEGIN

            PRINT 'Already exists: ' + @IndexName;

        END;

        FETCH NEXT FROM index_cursor INTO
            @SchemaName,
            @TableName,
            @IndexName,
            @KeyColumns,
            @IncludeColumns;

    END;

    CLOSE index_cursor;
    DEALLOCATE index_cursor;

    COMMIT TRANSACTION;

    PRINT 'Operational indexes initialized successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;
GO