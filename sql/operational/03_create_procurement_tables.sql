USE [IM_ERP];
GO

IF OBJECT_ID(N'procurement.purchase_requisitions', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.purchase_requisitions (
        pr_id VARCHAR(30) NOT NULL PRIMARY KEY,
        request_date DATE NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        requested_quantity DECIMAL(19,3) NOT NULL,
        required_date DATE NOT NULL,
        request_reason VARCHAR(100) NOT NULL,
        pr_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'procurement.purchase_orders', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.purchase_orders (
        po_id VARCHAR(30) NOT NULL PRIMARY KEY,
        supplier_id VARCHAR(30) NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        order_date DATE NOT NULL,
        expected_delivery_date DATE NOT NULL,
        currency CHAR(3) NOT NULL,
        exchange_rate DECIMAL(19,8) NOT NULL,
        order_amount DECIMAL(19,2) NOT NULL,
        order_amount_lkr DECIMAL(19,2) NOT NULL,
        payment_terms_days SMALLINT NOT NULL,
        po_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'procurement.purchase_order_items', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.purchase_order_items (
        po_item_id VARCHAR(30) NOT NULL PRIMARY KEY,
        po_id VARCHAR(30) NOT NULL,
        pr_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        ordered_quantity DECIMAL(19,3) NOT NULL,
        received_quantity DECIMAL(19,3) NOT NULL,
        accepted_quantity DECIMAL(19,3) NOT NULL,
        rejected_quantity DECIMAL(19,3) NOT NULL,
        outstanding_quantity DECIMAL(19,3) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        unit_price DECIMAL(19,6) NOT NULL,
        unit_price_lkr DECIMAL(19,6) NOT NULL,
        line_amount DECIMAL(19,2) NOT NULL,
        line_amount_lkr DECIMAL(19,2) NOT NULL,
        item_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'procurement.inbound_deliveries', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.inbound_deliveries (
        ibd_id VARCHAR(30) NOT NULL PRIMARY KEY,
        po_id VARCHAR(30) NOT NULL,
        supplier_id VARCHAR(30) NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        dispatch_date DATE NOT NULL,
        expected_delivery_date DATE NOT NULL,
        actual_delivery_date DATE NULL,
        delivery_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'procurement.goods_receipts', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.goods_receipts (
        grn_id VARCHAR(30) NOT NULL PRIMARY KEY,
        ibd_id VARCHAR(30) NOT NULL,
        warehouse_id VARCHAR(30) NOT NULL,
        receipt_date DATE NOT NULL,
        receipt_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'procurement.goods_receipt_items', N'U') IS NULL
BEGIN
    CREATE TABLE procurement.goods_receipt_items (
        grn_item_id VARCHAR(30) NOT NULL PRIMARY KEY,
        grn_id VARCHAR(30) NOT NULL,
        po_item_id VARCHAR(30) NOT NULL,
        material_id VARCHAR(30) NOT NULL,
        received_quantity DECIMAL(19,3) NOT NULL,
        accepted_quantity DECIMAL(19,3) NOT NULL,
        rejected_quantity DECIMAL(19,3) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        unit_cost_lkr DECIMAL(19,6) NOT NULL,
        received_value_lkr DECIMAL(19,2) NOT NULL,
        accepted_value_lkr DECIMAL(19,2) NOT NULL
    );
END;
GO

PRINT 'Procurement tables initialized.';
GO