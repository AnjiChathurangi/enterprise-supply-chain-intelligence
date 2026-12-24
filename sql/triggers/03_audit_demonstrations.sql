USE [IM_ERP];
GO

SET NOCOUNT ON;
SET XACT_ABORT ON;

DECLARE @SupplierAuditBefore BIGINT;

DECLARE @MaterialAuditBefore BIGINT;

SELECT @SupplierAuditBefore = COUNT_BIG(*)
FROM audit.supplier_history;

SELECT @MaterialAuditBefore = COUNT_BIG(*)
FROM audit.supplier_material_history;


BEGIN TRY

    BEGIN TRANSACTION;

    -- =========================================
    -- A01: Insert demonstration supplier
    -- =========================================

    DECLARE @DemoSupplierID VARCHAR(30)
        = 'SUP_AUDIT_DEMO';

    IF EXISTS
    (
        SELECT 1

        FROM master.suppliers

        WHERE supplier_id = @DemoSupplierID
    )

        THROW 50032,
            'Demonstration supplier already exists.',
            1;


    INSERT INTO master.suppliers
    (
        supplier_id,
        supplier_name,
        country,
        supplier_type,
        currency,
        standard_lead_time_days,
        payment_terms_days,
        delivery_reliability,
        baseline_rejection_rate,
        supplier_rating,
        supplier_status
    )

    SELECT TOP (1)
        @DemoSupplierID,
        'Audit Demonstration Supplier',
        country,
        supplier_type,
        currency,
        standard_lead_time_days,
        payment_terms_days,
        delivery_reliability,
        baseline_rejection_rate,
        supplier_rating,
        supplier_status

    FROM master.suppliers

    ORDER BY supplier_id;


    -- =========================================
    -- A02: Update demonstration supplier
    -- =========================================

    UPDATE master.suppliers

    SET supplier_rating =

        CASE
            WHEN supplier_rating = 'A'
                THEN 'B'
            ELSE 'A'
        END

    WHERE supplier_id = @DemoSupplierID;


    -- =========================================
    -- A03: Delete demonstration supplier
    -- =========================================

    DELETE FROM master.suppliers

    WHERE supplier_id = @DemoSupplierID;


    -- =========================================
    -- A04: Verify supplier audit history
    -- =========================================

    SELECT
        audit_id,
        supplier_id,
        operation_type,
        old_values,
        new_values,
        changed_at_utc,
        changed_by

    FROM audit.supplier_history

    WHERE supplier_id = @DemoSupplierID

    ORDER BY audit_id;


    SELECT *

    FROM audit.vw_supplier_changes

    WHERE supplier_id = @DemoSupplierID

    ORDER BY audit_id;


    -- =========================================
    -- A05: Multi-row supplier update
    -- =========================================

    UPDATE master.suppliers

    SET supplier_rating =

        CASE
            WHEN supplier_rating = 'A'
                THEN 'B'
            ELSE 'A'
        END

    WHERE supplier_id IN
    (
        SELECT TOP (3) supplier_id

        FROM master.suppliers

        ORDER BY supplier_id
    );


    -- =========================================
    -- A06: Supplier-material price update
    -- =========================================

    DECLARE @RelationshipID VARCHAR(30);

    SELECT TOP (1)

        @RelationshipID = supplier_material_id

    FROM master.supplier_materials

    ORDER BY supplier_material_id;


    UPDATE master.supplier_materials

    SET
        unit_price = unit_price * 1.10,

        unit_price_lkr = unit_price_lkr * 1.10

    WHERE supplier_material_id = @RelationshipID;


    SELECT *

    FROM audit.vw_supplier_material_changes

    WHERE supplier_material_id = @RelationshipID

    ORDER BY audit_id DESC;


    -- =========================================
    -- A07: Audit record reconciliation
    -- =========================================

    DECLARE @SupplierEvents BIGINT;

    DECLARE @MaterialEvents BIGINT;

    SELECT

        @SupplierEvents =
            COUNT_BIG(*) - @SupplierAuditBefore

    FROM audit.supplier_history;


    SELECT

        @MaterialEvents =
            COUNT_BIG(*) - @MaterialAuditBefore

    FROM audit.supplier_material_history;


    IF @SupplierEvents <> 6

        THROW 50033,
            'Supplier audit event count mismatch.',
            1;


    IF @MaterialEvents <> 1

        THROW 50034,
            'Supplier-material audit event count mismatch.',
            1;


    SELECT
        @SupplierEvents AS supplier_audit_events,

        @MaterialEvents AS material_audit_events,

        'PASS' AS reconciliation_status;


    -- =========================================
    -- A08: Restore original operational data
    -- =========================================

    ROLLBACK TRANSACTION;


    IF
    (
        SELECT COUNT_BIG(*)
        FROM audit.supplier_history
    ) <> @SupplierAuditBefore

        THROW 50035,
            'Supplier audit rollback failed.',
            1;


    IF
    (
        SELECT COUNT_BIG(*)
        FROM audit.supplier_material_history
    ) <> @MaterialAuditBefore

        THROW 50036,
            'Supplier-material audit rollback failed.',
            1;


    SELECT

        (
            SELECT COUNT_BIG(*)
            FROM master.suppliers
        ) AS suppliers,

        (
            SELECT COUNT_BIG(*)
            FROM master.supplier_materials
        ) AS supplier_material_relationships,

        'PASS' AS rollback_status;


    PRINT 'All 8 audit demonstrations completed.';

END TRY

BEGIN CATCH

    IF XACT_STATE() <> 0

        ROLLBACK TRANSACTION;

    THROW;

END CATCH;
GO