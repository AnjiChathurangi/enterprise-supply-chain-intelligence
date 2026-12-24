USE [IM_ERP];
GO

IF OBJECT_ID(N'production.production_plans', N'U') IS NULL
BEGIN
    CREATE TABLE production.production_plans (
        plan_id VARCHAR(30) NOT NULL PRIMARY KEY,
        plan_date DATE NOT NULL,
        factory_id VARCHAR(30) NOT NULL,
        line_id VARCHAR(30) NOT NULL,
        product_id VARCHAR(30) NOT NULL,
        planned_quantity INT NOT NULL,
        planned_minutes DECIMAL(19,4) NOT NULL,
        plan_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'production.production_orders', N'U') IS NULL
BEGIN
    CREATE TABLE production.production_orders (
        production_order_id VARCHAR(30) NOT NULL PRIMARY KEY,
        plan_id VARCHAR(30) NOT NULL,
        production_date DATE NOT NULL,
        factory_id VARCHAR(30) NOT NULL,
        line_id VARCHAR(30) NOT NULL,
        product_id VARCHAR(30) NOT NULL,
        planned_quantity INT NOT NULL,
        produced_quantity INT NOT NULL,
        accepted_quantity INT NOT NULL,
        rejected_quantity INT NOT NULL,
        material_cost_lkr DECIMAL(19,2) NOT NULL,
        labour_cost_lkr DECIMAL(19,2) NOT NULL,
        overhead_cost_lkr DECIMAL(19,2) NOT NULL,
        total_production_cost_lkr DECIMAL(19,2) NOT NULL,
        actual_unit_cost_lkr DECIMAL(19,6) NULL,
        production_loss_lkr DECIMAL(19,2) NOT NULL,
        production_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'production.material_consumption', N'U') IS NULL
BEGIN
    CREATE TABLE production.material_consumption (
        consumption_id VARCHAR(30) NOT NULL PRIMARY KEY,
        production_order_id VARCHAR(30) NOT NULL,
        consumption_date DATE NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        consumed_quantity DECIMAL(19,3) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        unit_cost_lkr DECIMAL(19,6) NOT NULL,
        consumption_cost_lkr DECIMAL(19,2) NOT NULL
    );
END;

IF OBJECT_ID(N'production.production_operations', N'U') IS NULL
BEGIN
    CREATE TABLE production.production_operations (
        operation_id VARCHAR(30) NOT NULL PRIMARY KEY,
        production_order_id VARCHAR(30) NOT NULL,
        operation_date DATE NOT NULL,
        line_id VARCHAR(30) NOT NULL,
        operation_name VARCHAR(100) NOT NULL,
        planned_minutes DECIMAL(19,4) NOT NULL,
        downtime_minutes DECIMAL(19,4) NOT NULL,
        idle_minutes DECIMAL(19,4) NOT NULL,
        operating_minutes DECIMAL(19,4) NOT NULL,
        ideal_cycle_time_minutes DECIMAL(12,6) NOT NULL,
        produced_quantity INT NOT NULL,
        accepted_quantity INT NOT NULL,
        availability DECIMAL(12,8) NULL,
        performance DECIMAL(12,8) NULL,
        quality_rate DECIMAL(12,8) NULL,
        oee DECIMAL(12,8) NULL
    );
END;
GO

PRINT 'Production tables initialized.';
GO