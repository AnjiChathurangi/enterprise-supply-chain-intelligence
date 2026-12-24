USE [IM_ERP];
GO

-- =============================================
-- Supplier master audit trigger
-- =============================================

CREATE OR ALTER TRIGGER master.trg_supplier_audit

ON master.suppliers

AFTER INSERT, UPDATE, DELETE

AS
BEGIN

    SET NOCOUNT ON;

    DECLARE @ChangedAt DATETIME2(7)
        = SYSUTCDATETIME();

    -- Prevent changes to established primary keys.

    IF EXISTS (SELECT 1 FROM inserted)

       AND EXISTS (SELECT 1 FROM deleted)

       AND UPDATE(supplier_id)

    BEGIN

        THROW 50030,
            'Supplier primary key updates are prohibited.',
            1;

    END;


    INSERT INTO audit.supplier_history
    (
        supplier_id,
        operation_type,
        old_values,
        new_values,
        changed_at_utc,
        changed_by,
        original_login,
        application_name,
        session_id
    )

    SELECT

        COALESCE(
            i.supplier_id,
            d.supplier_id
        ),

        CASE

            WHEN d.supplier_id IS NULL
                THEN 'INSERT'

            WHEN i.supplier_id IS NULL
                THEN 'DELETE'

            ELSE 'UPDATE'

        END,

        CASE

            WHEN d.supplier_id IS NOT NULL

            THEN
            (
                SELECT d.*

                FOR JSON PATH,
                    INCLUDE_NULL_VALUES,
                    WITHOUT_ARRAY_WRAPPER
            )

        END,

        CASE

            WHEN i.supplier_id IS NOT NULL

            THEN
            (
                SELECT i.*

                FOR JSON PATH,
                    INCLUDE_NULL_VALUES,
                    WITHOUT_ARRAY_WRAPPER
            )

        END,

        @ChangedAt,

        SUSER_SNAME(),

        ORIGINAL_LOGIN(),

        APP_NAME(),

        @@SPID

    FROM inserted AS i

    FULL OUTER JOIN deleted AS d
        ON i.supplier_id = d.supplier_id;

END;
GO


-- =============================================
-- Supplier-material audit trigger
-- =============================================

CREATE OR ALTER TRIGGER master.trg_supplier_material_audit

ON master.supplier_materials

AFTER INSERT, UPDATE, DELETE

AS
BEGIN

    SET NOCOUNT ON;

    DECLARE @ChangedAt DATETIME2(7)
        = SYSUTCDATETIME();


    IF EXISTS (SELECT 1 FROM inserted)

       AND EXISTS (SELECT 1 FROM deleted)

       AND UPDATE(supplier_material_id)

    BEGIN

        THROW 50031,
            'Supplier-material primary key updates are prohibited.',
            1;

    END;


    INSERT INTO audit.supplier_material_history
    (
        supplier_material_id,
        operation_type,
        old_values,
        new_values,
        changed_at_utc,
        changed_by,
        original_login,
        application_name,
        session_id
    )

    SELECT

        COALESCE(
            i.supplier_material_id,
            d.supplier_material_id
        ),

        CASE

            WHEN d.supplier_material_id IS NULL
                THEN 'INSERT'

            WHEN i.supplier_material_id IS NULL
                THEN 'DELETE'

            ELSE 'UPDATE'

        END,

        CASE

            WHEN d.supplier_material_id IS NOT NULL

            THEN
            (
                SELECT d.*

                FOR JSON PATH,
                    INCLUDE_NULL_VALUES,
                    WITHOUT_ARRAY_WRAPPER
            )

        END,

        CASE

            WHEN i.supplier_material_id IS NOT NULL

            THEN
            (
                SELECT i.*

                FOR JSON PATH,
                    INCLUDE_NULL_VALUES,
                    WITHOUT_ARRAY_WRAPPER
            )

        END,

        @ChangedAt,

        SUSER_SNAME(),

        ORIGINAL_LOGIN(),

        APP_NAME(),

        @@SPID

    FROM inserted AS i

    FULL OUTER JOIN deleted AS d

        ON i.supplier_material_id
           = d.supplier_material_id;

END;
GO

PRINT 'Both master data audit triggers initialized.';
GO


