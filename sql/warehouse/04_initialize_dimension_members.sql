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

SET LANGUAGE us_english;
SET DATEFIRST 1;


BEGIN TRY

    BEGIN TRANSACTION;


    -- =============================================
    -- SPECIAL DATE MEMBERS
    -- =============================================

    INSERT INTO dim.[Date]
    (
        DateKey,
        MemberLabel
    )
    SELECT
        v.DateKey,
        v.MemberLabel
    FROM
    (
        VALUES
            (-1, N'Unknown'),
            (-2, N'Not Applicable'),
            (-3, N'Pending')
    ) AS v(DateKey, MemberLabel)

    WHERE NOT EXISTS
    (
        SELECT 1
        FROM dim.[Date] AS d
        WHERE d.DateKey = v.DateKey
    );


    -- =============================================
    -- SPECIAL BUSINESS DIMENSION MEMBERS
    -- =============================================

    DECLARE @Members TABLE
    (
        MemberKey INT PRIMARY KEY,
        BusinessID VARCHAR(30),
        MemberName NVARCHAR(30),
        ShortCode VARCHAR(15)
    );

    INSERT INTO @Members
    VALUES
        (-1, 'UNKNOWN', N'Unknown', 'UNKNOWN'),
        (-2, 'NA', N'Not Applicable', 'NA');

    DECLARE @MemberKey INT;
    DECLARE @BusinessID VARCHAR(30);
    DECLARE @MemberName NVARCHAR(30);
    DECLARE @ShortCode VARCHAR(15);

    DECLARE @EffectiveFrom DATETIME2(3) =
        '2023-01-01T00:00:00.000';

    DECLARE @EffectiveTo DATETIME2(3) =
        '9999-12-31T23:59:59.999';

    DECLARE member_cursor CURSOR LOCAL FAST_FORWARD
    FOR
        SELECT
            MemberKey,
            BusinessID,
            MemberName,
            ShortCode
        FROM @Members;

    OPEN member_cursor;

    FETCH NEXT FROM member_cursor
    INTO
        @MemberKey,
        @BusinessID,
        @MemberName,
        @ShortCode;

    WHILE @@FETCH_STATUS = 0
    BEGIN

        -- Factory

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Factory
            WHERE FactoryKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Factory ON;

            INSERT INTO dim.Factory
            (
                FactoryKey,
                FactoryID,
                FactoryName,
                Location,
                Country,
                OperatingStatus,
                SourceSystem
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM'
            );

            SET IDENTITY_INSERT dim.Factory OFF;
        END;


        -- Warehouse

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Warehouse
            WHERE WarehouseKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Warehouse ON;

            INSERT INTO dim.Warehouse
            (
                WarehouseKey,
                WarehouseID,
                WarehouseName,
                WarehouseType,
                FactoryID,
                FactoryName,
                FactoryLocation,
                OperatingStatus,
                SourceSystem
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @MemberName,
                @MemberName,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM'
            );

            SET IDENTITY_INSERT dim.Warehouse OFF;
        END;


        -- Production line

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.ProductionLine
            WHERE ProductionLineKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.ProductionLine ON;

            INSERT INTO dim.ProductionLine
            (
                ProductionLineKey,
                LineID,
                LineName,
                FactoryID,
                FactoryName,
                OperatingStatus,
                SourceSystem
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @MemberName,
                @BusinessID,
                @MemberName,
                @MemberName,
                'SYSTEM'
            );

            SET IDENTITY_INSERT dim.ProductionLine OFF;
        END;


        -- Supplier

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Supplier
            WHERE SupplierKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Supplier ON;

            INSERT INTO dim.Supplier
            (
                SupplierKey,
                SupplierID,
                SupplierName,
                Country,
                SupplierType,
                SupplierStatus,
                SourceSystem,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM',
                @EffectiveFrom,
                @EffectiveTo,
                1,
                1
            );

            SET IDENTITY_INSERT dim.Supplier OFF;
        END;


        -- Customer

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Customer
            WHERE CustomerKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Customer ON;

            INSERT INTO dim.Customer
            (
                CustomerKey,
                CustomerID,
                CustomerName,
                Country,
                MarketType,
                CustomerSegment,
                CustomerStatus,
                SourceSystem,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM',
                @EffectiveFrom,
                @EffectiveTo,
                1,
                1
            );

            SET IDENTITY_INSERT dim.Customer OFF;
        END;


        -- Product

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Product
            WHERE ProductKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Product ON;

            INSERT INTO dim.Product
            (
                ProductKey,
                ProductID,
                SKU,
                ProductName,
                ProductCategory,
                ProductStatus,
                SourceSystem,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM',
                @EffectiveFrom,
                @EffectiveTo,
                1,
                1
            );

            SET IDENTITY_INSERT dim.Product OFF;
        END;


        -- Material

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Material
            WHERE MaterialKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Material ON;

            INSERT INTO dim.Material
            (
                MaterialKey,
                MaterialID,
                MaterialCode,
                MaterialName,
                MaterialCategory,
                MaterialStatus,
                SourceSystem,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM',
                @EffectiveFrom,
                @EffectiveTo,
                1,
                1
            );

            SET IDENTITY_INSERT dim.Material OFF;
        END;


        -- Unified item

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Item
            WHERE ItemKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Item ON;

            INSERT INTO dim.Item
            (
                ItemKey,
                ItemType,
                ItemID,
                ItemCode,
                ItemName,
                ItemCategory,
                ItemStatus,
                SourceSystem,
                EffectiveFrom,
                EffectiveTo,
                IsCurrent,
                VersionNumber
            )
            VALUES
            (
                @MemberKey,
                @ShortCode,
                @BusinessID,
                @BusinessID,
                @MemberName,
                @MemberName,
                @MemberName,
                'SYSTEM',
                @EffectiveFrom,
                @EffectiveTo,
                1,
                1
            );

            SET IDENTITY_INSERT dim.Item OFF;
        END;


        -- Currency

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Currency
            WHERE CurrencyKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Currency ON;

            INSERT INTO dim.Currency
            (
                CurrencyKey,
                CurrencyCode,
                CurrencyName,
                IsBaseCurrency
            )
            VALUES
            (
                @MemberKey,
                CASE
                    WHEN @MemberKey = -1 THEN 'UNK'
                    ELSE 'N/A'
                END,
                @MemberName,
                NULL
            );

            SET IDENTITY_INSERT dim.Currency OFF;
        END;


        -- Department

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Department
            WHERE DepartmentKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Department ON;

            INSERT INTO dim.Department
            (
                DepartmentKey,
                DepartmentName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.Department OFF;
        END;


        -- Expense category

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.ExpenseCategory
            WHERE ExpenseCategoryKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.ExpenseCategory ON;

            INSERT INTO dim.ExpenseCategory
            (
                ExpenseCategoryKey,
                ExpenseCategoryName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.ExpenseCategory OFF;
        END;


        -- Transport mode

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.TransportMode
            WHERE TransportModeKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.TransportMode ON;

            INSERT INTO dim.TransportMode
            (
                TransportModeKey,
                TransportModeName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.TransportMode OFF;
        END;


        -- Movement type

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.MovementType
            WHERE MovementTypeKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.MovementType ON;

            INSERT INTO dim.MovementType
            (
                MovementTypeKey,
                MovementTypeCode,
                Direction
            )
            VALUES
            (
                @MemberKey,
                @BusinessID,
                NULL
            );

            SET IDENTITY_INSERT dim.MovementType OFF;
        END;


        -- Inspection type

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.InspectionType
            WHERE InspectionTypeKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.InspectionType ON;

            INSERT INTO dim.InspectionType
            (
                InspectionTypeKey,
                InspectionTypeName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.InspectionType OFF;
        END;


        -- Defect category

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.DefectCategory
            WHERE DefectCategoryKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.DefectCategory ON;

            INSERT INTO dim.DefectCategory
            (
                DefectCategoryKey,
                DefectCategoryName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.DefectCategory OFF;
        END;


        -- Geography

        IF NOT EXISTS
        (
            SELECT 1 FROM dim.Geography
            WHERE GeographyKey = @MemberKey
        )
        BEGIN
            SET IDENTITY_INSERT dim.Geography ON;

            INSERT INTO dim.Geography
            (
                GeographyKey,
                CountryName
            )
            VALUES (@MemberKey, @MemberName);

            SET IDENTITY_INSERT dim.Geography OFF;
        END;


        FETCH NEXT FROM member_cursor
        INTO
            @MemberKey,
            @BusinessID,
            @MemberName,
            @ShortCode;

    END;

    CLOSE member_cursor;
    DEALLOCATE member_cursor;


    -- =============================================
    -- GENERATE CALENDAR DIMENSION
    -- =============================================

    DECLARE @StartDate DATE = '2023-01-01';
    DECLARE @EndDate DATE = '2030-12-31';

    ;WITH Calendar AS
    (
        SELECT
            DATEADD(DAY, value, @StartDate) AS FullDate

        FROM GENERATE_SERIES
        (
            0,
            DATEDIFF(DAY, @StartDate, @EndDate),
            1
        )
    )

    INSERT INTO dim.[Date]
    (
        DateKey,
        FullDate,
        DayOfMonth,
        DayOfWeek,
        DayName,
        DayOfYear,
        ISOWeekNumber,
        ISOWeekYear,
        MonthNumber,
        MonthName,
        MonthShortName,
        YearMonth,
        YearMonthKey,
        QuarterNumber,
        QuarterName,
        YearNumber,
        IsWeekend,
        IsMonthStart,
        IsMonthEnd,
        IsQuarterEnd,
        IsYearEnd,
        MonthStartDate,
        MonthEndDate,
        MemberLabel
    )

    SELECT
        CONVERT(INT,
            CONVERT(CHAR(8), c.FullDate, 112)),

        c.FullDate,

        DAY(c.FullDate),

        DATEPART(WEEKDAY, c.FullDate),

        DATENAME(WEEKDAY, c.FullDate),

        DATEPART(DAYOFYEAR, c.FullDate),

        DATEPART(ISO_WEEK, c.FullDate),

        YEAR(
            DATEADD(
                DAY,
                4 - DATEPART(WEEKDAY, c.FullDate),
                c.FullDate
            )
        ),

        MONTH(c.FullDate),

        DATENAME(MONTH, c.FullDate),

        LEFT(DATENAME(MONTH, c.FullDate), 3),

        CONVERT(CHAR(7), c.FullDate, 120),

        YEAR(c.FullDate) * 100 + MONTH(c.FullDate),

        DATEPART(QUARTER, c.FullDate),

        CONCAT('Q', DATEPART(QUARTER, c.FullDate)),

        YEAR(c.FullDate),

        CASE
            WHEN DATEPART(WEEKDAY, c.FullDate) IN (6, 7)
                THEN 1
            ELSE 0
        END,

        CASE
            WHEN DAY(c.FullDate) = 1 THEN 1
            ELSE 0
        END,

        CASE
            WHEN c.FullDate = EOMONTH(c.FullDate) THEN 1
            ELSE 0
        END,

        CASE
            WHEN MONTH(c.FullDate) IN (3, 6, 9, 12)
                AND c.FullDate = EOMONTH(c.FullDate)
                THEN 1
            ELSE 0
        END,

        CASE
            WHEN MONTH(c.FullDate) = 12
                AND DAY(c.FullDate) = 31
                THEN 1
            ELSE 0
        END,

        DATEFROMPARTS(
            YEAR(c.FullDate),
            MONTH(c.FullDate),
            1
        ),

        EOMONTH(c.FullDate),

        CONVERT(CHAR(10), c.FullDate, 23)

    FROM Calendar AS c

    WHERE NOT EXISTS
    (
        SELECT 1
        FROM dim.[Date] AS d
        WHERE d.FullDate = c.FullDate
    );


    -- Validate calendar coverage

    IF
    (
        SELECT COUNT(*)
        FROM dim.[Date]
        WHERE FullDate BETWEEN @StartDate AND @EndDate
    )
    <> DATEDIFF(DAY, @StartDate, @EndDate) + 1
    BEGIN
        THROW 50401,
            'Date dimension calendar coverage failed.',
            1;
    END;


    COMMIT TRANSACTION;

    PRINT 'Dimension special members initialized.';
    PRINT 'Calendar dimension generated successfully.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO


-- =============================================
-- INITIALIZATION SUMMARY
-- =============================================

SELECT
    t.name AS DimensionTable,
    SUM(p.rows) AS RecordCount

FROM sys.tables AS t

INNER JOIN sys.partitions AS p
    ON t.object_id = p.object_id

WHERE t.schema_id = SCHEMA_ID(N'dim')
AND p.index_id IN (0, 1)

GROUP BY t.name
ORDER BY t.name;


SELECT
    MIN(FullDate) AS CalendarStart,
    MAX(FullDate) AS CalendarEnd,
    COUNT(FullDate) AS CalendarRecords,
    SUM(
        CASE WHEN DateKey < 0 THEN 1 ELSE 0 END
    ) AS SpecialMembers,
    COUNT(*) AS TotalRecords

FROM dim.[Date];

GO