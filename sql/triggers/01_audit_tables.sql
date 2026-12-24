USE [IM_ERP];
GO

-- =============================================
-- Create dedicated audit schema
-- =============================================

IF SCHEMA_ID('audit') IS NULL
BEGIN

    EXEC('CREATE SCHEMA audit AUTHORIZATION dbo;');

END;
GO

-- =============================================
-- Supplier master audit history
-- =============================================

IF OBJECT_ID(
    'audit.supplier_history',
    'U'
) IS NULL

BEGIN

    CREATE TABLE audit.supplier_history
    (
        audit_id BIGINT IDENTITY(1, 1)
            NOT NULL PRIMARY KEY,

        supplier_id VARCHAR(30) NOT NULL,

        operation_type VARCHAR(10) NOT NULL,

        old_values NVARCHAR(MAX) NULL,

        new_values NVARCHAR(MAX) NULL,

        changed_at_utc DATETIME2(7) NOT NULL
            DEFAULT SYSUTCDATETIME(),

        changed_by NVARCHAR(128) NOT NULL,

        original_login NVARCHAR(128) NOT NULL,

        application_name NVARCHAR(128) NULL,

        session_id INT NOT NULL,

        CONSTRAINT CK_SupplierAudit_Operation

            CHECK (
                operation_type IN (
                    'INSERT',
                    'UPDATE',
                    'DELETE'
                )
            ),

        CONSTRAINT CK_SupplierAudit_OldJSON

            CHECK (
                old_values IS NULL
                OR ISJSON(old_values) = 1
            ),

        CONSTRAINT CK_SupplierAudit_NewJSON

            CHECK (
                new_values IS NULL
                OR ISJSON(new_values) = 1
            ),

        CONSTRAINT CK_SupplierAudit_OperationValues

            CHECK
            (
                (
                    operation_type = 'INSERT'
                    AND old_values IS NULL
                    AND new_values IS NOT NULL
                )

                OR

                (
                    operation_type = 'UPDATE'
                    AND old_values IS NOT NULL
                    AND new_values IS NOT NULL
                )

                OR

                (
                    operation_type = 'DELETE'
                    AND old_values IS NOT NULL
                    AND new_values IS NULL
                )
            )
    );

END;
GO

-- =============================================
-- Supplier-material pricing audit history
-- =============================================

IF OBJECT_ID(
    'audit.supplier_material_history',
    'U'
) IS NULL

BEGIN

    CREATE TABLE audit.supplier_material_history
    (
        audit_id BIGINT IDENTITY(1, 1)
            NOT NULL PRIMARY KEY,

        supplier_material_id VARCHAR(30) NOT NULL,

        operation_type VARCHAR(10) NOT NULL,

        old_values NVARCHAR(MAX) NULL,

        new_values NVARCHAR(MAX) NULL,

        changed_at_utc DATETIME2(7) NOT NULL
            DEFAULT SYSUTCDATETIME(),

        changed_by NVARCHAR(128) NOT NULL,

        original_login NVARCHAR(128) NOT NULL,

        application_name NVARCHAR(128) NULL,

        session_id INT NOT NULL,

        CONSTRAINT CK_SupplierMaterialAudit_Operation

            CHECK (
                operation_type IN (
                    'INSERT',
                    'UPDATE',
                    'DELETE'
                )
            ),

        CONSTRAINT CK_SupplierMaterialAudit_OldJSON

            CHECK (
                old_values IS NULL
                OR ISJSON(old_values) = 1
            ),

        CONSTRAINT CK_SupplierMaterialAudit_NewJSON

            CHECK (
                new_values IS NULL
                OR ISJSON(new_values) = 1
            ),

        CONSTRAINT CK_SupplierMaterialAudit_OperationValues

            CHECK
            (
                (
                    operation_type = 'INSERT'
                    AND old_values IS NULL
                    AND new_values IS NOT NULL
                )

                OR

                (
                    operation_type = 'UPDATE'
                    AND old_values IS NOT NULL
                    AND new_values IS NOT NULL
                )

                OR

                (
                    operation_type = 'DELETE'
                    AND old_values IS NOT NULL
                    AND new_values IS NULL
                )
            )
    );

END;
GO

-- =============================================
-- Audit history indexes
-- =============================================

IF NOT EXISTS
(
    SELECT 1

    FROM sys.indexes

    WHERE object_id =
        OBJECT_ID('audit.supplier_history')

      AND name = 'IX_SupplierAudit_Entity_Date'
)

BEGIN

    CREATE NONCLUSTERED INDEX
        IX_SupplierAudit_Entity_Date

    ON audit.supplier_history
    (
        supplier_id,
        changed_at_utc DESC
    );

END;
GO


IF NOT EXISTS
(
    SELECT 1

    FROM sys.indexes

    WHERE object_id =
        OBJECT_ID('audit.supplier_material_history')

      AND name = 'IX_SupplierMaterialAudit_Entity_Date'
)

BEGIN

    CREATE NONCLUSTERED INDEX
        IX_SupplierMaterialAudit_Entity_Date

    ON audit.supplier_material_history
    (
        supplier_material_id,
        changed_at_utc DESC
    );

END;
GO

PRINT 'Audit schema, tables and indexes initialized.';
GO