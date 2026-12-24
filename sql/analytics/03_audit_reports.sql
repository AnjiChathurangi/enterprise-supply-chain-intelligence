USE [IM_ERP];
GO

-- =============================================
-- Supplier master change reporting
-- =============================================

CREATE OR ALTER VIEW audit.vw_supplier_changes

AS

SELECT
    audit_id,

    supplier_id,

    operation_type,

    JSON_VALUE(
        old_values,
        '$.supplier_name'
    ) AS old_supplier_name,

    JSON_VALUE(
        new_values,
        '$.supplier_name'
    ) AS new_supplier_name,

    JSON_VALUE(
        old_values,
        '$.supplier_rating'
    ) AS old_supplier_rating,

    JSON_VALUE(
        new_values,
        '$.supplier_rating'
    ) AS new_supplier_rating,

    TRY_CONVERT(
        INT,
        JSON_VALUE(
            old_values,
            '$.payment_terms_days'
        )
    ) AS old_payment_terms_days,

    TRY_CONVERT(
        INT,
        JSON_VALUE(
            new_values,
            '$.payment_terms_days'
        )
    ) AS new_payment_terms_days,

    JSON_VALUE(
        old_values,
        '$.supplier_status'
    ) AS old_supplier_status,

    JSON_VALUE(
        new_values,
        '$.supplier_status'
    ) AS new_supplier_status,

    changed_at_utc,

    changed_by,

    original_login,

    application_name,

    session_id

FROM audit.supplier_history;
GO

-- =============================================
-- Supplier-material pricing change reporting
-- =============================================

CREATE OR ALTER VIEW audit.vw_supplier_material_changes

AS

WITH AuditValues AS
(
    SELECT
        audit_id,

        supplier_material_id,

        operation_type,

        COALESCE(

            JSON_VALUE(
                new_values,
                '$.supplier_id'
            ),

            JSON_VALUE(
                old_values,
                '$.supplier_id'
            )

        ) AS supplier_id,

        COALESCE(

            JSON_VALUE(
                new_values,
                '$.material_id'
            ),

            JSON_VALUE(
                old_values,
                '$.material_id'
            )

        ) AS material_id,

        TRY_CONVERT(
            DECIMAL(19, 6),
            JSON_VALUE(
                old_values,
                '$.unit_price_lkr'
            )
        ) AS old_unit_price_lkr,

        TRY_CONVERT(
            DECIMAL(19, 6),
            JSON_VALUE(
                new_values,
                '$.unit_price_lkr'
            )
        ) AS new_unit_price_lkr,

        changed_at_utc,

        changed_by,

        original_login,

        application_name,

        session_id

    FROM audit.supplier_material_history
)

SELECT
    audit_id,

    supplier_material_id,

    operation_type,

    supplier_id,

    material_id,

    old_unit_price_lkr,

    new_unit_price_lkr,

    new_unit_price_lkr - old_unit_price_lkr
        AS price_change_lkr,

    reporting.fn_safe_percentage(

        new_unit_price_lkr - old_unit_price_lkr,

        old_unit_price_lkr

    ) AS price_change_pct,

    changed_at_utc,

    changed_by,

    original_login,

    application_name,

    session_id

FROM AuditValues;
GO

PRINT 'Both audit reporting views initialized.';
GO