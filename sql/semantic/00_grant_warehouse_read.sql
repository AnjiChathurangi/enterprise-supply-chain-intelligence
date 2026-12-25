-- Phase 09: allow only the existing default Tabular service to read BI data.
:ON ERROR EXIT
USE [master];
GO
IF SUSER_ID(N'NT SERVICE\MSSQLServerOLAPService') IS NULL
    CREATE LOGIN [NT SERVICE\MSSQLServerOLAPService] FROM WINDOWS;
GO
USE [IM_DW];
GO
SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;
    IF DATABASE_PRINCIPAL_ID(N'NT SERVICE\MSSQLServerOLAPService') IS NULL
        CREATE USER [NT SERVICE\MSSQLServerOLAPService]
        FOR LOGIN [NT SERVICE\MSSQLServerOLAPService];

    GRANT SELECT ON SCHEMA::dim TO [NT SERVICE\MSSQLServerOLAPService];
    GRANT SELECT ON SCHEMA::fact TO [NT SERVICE\MSSQLServerOLAPService];
    GRANT SELECT ON SCHEMA::ref TO [NT SERVICE\MSSQLServerOLAPService];
    GRANT SELECT ON SCHEMA::reporting TO [NT SERVICE\MSSQLServerOLAPService];
    COMMIT;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK;
    THROW;
END CATCH;
GO
SELECT p.name AS PrincipalName, s.name AS SchemaName,
       dp.permission_name, dp.state_desc
FROM sys.database_permissions dp
JOIN sys.database_principals p ON dp.grantee_principal_id=p.principal_id
JOIN sys.schemas s ON dp.class=3 AND dp.major_id=s.schema_id
WHERE p.name=N'NT SERVICE\MSSQLServerOLAPService'
ORDER BY s.name, dp.permission_name;
GO
