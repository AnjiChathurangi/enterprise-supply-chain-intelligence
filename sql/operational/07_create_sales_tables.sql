USE [IM_ERP];
GO

IF OBJECT_ID(N'sales.sales_orders', N'U') IS NULL
BEGIN
    CREATE TABLE sales.sales_orders (
        so_id VARCHAR(30) NOT NULL PRIMARY KEY,
        customer_id VARCHAR(30) NOT NULL,
        order_date DATE NOT NULL,
        requested_delivery_date DATE NOT NULL,
        currency CHAR(3) NOT NULL,
        exchange_rate DECIMAL(19,8) NOT NULL,
        order_amount DECIMAL(19,2) NOT NULL,
        order_amount_lkr DECIMAL(19,2) NOT NULL,
        payment_terms_days SMALLINT NOT NULL,
        sales_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'sales.sales_order_items', N'U') IS NULL
BEGIN
    CREATE TABLE sales.sales_order_items (
        sales_order_item_id VARCHAR(30) NOT NULL PRIMARY KEY,
        so_id VARCHAR(30) NOT NULL,
        product_id VARCHAR(30) NOT NULL,
        ordered_quantity INT NOT NULL,
        dispatched_quantity INT NOT NULL,
        delivered_quantity INT NOT NULL,
        outstanding_quantity INT NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        unit_price DECIMAL(19,6) NOT NULL,
        discount_rate DECIMAL(12,8) NOT NULL,
        net_unit_price DECIMAL(19,6) NOT NULL,
        line_amount DECIMAL(19,2) NOT NULL,
        line_amount_lkr DECIMAL(19,2) NOT NULL,
        item_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'sales.sales_invoices', N'U') IS NULL
BEGIN
    CREATE TABLE sales.sales_invoices (
        invoice_id VARCHAR(30) NOT NULL PRIMARY KEY,
        obd_id VARCHAR(30) NOT NULL,
        so_id VARCHAR(30) NOT NULL,
        customer_id VARCHAR(30) NOT NULL,
        invoice_date DATE NOT NULL,
        payment_due_date DATE NOT NULL,
        currency CHAR(3) NOT NULL,
        exchange_rate DECIMAL(19,8) NOT NULL,
        invoiced_quantity INT NOT NULL,
        invoice_amount DECIMAL(19,2) NOT NULL,
        revenue_lkr DECIMAL(19,2) NOT NULL,
        cogs_lkr DECIMAL(19,2) NOT NULL,
        gross_profit_lkr DECIMAL(19,2) NOT NULL,
        invoice_status VARCHAR(30) NOT NULL
    );
END;
GO

PRINT 'Sales tables initialized.';
GO