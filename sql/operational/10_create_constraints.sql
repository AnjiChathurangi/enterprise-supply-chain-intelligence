USE [IM_ERP];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @ForeignKeys TABLE (
        child_schema SYSNAME,
        child_table SYSNAME,
        child_column SYSNAME,
        parent_schema SYSNAME,
        parent_table SYSNAME,
        parent_column SYSNAME
    );

    INSERT INTO @ForeignKeys
    VALUES

    -- Master data
    ('master', 'warehouses', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('master', 'production_lines', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('master', 'supplier_materials', 'supplier_id',
     'master', 'suppliers', 'supplier_id'),

    ('master', 'supplier_materials', 'material_id',
     'master', 'materials', 'material_id'),

    ('master', 'bill_of_materials', 'product_id',
     'master', 'products', 'product_id'),

    ('master', 'bill_of_materials', 'material_id',
     'master', 'materials', 'material_id'),

    -- Procurement
    ('procurement', 'purchase_requisitions', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('procurement', 'purchase_requisitions', 'material_id',
     'master', 'materials', 'material_id'),

    ('procurement', 'purchase_orders', 'supplier_id',
     'master', 'suppliers', 'supplier_id'),

    ('procurement', 'purchase_orders', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('procurement', 'purchase_order_items', 'po_id',
     'procurement', 'purchase_orders', 'po_id'),

    ('procurement', 'purchase_order_items', 'pr_id',
     'procurement', 'purchase_requisitions', 'pr_id'),

    ('procurement', 'purchase_order_items', 'material_id',
     'master', 'materials', 'material_id'),

    ('procurement', 'inbound_deliveries', 'po_id',
     'procurement', 'purchase_orders', 'po_id'),

    ('procurement', 'inbound_deliveries', 'supplier_id',
     'master', 'suppliers', 'supplier_id'),

    ('procurement', 'inbound_deliveries', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('procurement', 'goods_receipts', 'ibd_id',
     'procurement', 'inbound_deliveries', 'ibd_id'),

    ('procurement', 'goods_receipts', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('procurement', 'goods_receipt_items', 'grn_id',
     'procurement', 'goods_receipts', 'grn_id'),

    ('procurement', 'goods_receipt_items', 'po_item_id',
     'procurement', 'purchase_order_items', 'po_item_id'),

    ('procurement', 'goods_receipt_items', 'material_id',
     'master', 'materials', 'material_id'),

    -- Inventory
    ('inventory', 'inventory_movements', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('inventory', 'inventory_snapshots', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('inventory', 'inventory_policies', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('inventory', 'inventory_policies', 'material_id',
     'master', 'materials', 'material_id'),

    ('inventory', 'inventory_policies', 'preferred_supplier_id',
     'master', 'suppliers', 'supplier_id'),

    -- Production
    ('production', 'production_plans', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('production', 'production_plans', 'line_id',
     'master', 'production_lines', 'line_id'),

    ('production', 'production_plans', 'product_id',
     'master', 'products', 'product_id'),

    ('production', 'production_orders', 'plan_id',
     'production', 'production_plans', 'plan_id'),

    ('production', 'production_orders', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('production', 'production_orders', 'line_id',
     'master', 'production_lines', 'line_id'),

    ('production', 'production_orders', 'product_id',
     'master', 'products', 'product_id'),

    ('production', 'material_consumption', 'production_order_id',
     'production', 'production_orders', 'production_order_id'),

    ('production', 'material_consumption', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('production', 'material_consumption', 'material_id',
     'master', 'materials', 'material_id'),

    ('production', 'production_operations', 'production_order_id',
     'production', 'production_orders', 'production_order_id'),

    ('production', 'production_operations', 'line_id',
     'master', 'production_lines', 'line_id'),

    -- Quality
    ('quality', 'quality_inspections', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('quality', 'quality_defects', 'inspection_id',
     'quality', 'quality_inspections', 'inspection_id'),

    -- Sales
    ('sales', 'sales_orders', 'customer_id',
     'master', 'customers', 'customer_id'),

    ('sales', 'sales_order_items', 'so_id',
     'sales', 'sales_orders', 'so_id'),

    ('sales', 'sales_order_items', 'product_id',
     'master', 'products', 'product_id'),

    ('sales', 'sales_invoices', 'obd_id',
     'logistics', 'outbound_deliveries', 'obd_id'),

    ('sales', 'sales_invoices', 'so_id',
     'sales', 'sales_orders', 'so_id'),

    ('sales', 'sales_invoices', 'customer_id',
     'master', 'customers', 'customer_id'),

    -- Logistics
    ('logistics', 'outbound_deliveries', 'so_id',
     'sales', 'sales_orders', 'so_id'),

    ('logistics', 'outbound_deliveries', 'customer_id',
     'master', 'customers', 'customer_id'),

    ('logistics', 'outbound_deliveries', 'warehouse_id',
     'master', 'warehouses', 'warehouse_id'),

    ('logistics', 'outbound_delivery_items', 'obd_id',
     'logistics', 'outbound_deliveries', 'obd_id'),

    ('logistics', 'outbound_delivery_items', 'sales_order_item_id',
     'sales', 'sales_order_items', 'sales_order_item_id'),

    ('logistics', 'outbound_delivery_items', 'product_id',
     'master', 'products', 'product_id'),

    ('logistics', 'shipments', 'obd_id',
     'logistics', 'outbound_deliveries', 'obd_id'),

    -- Finance
    ('finance', 'department_budgets', 'factory_id',
     'master', 'factories', 'factory_id'),

    ('finance', 'operating_expenses', 'budget_id',
     'finance', 'department_budgets', 'budget_id'),

    ('finance', 'operating_expenses', 'factory_id',
     'master', 'factories', 'factory_id');


    DECLARE
        @ChildSchema SYSNAME,
        @ChildTable SYSNAME,
        @ChildColumn SYSNAME,
        @ParentSchema SYSNAME,
        @ParentTable SYSNAME,
        @ParentColumn SYSNAME,
        @ConstraintName SYSNAME,
        @SQL NVARCHAR(MAX);

    DECLARE fk_cursor CURSOR LOCAL FAST_FORWARD FOR

        SELECT
            child_schema,
            child_table,
            child_column,
            parent_schema,
            parent_table,
            parent_column
        FROM @ForeignKeys;

    OPEN fk_cursor;

    FETCH NEXT FROM fk_cursor INTO
        @ChildSchema,
        @ChildTable,
        @ChildColumn,
        @ParentSchema,
        @ParentTable,
        @ParentColumn;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        SET @ConstraintName =
            N'FK_' + @ChildTable + N'_' + @ChildColumn;

        IF NOT EXISTS (
            SELECT 1
            FROM sys.foreign_keys
            WHERE name = @ConstraintName
              AND parent_object_id = OBJECT_ID(
                  QUOTENAME(@ChildSchema) + N'.' +
                  QUOTENAME(@ChildTable)
              )
        )
        BEGIN

            SET @SQL =
                N'ALTER TABLE ' +
                QUOTENAME(@ChildSchema) + N'.' +
                QUOTENAME(@ChildTable) +
                N' WITH CHECK ADD CONSTRAINT ' +
                QUOTENAME(@ConstraintName) +
                N' FOREIGN KEY (' +
                QUOTENAME(@ChildColumn) +
                N') REFERENCES ' +
                QUOTENAME(@ParentSchema) + N'.' +
                QUOTENAME(@ParentTable) +
                N' (' + QUOTENAME(@ParentColumn) + N')' +
                N' ON DELETE NO ACTION ON UPDATE NO ACTION;';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM fk_cursor INTO
            @ChildSchema,
            @ChildTable,
            @ChildColumn,
            @ParentSchema,
            @ParentTable,
            @ParentColumn;

    END;

    CLOSE fk_cursor;
    DEALLOCATE fk_cursor;

    PRINT 'Foreign key constraints initialized.';

    -- Unique and CHECK constraints.

        DECLARE @UniqueConstraints TABLE (
        schema_name SYSNAME,
        table_name SYSNAME,
        constraint_name SYSNAME,
        column_list NVARCHAR(500)
    );

    INSERT INTO @UniqueConstraints
    VALUES

    ('master', 'products',
     'UQ_products_sku',
     '[sku]'),

    ('master', 'materials',
     'UQ_materials_material_code',
     '[material_code]'),

    ('master', 'supplier_materials',
     'UQ_supplier_materials_pair',
     '[supplier_id], [material_id]'),

    ('master', 'bill_of_materials',
     'UQ_bill_of_materials_version',
     '[product_id], [material_id], [bom_version]'),

    ('inventory', 'inventory_snapshots',
     'UQ_inventory_snapshots_grain',
     '[snapshot_date], [warehouse_id], [item_type], [item_id]'),

    ('inventory', 'inventory_policies',
     'UQ_inventory_policies_grain',
     '[warehouse_id], [material_id], [effective_date]'),

    ('finance', 'exchange_rates',
     'UQ_exchange_rates_daily',
     '[rate_date], [currency_code], [base_currency], [rate_type]'),

    ('finance', 'department_budgets',
     'UQ_department_budgets_grain',
     '[factory_id], [department], [expense_category],
      [budget_month], [budget_version]');


    DECLARE
        @SchemaName SYSNAME,
        @TableName SYSNAME,
        @ColumnList NVARCHAR(500);

    DECLARE uq_cursor CURSOR LOCAL FAST_FORWARD FOR

        SELECT
            schema_name,
            table_name,
            constraint_name,
            column_list
        FROM @UniqueConstraints;

    OPEN uq_cursor;

    FETCH NEXT FROM uq_cursor INTO
        @SchemaName,
        @TableName,
        @ConstraintName,
        @ColumnList;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF NOT EXISTS (
            SELECT 1
            FROM sys.key_constraints
            WHERE name = @ConstraintName
              AND parent_object_id = OBJECT_ID(
                  QUOTENAME(@SchemaName) + N'.' +
                  QUOTENAME(@TableName)
              )
        )
        BEGIN

            SET @SQL =
                N'ALTER TABLE ' +
                QUOTENAME(@SchemaName) + N'.' +
                QUOTENAME(@TableName) +
                N' ADD CONSTRAINT ' +
                QUOTENAME(@ConstraintName) +
                N' UNIQUE (' + @ColumnList + N');';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM uq_cursor INTO
            @SchemaName,
            @TableName,
            @ConstraintName,
            @ColumnList;

    END;

    CLOSE uq_cursor;
    DEALLOCATE uq_cursor;

    PRINT 'Unique constraints initialized.';

    -- Business-rule CHECK constraints

        DECLARE @CheckConstraints TABLE (
        schema_name SYSNAME,
        table_name SYSNAME,
        constraint_name SYSNAME,
        check_expression NVARCHAR(MAX)
    );

    INSERT INTO @CheckConstraints
    VALUES

    -- Master data

    ('master', 'factories',
     'CK_factories_lines',
     'number_of_lines > 0'),

    ('master', 'warehouses',
     'CK_warehouses_capacity',
     'storage_capacity_m3 > 0'),

    ('master', 'warehouses',
     'CK_warehouses_type',
     'warehouse_type IN (''Raw Materials'', ''Finished Goods'')'),

    ('master', 'production_lines',
     'CK_production_lines_capacity',
     'workers_per_shift > 0
      AND shifts_per_day > 0
      AND shift_duration_minutes > 0'),

    ('master', 'production_lines',
     'CK_production_lines_rates',
     'target_efficiency BETWEEN 0 AND 1
      AND baseline_downtime_rate BETWEEN 0 AND 1'),

    ('master', 'suppliers',
     'CK_suppliers_rating',
     'supplier_rating IN (''A'', ''B'', ''C'')'),

    ('master', 'suppliers',
     'CK_suppliers_rates',
     'delivery_reliability BETWEEN 0 AND 1
      AND baseline_rejection_rate BETWEEN 0 AND 1'),

    ('master', 'suppliers',
     'CK_suppliers_terms',
     'standard_lead_time_days >= 0
      AND payment_terms_days >= 0'),

    ('master', 'customers',
     'CK_customers_market',
     'market_type IN (''Domestic'', ''Export'')'),

    ('master', 'customers',
     'CK_customers_demand',
     'demand_weight >= 0
      AND payment_terms_days >= 0'),

    ('master', 'products',
     'CK_products_values',
     'standard_selling_price_lkr > 0
      AND standard_unit_cost_lkr >= 0
      AND ideal_cycle_time_minutes > 0
      AND demand_weight >= 0'),

    ('master', 'materials',
     'CK_materials_values',
     'standard_unit_cost_lkr > 0
      AND minimum_order_quantity > 0
      AND standard_lead_time_days >= 0'),

    ('master', 'supplier_materials',
     'CK_supplier_materials_values',
     'unit_price > 0
      AND unit_price_lkr > 0
      AND minimum_order_quantity > 0
      AND lead_time_days >= 0'),

    ('master', 'bill_of_materials',
     'CK_bill_of_materials_quantities',
     'quantity_per_unit > 0
      AND gross_quantity_per_unit >= quantity_per_unit
      AND wastage_rate BETWEEN 0 AND 1
      AND standard_material_cost_lkr >= 0'),

    -- Procurement

    ('procurement', 'purchase_requisitions',
     'CK_purchase_requisitions_values',
     'requested_quantity > 0
      AND required_date >= request_date'),

    ('procurement', 'purchase_orders',
     'CK_purchase_orders_values',
     'exchange_rate > 0
      AND order_amount >= 0
      AND order_amount_lkr >= 0
      AND payment_terms_days >= 0
      AND expected_delivery_date >= order_date'),

    ('procurement', 'purchase_order_items',
     'CK_purchase_order_items_quantities',
     'ordered_quantity > 0
      AND received_quantity >= 0
      AND accepted_quantity >= 0
      AND rejected_quantity >= 0
      AND outstanding_quantity >= 0
      AND received_quantity <= ordered_quantity
      AND ABS(received_quantity -
          accepted_quantity - rejected_quantity) <= 0.001'),

    ('procurement', 'purchase_order_items',
     'CK_purchase_order_items_amounts',
     'unit_price > 0
      AND unit_price_lkr > 0
      AND line_amount >= 0
      AND line_amount_lkr >= 0'),

    ('procurement', 'inbound_deliveries',
     'CK_inbound_deliveries_actual_date',
     'actual_delivery_date IS NULL
      OR actual_delivery_date >= dispatch_date'),

    ('procurement', 'goods_receipt_items',
     'CK_goods_receipt_items_quantities',
     'received_quantity > 0
      AND accepted_quantity >= 0
      AND rejected_quantity >= 0
      AND ABS(received_quantity -
          accepted_quantity - rejected_quantity) <= 0.001'),

    ('procurement', 'goods_receipt_items',
     'CK_goods_receipt_items_values',
     'unit_cost_lkr >= 0
      AND received_value_lkr >= 0
      AND accepted_value_lkr >= 0
      AND accepted_value_lkr <= received_value_lkr'),

    -- Inventory

    ('inventory', 'inventory_movements',
     'CK_inventory_movements_item_type',
     'item_type IN (''MATERIAL'', ''PRODUCT'')'),

    ('inventory', 'inventory_movements',
     'CK_inventory_movements_direction',
     'direction IN (''IN'', ''OUT'')'),

    ('inventory', 'inventory_movements',
     'CK_inventory_movements_type_direction',
     '(direction = ''IN'' AND movement_type IN (
          ''OPENING_BALANCE'', ''PURCHASE_RECEIPT'',
          ''PRODUCTION_RECEIPT'', ''ADJUSTMENT_IN''
      ))
      OR
      (direction = ''OUT'' AND movement_type IN (
          ''PRODUCTION_ISSUE'', ''SALES_ISSUE'',
          ''ADJUSTMENT_OUT''
      ))'),

    ('inventory', 'inventory_movements',
     'CK_inventory_movements_quantities',
     'quantity > 0
      AND opening_quantity >= 0
      AND closing_quantity >= 0
      AND ABS(
          closing_quantity - opening_quantity -
          CASE WHEN direction = ''IN''
               THEN quantity ELSE -quantity END
      ) <= 0.001'),

    ('inventory', 'inventory_movements',
     'CK_inventory_movements_values',
     'unit_cost_lkr >= 0
      AND movement_value_lkr >= 0
      AND opening_value_lkr >= 0
      AND closing_value_lkr >= 0'),

    ('inventory', 'inventory_snapshots',
     'CK_inventory_snapshots_values',
     'item_type IN (''MATERIAL'', ''PRODUCT'')
      AND stock_quantity >= 0
      AND average_unit_cost_lkr >= 0
      AND inventory_value_lkr >= 0'),

    ('inventory', 'inventory_policies',
     'CK_inventory_policies_values',
     'average_daily_demand >= 0
      AND daily_demand_std >= 0
      AND lead_time_days >= 0
      AND target_service_level > 0
      AND target_service_level < 1
      AND safety_stock >= 0
      AND reorder_point >= safety_stock
      AND target_stock >= reorder_point
      AND minimum_order_quantity > 0
      AND coverage_days >= 0'),

    -- Production

    ('production', 'production_plans',
     'CK_production_plans_values',
     'planned_quantity >= 0
      AND planned_minutes > 0'),

    ('production', 'production_orders',
     'CK_production_orders_quantities',
     'planned_quantity >= 0
      AND produced_quantity >= 0
      AND accepted_quantity >= 0
      AND rejected_quantity >= 0
      AND produced_quantity =
          accepted_quantity + rejected_quantity'),

    ('production', 'production_orders',
     'CK_production_orders_costs',
     'material_cost_lkr >= 0
      AND labour_cost_lkr >= 0
      AND overhead_cost_lkr >= 0
      AND total_production_cost_lkr >= 0
      AND production_loss_lkr >= 0
      AND (actual_unit_cost_lkr IS NULL
           OR actual_unit_cost_lkr >= 0)
      AND ABS(
          total_production_cost_lkr -
          material_cost_lkr -
          labour_cost_lkr -
          overhead_cost_lkr
      ) <= 0.02'),

    ('production', 'material_consumption',
     'CK_material_consumption_values',
     'consumed_quantity > 0
      AND unit_cost_lkr >= 0
      AND consumption_cost_lkr >= 0'),

    ('production', 'production_operations',
     'CK_production_operations_time',
     'planned_minutes > 0
      AND downtime_minutes >= 0
      AND idle_minutes >= 0
      AND operating_minutes >= 0
      AND ideal_cycle_time_minutes > 0
      AND ABS(
          planned_minutes -
          downtime_minutes -
          idle_minutes -
          operating_minutes
      ) <= 0.02'),

    ('production', 'production_operations',
     'CK_production_operations_quantities',
     'produced_quantity >= 0
      AND accepted_quantity >= 0
      AND accepted_quantity <= produced_quantity'),

    ('production', 'production_operations',
     'CK_production_operations_rates',
     '(availability IS NULL OR availability BETWEEN 0 AND 1)
      AND (performance IS NULL OR performance >= 0)
      AND (quality_rate IS NULL OR quality_rate BETWEEN 0 AND 1)
      AND (oee IS NULL OR oee >= 0)'),

    -- Quality

    ('quality', 'quality_inspections',
     'CK_quality_inspections_quantities',
     'inspected_quantity >= 0
      AND accepted_quantity >= 0
      AND rejected_quantity >= 0
      AND ABS(
          inspected_quantity -
          accepted_quantity -
          rejected_quantity
      ) <= 0.001'),

    ('quality', 'quality_inspections',
     'CK_quality_inspections_rate',
     'rejection_rate BETWEEN 0 AND 1'),

    ('quality', 'quality_inspections',
     'CK_quality_inspections_type',
     'inspection_type IN (
          ''Incoming Material'', ''Finished Product''
      )'),

    ('quality', 'quality_defects',
     'CK_quality_defects_quantity',
     'defect_quantity > 0'),

    -- Sales

    ('sales', 'sales_orders',
     'CK_sales_orders_values',
     'exchange_rate > 0
      AND order_amount >= 0
      AND order_amount_lkr >= 0
      AND payment_terms_days >= 0
      AND requested_delivery_date >= order_date'),

    ('sales', 'sales_order_items',
     'CK_sales_order_items_quantities',
     'ordered_quantity > 0
      AND dispatched_quantity >= 0
      AND delivered_quantity >= 0
      AND outstanding_quantity >= 0
      AND delivered_quantity <= dispatched_quantity
      AND dispatched_quantity <= ordered_quantity
      AND ordered_quantity =
          dispatched_quantity + outstanding_quantity'),

    ('sales', 'sales_order_items',
     'CK_sales_order_items_prices',
     'unit_price > 0
      AND discount_rate BETWEEN 0 AND 1
      AND net_unit_price >= 0
      AND net_unit_price <= unit_price
      AND line_amount >= 0
      AND line_amount_lkr >= 0'),

    ('sales', 'sales_invoices',
     'CK_sales_invoices_values',
     'exchange_rate > 0
      AND invoiced_quantity > 0
      AND invoice_amount >= 0
      AND revenue_lkr >= 0
      AND cogs_lkr >= 0
      AND payment_due_date >= invoice_date
      AND ABS(
          gross_profit_lkr - revenue_lkr + cogs_lkr
      ) <= 0.01'),

    -- Logistics

    ('logistics', 'outbound_delivery_items',
     'CK_outbound_delivery_items_values',
     'dispatched_quantity > 0
      AND unit_cost_lkr >= 0
      AND cogs_lkr >= 0'),

    ('logistics', 'shipments',
     'CK_shipments_transport_mode',
     'transport_mode IN (
          ''Road'', ''Air'', ''Sea'', ''Unknown''
      )'),

    ('logistics', 'shipments',
     'CK_shipments_values',
     'freight_cost_lkr >= 0
      AND expected_arrival_date >= shipment_date
      AND (
          actual_arrival_date IS NULL
          OR actual_arrival_date >= shipment_date
      )'),

    -- Finance

    ('finance', 'exchange_rates',
     'CK_exchange_rates_positive',
     'exchange_rate > 0'),

    ('finance', 'department_budgets',
     'CK_department_budgets_values',
     'budget_amount_lkr >= 0
      AND fiscal_year = YEAR(budget_month)'),

    ('finance', 'operating_expenses',
     'CK_operating_expenses_amount',
     'expense_amount_lkr >= 0');


    DECLARE @CheckExpression NVARCHAR(MAX);

    DECLARE ck_cursor CURSOR LOCAL FAST_FORWARD FOR

        SELECT
            schema_name,
            table_name,
            constraint_name,
            check_expression
        FROM @CheckConstraints;

    OPEN ck_cursor;

    FETCH NEXT FROM ck_cursor INTO
        @SchemaName,
        @TableName,
        @ConstraintName,
        @CheckExpression;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF NOT EXISTS (
            SELECT 1
            FROM sys.check_constraints
            WHERE name = @ConstraintName
              AND parent_object_id = OBJECT_ID(
                  QUOTENAME(@SchemaName) + N'.' +
                  QUOTENAME(@TableName)
              )
        )
        BEGIN

            SET @SQL =
                N'ALTER TABLE ' +
                QUOTENAME(@SchemaName) + N'.' +
                QUOTENAME(@TableName) +
                N' WITH CHECK ADD CONSTRAINT ' +
                QUOTENAME(@ConstraintName) +
                N' CHECK (' + @CheckExpression + N');';

            EXEC sys.sp_executesql @SQL;

        END;

        FETCH NEXT FROM ck_cursor INTO
            @SchemaName,
            @TableName,
            @ConstraintName,
            @CheckExpression;

    END;

    CLOSE ck_cursor;
    DEALLOCATE ck_cursor;

    PRINT 'Business CHECK constraints initialized.';

    COMMIT TRANSACTION;

    PRINT 'All operational database constraints initialized.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;
GO

    