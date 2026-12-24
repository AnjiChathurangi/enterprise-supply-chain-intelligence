USE [IM_ERP];
GO

IF OBJECT_ID(N'logistics.outbound_deliveries', N'U') IS NULL
BEGIN
    CREATE TABLE logistics.outbound_deliveries (
        obd_id VARCHAR(30) NOT NULL PRIMARY KEY,
        so_id VARCHAR(30) NOT NULL,
        customer_id VARCHAR(30) NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        dispatch_date DATE NOT NULL,
        requested_delivery_date DATE NOT NULL,
        delivery_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'logistics.outbound_delivery_items', N'U') IS NULL
BEGIN
    CREATE TABLE logistics.outbound_delivery_items (
        obd_item_id VARCHAR(30) NOT NULL PRIMARY KEY,
        obd_id VARCHAR(30) NOT NULL,
        sales_order_item_id VARCHAR(30) NOT NULL,
        product_id VARCHAR(30) NOT NULL,
        dispatched_quantity INT NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        unit_cost_lkr DECIMAL(19,6) NOT NULL,
        cogs_lkr DECIMAL(19,2) NOT NULL
    );
END;

IF OBJECT_ID(N'logistics.shipments', N'U') IS NULL
BEGIN
    CREATE TABLE logistics.shipments (
        shipment_id VARCHAR(30) NOT NULL PRIMARY KEY,
        obd_id VARCHAR(30) NOT NULL,
        transport_mode VARCHAR(30) NOT NULL,
        destination_country NVARCHAR(100) NOT NULL,
        shipment_date DATE NOT NULL,
        expected_arrival_date DATE NOT NULL,
        actual_arrival_date DATE NULL,
        freight_cost_lkr DECIMAL(19,2) NOT NULL,
        shipment_status VARCHAR(30) NOT NULL
    );
END;
GO

PRINT 'Logistics tables initialized.';
GO