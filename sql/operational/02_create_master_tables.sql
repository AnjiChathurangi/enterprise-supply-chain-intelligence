USE [IM_ERP];
GO

IF OBJECT_ID(N'master.factories', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[factories] (
        factory_id VARCHAR(30) NOT NULL PRIMARY KEY,
        factory_name NVARCHAR(150) NOT NULL,
        location NVARCHAR(100) NOT NULL,
        number_of_lines SMALLINT NOT NULL,
        country NVARCHAR(100) NOT NULL,
        operating_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.warehouses', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[warehouses] (
        warehouse_id VARCHAR(30) NOT NULL PRIMARY KEY,
        factory_id VARCHAR(30) NOT NULL,
        warehouse_name NVARCHAR(150) NOT NULL,
        warehouse_type VARCHAR(30) NOT NULL,
        storage_capacity_m3 DECIMAL(19,3) NOT NULL,
        operating_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.production_lines', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[production_lines] (
        line_id VARCHAR(30) NOT NULL PRIMARY KEY,
        factory_id VARCHAR(30) NOT NULL,
        line_name NVARCHAR(100) NOT NULL,
        workers_per_shift SMALLINT NOT NULL,
        shifts_per_day SMALLINT NOT NULL,
        shift_duration_minutes INT NOT NULL,
        target_efficiency DECIMAL(12,8) NOT NULL,
        baseline_downtime_rate DECIMAL(12,8) NOT NULL,
        operating_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.suppliers', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[suppliers] (
        supplier_id VARCHAR(30) NOT NULL PRIMARY KEY,
        supplier_name NVARCHAR(200) NOT NULL,
        country NVARCHAR(100) NOT NULL,
        supplier_type VARCHAR(30) NOT NULL,
        currency CHAR(3) NOT NULL,
        standard_lead_time_days SMALLINT NOT NULL,
        payment_terms_days SMALLINT NOT NULL,
        delivery_reliability DECIMAL(12,8) NOT NULL,
        baseline_rejection_rate DECIMAL(12,8) NOT NULL,
        supplier_rating CHAR(1) NOT NULL,
        supplier_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.customers', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[customers] (
        customer_id VARCHAR(30) NOT NULL PRIMARY KEY,
        customer_name NVARCHAR(200) NOT NULL,
        country NVARCHAR(100) NOT NULL,
        market_type VARCHAR(30) NOT NULL,
        customer_segment VARCHAR(50) NOT NULL,
        currency CHAR(3) NOT NULL,
        payment_terms_days SMALLINT NOT NULL,
        demand_weight DECIMAL(19,8) NOT NULL,
        customer_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.products', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[products] (
        product_id VARCHAR(30) NOT NULL PRIMARY KEY,
        sku VARCHAR(50) NOT NULL,
        product_name NVARCHAR(200) NOT NULL,
        product_category VARCHAR(50) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        standard_selling_price_lkr DECIMAL(19,2) NOT NULL,
        standard_unit_cost_lkr DECIMAL(19,2) NOT NULL,
        ideal_cycle_time_minutes DECIMAL(12,6) NOT NULL,
        demand_weight DECIMAL(19,8) NOT NULL,
        product_status VARCHAR(30) NOT NULL,
        standard_material_cost_lkr DECIMAL(19,2) NOT NULL,
        standard_labour_cost_lkr DECIMAL(19,2) NOT NULL,
        standard_overhead_cost_lkr DECIMAL(19,2) NOT NULL
    );
END;

IF OBJECT_ID(N'master.materials', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[materials] (
        material_id VARCHAR(30) NOT NULL PRIMARY KEY,
        material_code VARCHAR(50) NOT NULL,
        material_name NVARCHAR(200) NOT NULL,
        material_category VARCHAR(50) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        standard_unit_cost_lkr DECIMAL(19,6) NOT NULL,
        minimum_order_quantity DECIMAL(19,3) NOT NULL,
        standard_lead_time_days SMALLINT NOT NULL,
        material_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.supplier_materials', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[supplier_materials] (
        supplier_material_id VARCHAR(30) NOT NULL PRIMARY KEY,
        supplier_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        unit_price DECIMAL(19,6) NOT NULL,
        currency CHAR(3) NOT NULL,
        unit_price_lkr DECIMAL(19,6) NOT NULL,
        lead_time_days SMALLINT NOT NULL,
        minimum_order_quantity DECIMAL(19,3) NOT NULL,
        is_preferred_supplier BIT NOT NULL,
        supplier_material_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'master.bill_of_materials', N'U') IS NULL
BEGIN
    CREATE TABLE [master].[bill_of_materials] (
        bom_id VARCHAR(30) NOT NULL PRIMARY KEY,
        product_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        quantity_per_unit DECIMAL(19,6) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        wastage_rate DECIMAL(12,8) NOT NULL,
        gross_quantity_per_unit DECIMAL(19,6) NOT NULL,
        standard_material_cost_lkr DECIMAL(19,6) NOT NULL,
        bom_version VARCHAR(30) NOT NULL,
        bom_status VARCHAR(30) NOT NULL
    );
END;
GO

PRINT 'Master data tables initialized.';
GO