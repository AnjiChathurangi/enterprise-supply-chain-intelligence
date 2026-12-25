USE [IM_DW];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;


BEGIN TRY

    BEGIN TRANSACTION;


    -- ==================================================
    -- 01. SUPPLIER MATERIAL REFERENCE
    -- Grain: One supplier-material relationship
    -- ==================================================

    IF OBJECT_ID(N'ref.SupplierMaterial', N'U') IS NULL
    BEGIN

        CREATE TABLE ref.SupplierMaterial
        (
            SupplierMaterialKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            SupplierMaterialID VARCHAR(30) NOT NULL,

            SupplierKey INT NOT NULL,
            MaterialKey INT NOT NULL,
            CurrencyKey INT NOT NULL,

            UnitPrice DECIMAL(19,6) NOT NULL,
            UnitPriceLKR DECIMAL(19,6) NOT NULL,

            LeadTimeDays SMALLINT NOT NULL,
            MinimumOrderQuantity DECIMAL(19,3) NOT NULL,

            IsPreferredSupplier BIT NOT NULL,
            SupplierMaterialStatus VARCHAR(30) NOT NULL,

            BatchID BIGINT NOT NULL,

            CreatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            UpdatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            CONSTRAINT UQ_RefSupplierMaterial_SourceID
                UNIQUE (SupplierMaterialID),

            CONSTRAINT UQ_RefSupplierMaterial_Grain
                UNIQUE (SupplierKey, MaterialKey),

            CONSTRAINT FK_RefSupplierMaterial_SupplierKey
                FOREIGN KEY (SupplierKey)
                REFERENCES dim.Supplier(SupplierKey),

            CONSTRAINT FK_RefSupplierMaterial_MaterialKey
                FOREIGN KEY (MaterialKey)
                REFERENCES dim.Material(MaterialKey),

            CONSTRAINT FK_RefSupplierMaterial_CurrencyKey
                FOREIGN KEY (CurrencyKey)
                REFERENCES dim.Currency(CurrencyKey),

            CONSTRAINT FK_RefSupplierMaterial_BatchID
                FOREIGN KEY (BatchID)
                REFERENCES etl.BatchExecution(BatchID)
        );

    END;


    -- ==================================================
    -- 02. BILL OF MATERIALS REFERENCE
    -- Grain: One product-material BOM component/version
    -- ==================================================

    IF OBJECT_ID(N'ref.BillOfMaterials', N'U') IS NULL
    BEGIN

        CREATE TABLE ref.BillOfMaterials
        (
            BOMKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            BOMID VARCHAR(30) NOT NULL,

            ProductKey INT NOT NULL,
            MaterialKey INT NOT NULL,

            QuantityPerUnit DECIMAL(19,6) NOT NULL,
            UnitOfMeasure VARCHAR(15) NOT NULL,

            WastageRate DECIMAL(12,8) NOT NULL,
            GrossQuantityPerUnit DECIMAL(19,6) NOT NULL,

            StandardMaterialCostLKR DECIMAL(19,6) NOT NULL,

            BOMVersion VARCHAR(30) NOT NULL,
            BOMStatus VARCHAR(30) NOT NULL,

            BatchID BIGINT NOT NULL,

            CreatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            UpdatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            CONSTRAINT UQ_RefBillOfMaterials_SourceID
                UNIQUE (BOMID),

            CONSTRAINT UQ_RefBillOfMaterials_Grain
                UNIQUE
                (
                    ProductKey,
                    MaterialKey,
                    BOMVersion
                ),

            CONSTRAINT FK_RefBillOfMaterials_ProductKey
                FOREIGN KEY (ProductKey)
                REFERENCES dim.Product(ProductKey),

            CONSTRAINT FK_RefBillOfMaterials_MaterialKey
                FOREIGN KEY (MaterialKey)
                REFERENCES dim.Material(MaterialKey),

            CONSTRAINT FK_RefBillOfMaterials_BatchID
                FOREIGN KEY (BatchID)
                REFERENCES etl.BatchExecution(BatchID)
        );

    END;


    -- ==================================================
    -- 03. EXCHANGE RATE REFERENCE
    -- Grain: Date + currency + base currency + rate type
    -- ==================================================

    IF OBJECT_ID(N'ref.ExchangeRate', N'U') IS NULL
    BEGIN

        CREATE TABLE ref.ExchangeRate
        (
            ExchangeRateKey BIGINT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ExchangeRateID VARCHAR(30) NOT NULL,

            RateDateKey INT NOT NULL,
            CurrencyKey INT NOT NULL,
            BaseCurrencyKey INT NOT NULL,

            ExchangeRate DECIMAL(19,8) NOT NULL,

            RateType VARCHAR(30) NOT NULL,

            BatchID BIGINT NOT NULL,

            CreatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            UpdatedAtUTC DATETIME2(3)
                NOT NULL DEFAULT SYSUTCDATETIME(),

            CONSTRAINT UQ_RefExchangeRate_SourceID
                UNIQUE (ExchangeRateID),

            CONSTRAINT UQ_RefExchangeRate_Grain
                UNIQUE
                (
                    RateDateKey,
                    CurrencyKey,
                    BaseCurrencyKey,
                    RateType
                ),

            CONSTRAINT FK_RefExchangeRate_RateDateKey
                FOREIGN KEY (RateDateKey)
                REFERENCES dim.[Date](DateKey),

            CONSTRAINT FK_RefExchangeRate_CurrencyKey
                FOREIGN KEY (CurrencyKey)
                REFERENCES dim.Currency(CurrencyKey),

            CONSTRAINT FK_RefExchangeRate_BaseCurrencyKey
                FOREIGN KEY (BaseCurrencyKey)
                REFERENCES dim.Currency(CurrencyKey),

            CONSTRAINT FK_RefExchangeRate_BatchID
                FOREIGN KEY (BatchID)
                REFERENCES etl.BatchExecution(BatchID)
        );

    END;


    -- ==================================================
    -- STRUCTURE VALIDATION
    -- ==================================================

    IF
    (
        SELECT COUNT(*)
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID(N'ref')
    ) <> 3
    BEGIN

        THROW 50502,
            'Unexpected reference table count.',
            1;

    END;


    IF EXISTS
    (
        SELECT 1
        FROM sys.foreign_keys

        WHERE SCHEMA_NAME(schema_id) = N'ref'

        AND
        (
            is_disabled = 1
            OR is_not_trusted = 1
        )
    )
    BEGIN

        THROW 50503,
            'Reference foreign key validation failed.',
            1;

    END;


    COMMIT TRANSACTION;

    PRINT 'All three reference tables created successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO


SELECT
    t.name AS ReferenceTable,
    COUNT(c.column_id) AS ColumnCount

FROM sys.tables AS t

INNER JOIN sys.columns AS c
    ON t.object_id = c.object_id

WHERE t.schema_id = SCHEMA_ID(N'ref')

GROUP BY t.name
ORDER BY t.name;


SELECT
    COUNT(*) AS ReferenceTableCount

FROM sys.tables

WHERE schema_id = SCHEMA_ID(N'ref');


SELECT
    COUNT(*) AS ReferenceForeignKeyCount

FROM sys.foreign_keys

WHERE SCHEMA_NAME(schema_id) = N'ref';

GO