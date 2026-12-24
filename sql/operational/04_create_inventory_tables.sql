USE [IM_ERP];
GO

IF OBJECT_ID(N'inventory.inventory_movements', N'U') IS NULL
BEGIN
    CREATE TABLE inventory.inventory_movements (
        movement_id VARCHAR(30) NOT NULL PRIMARY KEY,
        movement_date DATE NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        item_type VARCHAR(20) NOT NULL,
        item_id VARCHAR(30) NOT NULL,
        movement_type VARCHAR(40) NOT NULL,
        direction VARCHAR(10) NOT NULL,
        quantity DECIMAL(19,3) NOT NULL,
        unit_cost_lkr DECIMAL(19,6) NOT NULL,
        movement_value_lkr DECIMAL(19,2) NOT NULL,
        opening_quantity DECIMAL(19,3) NOT NULL,
        closing_quantity DECIMAL(19,3) NOT NULL,
        opening_value_lkr DECIMAL(19,2) NOT NULL,
        closing_value_lkr DECIMAL(19,2) NOT NULL,
        reference_type VARCHAR(50) NOT NULL,
        reference_id VARCHAR(50) NOT NULL
    );
END;

IF OBJECT_ID(N'inventory.inventory_snapshots', N'U') IS NULL
BEGIN
    CREATE TABLE inventory.inventory_snapshots (
        snapshot_id VARCHAR(30) NOT NULL PRIMARY KEY,
        snapshot_date DATE NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        item_type VARCHAR(20) NOT NULL,
        item_id VARCHAR(30) NOT NULL,
        stock_quantity DECIMAL(19,3) NOT NULL,
        average_unit_cost_lkr DECIMAL(19,6) NOT NULL,
        inventory_value_lkr DECIMAL(19,2) NOT NULL
    );
END;

IF OBJECT_ID(N'inventory.inventory_policies', N'U') IS NULL
BEGIN
    CREATE TABLE inventory.inventory_policies (
        policy_id VARCHAR(30) NOT NULL PRIMARY KEY,
        warehouse_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        preferred_supplier_id VARCHAR(30) NOT NULL,
        average_daily_demand DECIMAL(19,6) NOT NULL,
        daily_demand_std DECIMAL(19,6) NOT NULL,
        lead_time_days SMALLINT NOT NULL,
        target_service_level DECIMAL(12,8) NOT NULL,
        safety_stock DECIMAL(19,3) NOT NULL,
        reorder_point DECIMAL(19,3) NOT NULL,
        target_stock DECIMAL(19,3) NOT NULL,
        minimum_order_quantity DECIMAL(19,3) NOT NULL,
        coverage_days SMALLINT NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        effective_date DATE NOT NULL,
        policy_status VARCHAR(30) NOT NULL
    );
END;
GO

PRINT 'Inventory tables initialized.';
GO