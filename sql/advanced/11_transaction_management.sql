USE [IM_ERP];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

-- =============================================
-- TX01: Successful transaction commit
-- =============================================

DROP TABLE IF EXISTS #TransactionDemo;

CREATE TABLE #TransactionDemo
(
    record_id INT PRIMARY KEY,

    amount DECIMAL(19, 2) NOT NULL
        CHECK (amount > 0)
);

BEGIN TRANSACTION;

INSERT INTO #TransactionDemo
VALUES (1, 500);

COMMIT TRANSACTION;

SELECT
    record_id,
    amount,
    @@TRANCOUNT AS transaction_count,
    XACT_STATE() AS transaction_state

FROM #TransactionDemo;

GO


-- =============================================
-- TX02: Complete transaction rollback
-- =============================================

BEGIN TRANSACTION;

UPDATE #TransactionDemo

SET amount = 750

WHERE record_id = 1;


ROLLBACK TRANSACTION;


SELECT
    record_id,
    amount,

    CASE
        WHEN amount = 500 THEN 'PASS'
        ELSE 'FAIL'
    END AS rollback_status

FROM #TransactionDemo;

GO


-- =============================================
-- TX03: Partial rollback using savepoints
-- =============================================

BEGIN TRANSACTION;

UPDATE #TransactionDemo

SET amount = 600

WHERE record_id = 1;


SAVE TRANSACTION PriceCheckpoint;


UPDATE #TransactionDemo

SET amount = 900

WHERE record_id = 1;


ROLLBACK TRANSACTION PriceCheckpoint;


SELECT
    record_id,
    amount,

    @@TRANCOUNT AS active_transactions,

    XACT_STATE() AS transaction_state

FROM #TransactionDemo;


COMMIT TRANSACTION;


IF
(
    SELECT amount
    FROM #TransactionDemo
    WHERE record_id = 1
) <> 600

    THROW 50120,
        'Savepoint demonstration failed.',
        1;


PRINT 'Savepoint reconciliation: PASS';

GO


-- =============================================
-- TX04: Nested transaction behavior
-- =============================================

BEGIN TRANSACTION;

UPDATE #TransactionDemo

SET amount = 700

WHERE record_id = 1;


BEGIN TRANSACTION;

UPDATE #TransactionDemo

SET amount = 800

WHERE record_id = 1;


COMMIT TRANSACTION;


SELECT
    amount,

    @@TRANCOUNT AS remaining_transactions

FROM #TransactionDemo;


ROLLBACK TRANSACTION;


SELECT
    amount,

    @@TRANCOUNT AS remaining_transactions,

    CASE
        WHEN amount = 600 THEN 'PASS'
        ELSE 'FAIL'
    END AS nested_rollback_status

FROM #TransactionDemo;

GO


-- =============================================
-- TX05: Runtime error and transaction recovery
-- =============================================

SET XACT_ABORT ON;

BEGIN TRY

    BEGIN TRANSACTION;


    UPDATE #TransactionDemo

    SET amount = 1000

    WHERE record_id = 1;


    -- Deliberately violate the CHECK constraint.

    UPDATE #TransactionDemo

    SET amount = -100

    WHERE record_id = 1;


    COMMIT TRANSACTION;

END TRY

BEGIN CATCH

    SELECT
        ERROR_NUMBER() AS error_number,

        ERROR_MESSAGE() AS error_message,

        ERROR_LINE() AS error_line,

        XACT_STATE() AS transaction_state,

        @@TRANCOUNT AS transaction_count;


    IF XACT_STATE() <> 0

        ROLLBACK TRANSACTION;


    IF ERROR_NUMBER() <> 547

        THROW;

END CATCH;


IF
(
    SELECT amount
    FROM #TransactionDemo
    WHERE record_id = 1
) <> 600

    THROW 50121,
        'Error recovery demonstration failed.',
        1;


SELECT
    amount,

    XACT_STATE() AS transaction_state,

    'PASS' AS error_recovery_status

FROM #TransactionDemo;

GO


-- =============================================
-- TX06: Transactional pricing and audit logging
-- =============================================

DECLARE @RelationshipID VARCHAR(30);

DECLARE @OldPrice DECIMAL(19, 6);

DECLARE @OldPriceLKR DECIMAL(19, 6);

DECLARE @NewPrice DECIMAL(19, 6);

DECLARE @AuditBefore BIGINT;


SELECT TOP (1)

    @RelationshipID = sm.supplier_material_id,

    @OldPrice = sm.unit_price,

    @OldPriceLKR = sm.unit_price_lkr

FROM master.supplier_materials AS sm

INNER JOIN master.suppliers AS s
    ON sm.supplier_id = s.supplier_id

WHERE sm.currency = 'LKR'

  AND sm.supplier_material_status = 'Active'

  AND s.supplier_status = 'Active'

ORDER BY sm.supplier_material_id;


IF @RelationshipID IS NULL

    THROW 50122,
        'No eligible domestic relationship found.',
        1;


SET @NewPrice = @OldPrice * 1.10;


SELECT @AuditBefore = COUNT_BIG(*)

FROM audit.supplier_material_history

WHERE supplier_material_id = @RelationshipID;


BEGIN TRY

    BEGIN TRANSACTION;


    EXEC reporting.usp_update_supplier_material_price

        @SupplierMaterialID = @RelationshipID,

        @NewUnitPrice = @NewPrice,

        @ExchangeRate = 1,

        @ExpectedCurrentPrice = @OldPrice,

        @ExpectedCurrentPriceLKR = @OldPriceLKR;


    SELECT TOP (1) *

    FROM audit.vw_supplier_material_changes

    WHERE supplier_material_id = @RelationshipID

    ORDER BY audit_id DESC;


    IF
    (
        SELECT COUNT_BIG(*)

        FROM audit.supplier_material_history

        WHERE supplier_material_id = @RelationshipID

    ) <> @AuditBefore + 1

        THROW 50123,
            'Expected audit event was not created.',
            1;


    ROLLBACK TRANSACTION;


    IF EXISTS
    (
        SELECT 1

        FROM master.supplier_materials

        WHERE supplier_material_id = @RelationshipID

          AND
          (
              unit_price <> @OldPrice

              OR unit_price_lkr <> @OldPriceLKR
          )
    )

        THROW 50124,
            'Original supplier price was not restored.',
            1;


    IF
    (
        SELECT COUNT_BIG(*)

        FROM audit.supplier_material_history

        WHERE supplier_material_id = @RelationshipID

    ) <> @AuditBefore

        THROW 50125,
            'Audit rollback reconciliation failed.',
            1;


    PRINT 'Transactional pricing reconciliation: PASS';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0

        ROLLBACK TRANSACTION;

    THROW;

END CATCH;

GO


-- =============================================
-- TX07: Custom business error handling
-- =============================================

BEGIN TRY

    EXEC reporting.usp_update_supplier_material_price

        @SupplierMaterialID = 'INVALID_RELATIONSHIP',

        @NewUnitPrice = 100,

        @ExchangeRate = 1,

        @ExpectedCurrentPrice = 90,

        @ExpectedCurrentPriceLKR = 90;


    THROW 50126,
        'Expected validation error was not raised.',
        1;

END TRY

BEGIN CATCH

    IF ERROR_NUMBER() <> 50104

        THROW;


    SELECT
        ERROR_NUMBER() AS error_number,

        ERROR_MESSAGE() AS error_message,

        XACT_STATE() AS transaction_state,

        @@TRANCOUNT AS transaction_count,

        'PASS' AS validation_status;

END CATCH;

GO

DROP TABLE IF EXISTS #TransactionDemo;

PRINT 'All 7 transaction demonstrations completed.';
GO

