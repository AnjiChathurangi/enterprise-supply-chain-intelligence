USE [IM_ERP];
GO

CREATE OR ALTER PROCEDURE reporting.usp_update_supplier_material_price

    @SupplierMaterialID VARCHAR(30),

    @NewUnitPrice DECIMAL(19, 6),

    @ExchangeRate DECIMAL(19, 8),

    @ExpectedCurrentPrice DECIMAL(19, 6),

    @ExpectedCurrentPriceLKR DECIMAL(19, 6)

AS
BEGIN

    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @InitialTranCount INT = @@TRANCOUNT;

    DECLARE @SavepointCreated BIT = 0;

    DECLARE @OldUnitPrice DECIMAL(19, 6);

    DECLARE @OldUnitPriceLKR DECIMAL(19, 6);

    DECLARE @NewUnitPriceLKR DECIMAL(19, 6);

    DECLARE @Currency CHAR(3);

    DECLARE @SupplierStatus VARCHAR(30);

    DECLARE @RelationshipStatus VARCHAR(30);

    DECLARE @Updated BIT = 0;


    BEGIN TRY

        -- =====================================
        -- 1. Validate input parameters
        -- =====================================

        IF @SupplierMaterialID IS NULL
           OR LTRIM(RTRIM(@SupplierMaterialID)) = ''

            THROW 50100,
                'Supplier-material ID is required.',
                1;


        IF @NewUnitPrice IS NULL
           OR @NewUnitPrice <= 0

            THROW 50101,
                'New unit price must be positive.',
                1;


        IF @ExchangeRate IS NULL
           OR @ExchangeRate <= 0

            THROW 50102,
                'Exchange rate must be positive.',
                1;


        IF @ExpectedCurrentPrice IS NULL
           OR @ExpectedCurrentPriceLKR IS NULL
           OR @ExpectedCurrentPrice <= 0
           OR @ExpectedCurrentPriceLKR <= 0

            THROW 50103,
                'Valid expected current prices are required.',
                1;


        -- =====================================
        -- 2. Establish transaction ownership
        -- =====================================

        IF @InitialTranCount = 0

            BEGIN TRANSACTION;

        ELSE
        BEGIN

            SAVE TRANSACTION SupplierPriceSavepoint;

            SET @SavepointCreated = 1;

        END;


        -- =====================================
        -- 3. Retrieve and lock current records
        -- =====================================

        SELECT
            @OldUnitPrice = sm.unit_price,

            @OldUnitPriceLKR = sm.unit_price_lkr,

            @Currency = sm.currency,

            @RelationshipStatus =
                sm.supplier_material_status,

            @SupplierStatus = s.supplier_status

        FROM master.supplier_materials AS sm
            WITH (UPDLOCK, HOLDLOCK)

        INNER JOIN master.suppliers AS s
            WITH (HOLDLOCK)

            ON sm.supplier_id = s.supplier_id

        WHERE sm.supplier_material_id =
            @SupplierMaterialID;


        IF @OldUnitPrice IS NULL

            THROW 50104,
                'Supplier-material relationship does not exist.',
                1;


        IF @RelationshipStatus <> 'Active'

            THROW 50105,
                'Supplier-material relationship is not active.',
                1;


        IF @SupplierStatus <> 'Active'

            THROW 50106,
                'Supplier is not active.',
                1;


        -- =====================================
        -- 4. Validate currency conversion
        -- =====================================

        IF @Currency = 'LKR'
           AND @ExchangeRate <> 1

            THROW 50107,
                'LKR prices require an exchange rate of 1.',
                1;


        SET @NewUnitPriceLKR = TRY_CONVERT(

            DECIMAL(19, 6),

            @NewUnitPrice * @ExchangeRate

        );


        IF @NewUnitPriceLKR IS NULL
           OR @NewUnitPriceLKR <= 0

            THROW 50108,
                'Converted LKR price is outside the valid range.',
                1;


        -- =====================================
        -- 5. Optimistic concurrency validation
        -- =====================================

        IF @OldUnitPrice <> @ExpectedCurrentPrice

           OR @OldUnitPriceLKR
              <> @ExpectedCurrentPriceLKR

            THROW 50109,
                'Price has changed. Reload the current record.',
                1;


        -- =====================================
        -- 6. Update only when values differ
        -- =====================================

        IF @OldUnitPrice <> @NewUnitPrice

           OR @OldUnitPriceLKR <> @NewUnitPriceLKR

        BEGIN

            UPDATE master.supplier_materials

            SET
                unit_price = @NewUnitPrice,

                unit_price_lkr = @NewUnitPriceLKR

            WHERE supplier_material_id =
                @SupplierMaterialID;


            IF @@ROWCOUNT <> 1

                THROW 50110,
                    'Unexpected number of updated records.',
                    1;


            SET @Updated = 1;

        END;


        -- =====================================
        -- 7. Commit only owned transactions
        -- =====================================

        IF @InitialTranCount = 0

            COMMIT TRANSACTION;


        -- =====================================
        -- 8. Return operation result
        -- =====================================

        SELECT
            @SupplierMaterialID
                AS supplier_material_id,

            @Currency AS currency,

            @OldUnitPrice AS old_unit_price,

            @NewUnitPrice AS new_unit_price,

            @OldUnitPriceLKR AS old_unit_price_lkr,

            @NewUnitPriceLKR AS new_unit_price_lkr,

            @ExchangeRate AS exchange_rate,

            @NewUnitPriceLKR - @OldUnitPriceLKR
                AS price_change_lkr,

            @Updated AS updated,

            CASE

                WHEN @Updated = 1
                    THEN 'UPDATED'

                ELSE 'NO_CHANGE'

            END AS operation_status;


    END TRY

    BEGIN CATCH

        IF XACT_STATE() <> 0

        BEGIN

            IF @InitialTranCount = 0

                ROLLBACK TRANSACTION;

            ELSE IF XACT_STATE() = 1
                    AND @SavepointCreated = 1

                ROLLBACK TRANSACTION
                    SupplierPriceSavepoint;

        END;


        -- An uncommittable caller-owned transaction
        -- must be rolled back by the caller.

        THROW;

    END CATCH;

END;
GO

PRINT 'Transactional pricing procedure initialized.';
GO