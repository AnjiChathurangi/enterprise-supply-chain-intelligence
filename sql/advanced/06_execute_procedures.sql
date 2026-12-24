USE [IM_ERP];
GO

SET NOCOUNT ON;

-- =============================================
-- SP01: Supplier performance demonstrations
-- =============================================

EXEC reporting.usp_supplier_performance;
GO

EXEC reporting.usp_supplier_performance

    @StartDate = '20250101',
    @EndDate = '20251231',
    @SupplierID = 'SUP001';
GO

-- =============================================
-- SP02: Material replenishment demonstrations
-- =============================================

DECLARE @InventoryRecords INT;

EXEC reporting.usp_material_replenishment

    @WarehouseID = 'WH001',
    @OnlyReorderRequired = 1,
    @RecordCount = @InventoryRecords OUTPUT;

SELECT
    @InventoryRecords AS matching_inventory_positions;
GO

-- =============================================
-- SP03: Production performance demonstrations
-- =============================================

EXEC reporting.usp_production_performance;
GO

EXEC reporting.usp_production_performance

    @StartDate = '20250101',
    @EndDate = '20251231',
    @FactoryID = 'FAC001';
GO

-- =============================================
-- SP04: Customer performance demonstrations
-- =============================================

EXEC reporting.usp_customer_performance

    @StartDate = '20250101',
    @EndDate = '20251231',
    @Country = 'United States';
GO

EXEC reporting.usp_customer_performance

    @CustomerID = 'CUS001';
GO

-- =============================================
-- SP05: Financial performance demonstrations
-- =============================================

DECLARE @Profit DECIMAL(28, 2);

EXEC reporting.usp_financial_performance

    @OperatingProfit = @Profit OUTPUT;

SELECT
    @Profit AS operating_profit_output;
GO

EXEC reporting.usp_financial_performance

    @StartDate = '20250101',
    @EndDate = '20251231';
GO

PRINT 'Stored procedure demonstrations completed.';
GO