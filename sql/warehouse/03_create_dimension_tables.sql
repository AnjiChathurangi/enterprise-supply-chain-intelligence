USE [IM_DW];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

-- Required session settings for filtered indexes

SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET ARITHABORT ON;
SET NUMERIC_ROUNDABORT OFF;


BEGIN TRY
    BEGIN TRANSACTION;

    -- =============================================
    -- 01. DATE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Date', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.[Date]
        (
            DateKey INT NOT NULL PRIMARY KEY,
            FullDate DATE NULL,
            DayOfMonth TINYINT NULL,
            DayOfWeek TINYINT NULL,
            DayName NVARCHAR(15) NULL,
            DayOfYear SMALLINT NULL,
            ISOWeekNumber TINYINT NULL,
            ISOWeekYear SMALLINT NULL,
            MonthNumber TINYINT NULL,
            MonthName NVARCHAR(15) NULL,
            MonthShortName NVARCHAR(3) NULL,
            YearMonth CHAR(7) NULL,
            YearMonthKey INT NULL,
            QuarterNumber TINYINT NULL,
            QuarterName VARCHAR(2) NULL,
            YearNumber SMALLINT NULL,
            IsWeekend BIT NULL,
            IsMonthStart BIT NULL,
            IsMonthEnd BIT NULL,
            IsQuarterEnd BIT NULL,
            IsYearEnd BIT NULL,
            MonthStartDate DATE NULL,
            MonthEndDate DATE NULL,
            MemberLabel NVARCHAR(30) NOT NULL,

            CONSTRAINT CK_DimDate_Key
            CHECK
            (
                (
                    DateKey IN (-1, -2, -3)
                    AND FullDate IS NULL
                )
                OR
                (
                    DateKey > 0
                    AND FullDate IS NOT NULL
                    AND DateKey =
                        CONVERT(INT,
                            CONVERT(CHAR(8), FullDate, 112))
                )
            )
        );

        CREATE UNIQUE INDEX UX_DimDate_FullDate
        ON dim.[Date](FullDate)
        WHERE FullDate IS NOT NULL;
    END;


    -- =============================================
    -- 02. FACTORY DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Factory', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Factory
        (
            FactoryKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            FactoryID VARCHAR(30) NOT NULL,
            FactoryName NVARCHAR(200) NOT NULL,
            Location NVARCHAR(100) NOT NULL,
            Country NVARCHAR(100) NOT NULL,
            NumberOfLines SMALLINT NULL,
            OperatingStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_DimFactory_BusinessKey
                UNIQUE (FactoryID)
        );
    END;


    -- =============================================
    -- 03. WAREHOUSE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Warehouse', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Warehouse
        (
            WarehouseKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            WarehouseID VARCHAR(30) NOT NULL,
            WarehouseName NVARCHAR(200) NOT NULL,
            WarehouseType VARCHAR(30) NOT NULL,
            FactoryID VARCHAR(30) NOT NULL,
            FactoryName NVARCHAR(200) NOT NULL,
            FactoryLocation NVARCHAR(100) NOT NULL,
            StorageCapacityM3 DECIMAL(19,3) NULL,
            OperatingStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_DimWarehouse_BusinessKey
                UNIQUE (WarehouseID)
        );
    END;


    -- =============================================
    -- 04. PRODUCTION LINE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.ProductionLine', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.ProductionLine
        (
            ProductionLineKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            LineID VARCHAR(30) NOT NULL,
            LineName NVARCHAR(200) NOT NULL,
            FactoryID VARCHAR(30) NOT NULL,
            FactoryName NVARCHAR(200) NOT NULL,
            WorkersPerShift SMALLINT NULL,
            ShiftsPerDay SMALLINT NULL,
            ShiftDurationMinutes DECIMAL(19,4) NULL,
            TargetEfficiency DECIMAL(12,8) NULL,
            BaselineDowntimeRate DECIMAL(12,8) NULL,
            OperatingStatus VARCHAR(30) NOT NULL,

            CONSTRAINT UQ_DimProductionLine_BusinessKey
                UNIQUE (LineID)
        );
    END;


    -- =============================================
    -- 05. SUPPLIER DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Supplier', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Supplier
        (
            SupplierKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            SupplierID VARCHAR(30) NOT NULL,
            SupplierName NVARCHAR(200) NOT NULL,
            Country NVARCHAR(100) NOT NULL,
            SupplierType VARCHAR(30) NOT NULL,
            CurrencyCode CHAR(3) NULL,
            StandardLeadTimeDays SMALLINT NULL,
            PaymentTermsDays SMALLINT NULL,
            DeliveryReliability DECIMAL(12,8) NULL,
            BaselineRejectionRate DECIMAL(12,8) NULL,
            SupplierRating CHAR(1) NULL,
            SupplierStatus VARCHAR(30) NOT NULL
        );
    END;


    -- =============================================
    -- 06. CUSTOMER DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Customer', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Customer
        (
            CustomerKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            CustomerID VARCHAR(30) NOT NULL,
            CustomerName NVARCHAR(200) NOT NULL,
            Country NVARCHAR(100) NOT NULL,
            MarketType VARCHAR(30) NOT NULL,
            CustomerSegment NVARCHAR(100) NOT NULL,
            CurrencyCode CHAR(3) NULL,
            PaymentTermsDays SMALLINT NULL,
            DemandWeight DECIMAL(19,8) NULL,
            CustomerStatus VARCHAR(30) NOT NULL
        );
    END;


    -- =============================================
    -- 07. PRODUCT DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Product', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Product
        (
            ProductKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ProductID VARCHAR(30) NOT NULL,
            SKU VARCHAR(50) NOT NULL,
            ProductName NVARCHAR(200) NOT NULL,
            ProductCategory NVARCHAR(100) NOT NULL,
            UnitOfMeasure VARCHAR(15) NULL,

            StandardSellingPriceLKR DECIMAL(19,6) NULL,
            StandardUnitCostLKR DECIMAL(19,6) NULL,
            StandardMaterialCostLKR DECIMAL(19,6) NULL,
            StandardLabourCostLKR DECIMAL(19,6) NULL,
            StandardOverheadCostLKR DECIMAL(19,6) NULL,

            IdealCycleTimeMinutes DECIMAL(12,6) NULL,
            DemandWeight DECIMAL(19,8) NULL,
            ProductStatus VARCHAR(30) NOT NULL
        );
    END;


    -- =============================================
    -- 08. MATERIAL DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Material', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Material
        (
            MaterialKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            MaterialID VARCHAR(30) NOT NULL,
            MaterialCode VARCHAR(50) NOT NULL,
            MaterialName NVARCHAR(200) NOT NULL,
            MaterialCategory NVARCHAR(100) NOT NULL,
            UnitOfMeasure VARCHAR(15) NULL,
            StandardUnitCostLKR DECIMAL(19,6) NULL,
            MinimumOrderQuantity DECIMAL(19,3) NULL,
            StandardLeadTimeDays SMALLINT NULL,
            MaterialStatus VARCHAR(30) NOT NULL
        );
    END;


    -- =============================================
    -- 09. UNIFIED ITEM DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Item', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Item
        (
            ItemKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ItemType VARCHAR(15) NOT NULL,
            ItemID VARCHAR(30) NOT NULL,
            ItemCode VARCHAR(50) NOT NULL,
            ItemName NVARCHAR(200) NOT NULL,
            ItemCategory NVARCHAR(100) NOT NULL,
            UnitOfMeasure VARCHAR(15) NULL,
            StandardUnitCostLKR DECIMAL(19,6) NULL,
            ItemStatus VARCHAR(30) NOT NULL,

            CONSTRAINT CK_DimItem_Type
            CHECK
            (
                (ItemKey > 0
                    AND ItemType IN ('MATERIAL', 'PRODUCT'))
                OR
                (ItemKey = -1 AND ItemType = 'UNKNOWN')
                OR
                (ItemKey = -2 AND ItemType = 'NA')
            )
        );
    END;


    -- =============================================
    -- 10. CURRENCY DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Currency', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Currency
        (
            CurrencyKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            CurrencyCode CHAR(3) NOT NULL UNIQUE,
            CurrencyName NVARCHAR(100) NOT NULL,
            IsBaseCurrency BIT NULL
        );
    END;


    -- =============================================
    -- 11. DEPARTMENT DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Department', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Department
        (
            DepartmentKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            DepartmentName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- 12. EXPENSE CATEGORY DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.ExpenseCategory', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.ExpenseCategory
        (
            ExpenseCategoryKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            ExpenseCategoryName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- 13. TRANSPORT MODE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.TransportMode', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.TransportMode
        (
            TransportModeKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            TransportModeName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- 14. MOVEMENT TYPE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.MovementType', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.MovementType
        (
            MovementTypeKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            MovementTypeCode VARCHAR(50)
                NOT NULL UNIQUE,

            Direction VARCHAR(3) NULL,

            CONSTRAINT CK_DimMovementType_Direction
                CHECK (Direction IN ('IN', 'OUT'))
        );
    END;


    -- =============================================
    -- 15. INSPECTION TYPE DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.InspectionType', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.InspectionType
        (
            InspectionTypeKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            InspectionTypeName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- 16. DEFECT CATEGORY DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.DefectCategory', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.DefectCategory
        (
            DefectCategoryKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            DefectCategoryName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- 17. GEOGRAPHY DIMENSION
    -- =============================================

    IF OBJECT_ID(N'dim.Geography', N'U') IS NULL
    BEGIN
        CREATE TABLE dim.Geography
        (
            GeographyKey INT IDENTITY(1,1)
                NOT NULL PRIMARY KEY,

            CountryName NVARCHAR(100)
                NOT NULL UNIQUE
        );
    END;


    -- =============================================
    -- COMMON BUSINESS DIMENSION METADATA
    -- =============================================

    DECLARE @BusinessDimensions TABLE
    (
        TableName SYSNAME PRIMARY KEY
    );

    INSERT INTO @BusinessDimensions
    VALUES
        ('Factory'),
        ('Warehouse'),
        ('ProductionLine'),
        ('Supplier'),
        ('Customer'),
        ('Product'),
        ('Material'),
        ('Item');

    DECLARE @TableName SYSNAME;
    DECLARE @SQL NVARCHAR(MAX);

    DECLARE metadata_cursor CURSOR LOCAL FAST_FORWARD
    FOR
        SELECT TableName
        FROM @BusinessDimensions;

    OPEN metadata_cursor;

    FETCH NEXT FROM metadata_cursor
    INTO @TableName;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF COL_LENGTH(
            N'dim.' + @TableName,
            N'SourceSystem'
        ) IS NULL
        BEGIN
            SET @SQL =
                N'ALTER TABLE dim.'
                + QUOTENAME(@TableName)
                + N' ADD
                    SourceSystem VARCHAR(30)
                        NOT NULL DEFAULT ''IM_ERP'',

                    CreatedAtUTC DATETIME2(3)
                        NOT NULL DEFAULT SYSUTCDATETIME(),

                    UpdatedAtUTC DATETIME2(3)
                        NOT NULL DEFAULT SYSUTCDATETIME(),

                    BatchID BIGINT NULL,

                    RowHash BINARY(32) NULL;';

            EXEC sys.sp_executesql @SQL;
        END;

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.foreign_keys
            WHERE parent_object_id =
                OBJECT_ID(N'dim.' + @TableName)
            AND name =
                N'FK_Dim' + @TableName + N'_Batch'
        )
        BEGIN
            SET @SQL =
                N'ALTER TABLE dim.'
                + QUOTENAME(@TableName)
                + N' WITH CHECK ADD CONSTRAINT '
                + QUOTENAME(
                    N'FK_Dim' + @TableName + N'_Batch'
                )
                + N' FOREIGN KEY (BatchID)
                    REFERENCES etl.BatchExecution(BatchID);';

            EXEC sys.sp_executesql @SQL;
        END;

        FETCH NEXT FROM metadata_cursor
        INTO @TableName;

    END;

    CLOSE metadata_cursor;
    DEALLOCATE metadata_cursor;


    -- =============================================
    -- SCD TYPE 2 METADATA AND INDEXES
    -- =============================================

    DECLARE @HistoricalDimensions TABLE
    (
        TableName SYSNAME PRIMARY KEY,
        BusinessKeyColumns NVARCHAR(200)
    );

    INSERT INTO @HistoricalDimensions
    VALUES
        ('Supplier', '[SupplierID]'),
        ('Customer', '[CustomerID]'),
        ('Product', '[ProductID]'),
        ('Material', '[MaterialID]'),
        ('Item', '[ItemType], [ItemID]');

    DECLARE @BusinessKeyColumns NVARCHAR(200);

    DECLARE scd_cursor CURSOR LOCAL FAST_FORWARD
    FOR
        SELECT TableName, BusinessKeyColumns
        FROM @HistoricalDimensions;

    OPEN scd_cursor;

    FETCH NEXT FROM scd_cursor
    INTO @TableName, @BusinessKeyColumns;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        IF COL_LENGTH(
            N'dim.' + @TableName,
            N'EffectiveFrom'
        ) IS NULL
        BEGIN
            SET @SQL =
                N'ALTER TABLE dim.'
                + QUOTENAME(@TableName)
                + N' ADD
                    EffectiveFrom DATETIME2(3) NOT NULL,
                    EffectiveTo DATETIME2(3) NOT NULL,
                    IsCurrent BIT NOT NULL,
                    VersionNumber INT NOT NULL;';

            EXEC sys.sp_executesql @SQL;
        END;


        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.check_constraints
            WHERE parent_object_id =
                OBJECT_ID(N'dim.' + @TableName)
            AND name =
                N'CK_Dim' + @TableName + N'_SCD'
        )
        BEGIN
            SET @SQL =
                N'ALTER TABLE dim.'
                + QUOTENAME(@TableName)
                + N' WITH CHECK ADD CONSTRAINT '
                + QUOTENAME(
                    N'CK_Dim' + @TableName + N'_SCD'
                )
                + N' CHECK
                (
                    EffectiveFrom < EffectiveTo
                    AND VersionNumber >= 1
                    AND
                    (
                        (
                            IsCurrent = 1
                            AND EffectiveTo =
                                ''9999-12-31T23:59:59.999''
                        )
                        OR
                        (
                            IsCurrent = 0
                            AND EffectiveTo <
                                ''9999-12-31T23:59:59.999''
                        )
                    )
                );';

            EXEC sys.sp_executesql @SQL;
        END;


        -- Enforce one current version per business key

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.indexes
            WHERE object_id =
                OBJECT_ID(N'dim.' + @TableName)
            AND name =
                N'UX_Dim' + @TableName + N'_Current'
        )
        BEGIN
            SET @SQL =
                N'CREATE UNIQUE INDEX '
                + QUOTENAME(
                    N'UX_Dim' + @TableName + N'_Current'
                )
                + N' ON dim.'
                + QUOTENAME(@TableName)
                + N' (' + @BusinessKeyColumns + N')
                    WHERE IsCurrent = 1;';

            EXEC sys.sp_executesql @SQL;
        END;


        -- Prevent duplicate version numbers

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.indexes
            WHERE object_id =
                OBJECT_ID(N'dim.' + @TableName)
            AND name =
                N'UX_Dim' + @TableName + N'_Version'
        )
        BEGIN
            SET @SQL =
                N'CREATE UNIQUE INDEX '
                + QUOTENAME(
                    N'UX_Dim' + @TableName + N'_Version'
                )
                + N' ON dim.'
                + QUOTENAME(@TableName)
                + N' ('
                + @BusinessKeyColumns
                + N', VersionNumber);';

            EXEC sys.sp_executesql @SQL;
        END;


        -- Support historical dimension key resolution

        IF NOT EXISTS
        (
            SELECT 1
            FROM sys.indexes
            WHERE object_id =
                OBJECT_ID(N'dim.' + @TableName)
            AND name =
                N'IX_Dim' + @TableName + N'_EffectivePeriod'
        )
        BEGIN
            SET @SQL =
                N'CREATE INDEX '
                + QUOTENAME(
                    N'IX_Dim' + @TableName + N'_EffectivePeriod'
                )
                + N' ON dim.'
                + QUOTENAME(@TableName)
                + N' ('
                + @BusinessKeyColumns
                + N', EffectiveFrom, EffectiveTo);';

            EXEC sys.sp_executesql @SQL;
        END;

        FETCH NEXT FROM scd_cursor
        INTO @TableName, @BusinessKeyColumns;

    END;

    CLOSE scd_cursor;
    DEALLOCATE scd_cursor;


    -- Verify expected dimension table count

    IF
    (
        SELECT COUNT(*)
        FROM sys.tables
        WHERE schema_id = SCHEMA_ID(N'dim')
    ) <> 17
    BEGIN
        THROW 50400,
            'Unexpected dimension table count.',
            1;
    END;

    COMMIT TRANSACTION;

    PRINT 'All 17 dimension tables created successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO

SELECT
    t.name AS DimensionTable,
    COUNT(c.column_id) AS ColumnCount

FROM sys.tables AS t

INNER JOIN sys.columns AS c
    ON t.object_id = c.object_id

WHERE t.schema_id = SCHEMA_ID(N'dim')

GROUP BY t.name
ORDER BY t.name;

GO