USE [IM_ERP];
GO

IF OBJECT_ID(N'finance.exchange_rates', N'U') IS NULL
BEGIN
    CREATE TABLE finance.exchange_rates (
        exchange_rate_id VARCHAR(30) NOT NULL PRIMARY KEY,
        rate_date DATE NOT NULL,
        currency_code CHAR(3) NOT NULL,
        base_currency CHAR(3) NOT NULL,
        exchange_rate DECIMAL(19,8) NOT NULL,
        rate_type VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'finance.department_budgets', N'U') IS NULL
BEGIN
    CREATE TABLE finance.department_budgets (
        budget_id VARCHAR(30) NOT NULL PRIMARY KEY,
        factory_id VARCHAR(30) NOT NULL,
        department NVARCHAR(100) NOT NULL,
        expense_category NVARCHAR(100) NOT NULL,
        budget_month DATE NOT NULL,
        fiscal_year SMALLINT NOT NULL,
        budget_amount_lkr DECIMAL(19,2) NOT NULL,
        currency CHAR(3) NOT NULL,
        budget_version VARCHAR(30) NOT NULL,
        budget_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'finance.operating_expenses', N'U') IS NULL
BEGIN
    CREATE TABLE finance.operating_expenses (
        expense_id VARCHAR(30) NOT NULL PRIMARY KEY,
        budget_id VARCHAR(30) NOT NULL,
        factory_id VARCHAR(30) NOT NULL,
        department NVARCHAR(100) NOT NULL,
        expense_category NVARCHAR(100) NOT NULL,
        expense_date DATE NOT NULL,
        expense_amount_lkr DECIMAL(19,2) NOT NULL,
        currency CHAR(3) NOT NULL,
        expense_status VARCHAR(30) NOT NULL
    );
END;
GO

PRINT 'Finance tables initialized.';
GO