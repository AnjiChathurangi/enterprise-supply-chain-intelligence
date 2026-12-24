USE [IM_ERP];
GO

-- =============================================
-- Inspect current database isolation settings
-- =============================================

SELECT
    name AS database_name,

    snapshot_isolation_state_desc,

    is_read_committed_snapshot_on

FROM sys.databases

WHERE name = DB_NAME();


SELECT
    session_id,

    CASE transaction_isolation_level

        WHEN 0 THEN 'Unspecified'

        WHEN 1 THEN 'Read Uncommitted'

        WHEN 2 THEN 'Read Committed'

        WHEN 3 THEN 'Repeatable Read'

        WHEN 4 THEN 'Serializable'

        WHEN 5 THEN 'Snapshot'

    END AS isolation_level

FROM sys.dm_exec_sessions

WHERE session_id = @@SPID;

GO

-- =============================================
-- SESSION A: Uncommitted price modification
-- =============================================

/*

SET XACT_ABORT ON;

BEGIN TRANSACTION;

UPDATE master.supplier_materials

SET
    unit_price = unit_price * 1.10,

    unit_price_lkr = unit_price_lkr * 1.10

WHERE supplier_material_id =
(
    SELECT TOP (1) supplier_material_id

    FROM master.supplier_materials

    ORDER BY supplier_material_id
);


SELECT TOP (1)

    supplier_material_id,

    unit_price,

    unit_price_lkr

FROM master.supplier_materials

ORDER BY supplier_material_id;


-- Keep this transaction open temporarily.

*/


-- =============================================
-- SESSION B: Dirty read demonstration
-- =============================================

/*

SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT TOP (1)

    supplier_material_id,

    unit_price,

    unit_price_lkr

FROM master.supplier_materials

ORDER BY supplier_material_id;


SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

*/


-- =============================================
-- SESSION B: Locking read demonstration
-- =============================================

/*

SET LOCK_TIMEOUT 3000;

BEGIN TRY

    SELECT TOP (1)

        supplier_material_id,

        unit_price,

        unit_price_lkr

    FROM master.supplier_materials
        WITH (READCOMMITTEDLOCK)

    ORDER BY supplier_material_id;

END TRY

BEGIN CATCH

    SELECT
        ERROR_NUMBER() AS error_number,

        ERROR_MESSAGE() AS error_message;

    IF ERROR_NUMBER() <> 1222

        THROW;

END CATCH;

SET LOCK_TIMEOUT -1;

*/


-- =============================================
-- SESSION A: Restore original data
-- =============================================

/*

IF XACT_STATE() <> 0

    ROLLBACK TRANSACTION;

*/