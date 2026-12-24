/*
    Enterprise Supply Chain & Business Intelligence Platform
    Organization: IM Apparel Manufacturing
    Phase 05: Operational Database Implementation

    Purpose:
        Create the operational database and business schemas.
*/

USE master;
GO

-- Create the database only if it does not exist.

IF DB_ID(N'IM_ERP') IS NULL
BEGIN
    CREATE DATABASE [IM_ERP];
END;
GO

-- Configure database settings.

ALTER DATABASE [IM_ERP]
SET COMPATIBILITY_LEVEL = 160;
GO

ALTER DATABASE [IM_ERP]
SET RECOVERY SIMPLE;
GO

ALTER DATABASE [IM_ERP]
SET AUTO_CLOSE OFF;
GO

ALTER DATABASE [IM_ERP]
SET AUTO_SHRINK OFF;
GO

USE [IM_ERP];
GO

-- Create business schemas.

IF SCHEMA_ID(N'master') IS NULL
    EXEC(N'CREATE SCHEMA [master] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'procurement') IS NULL
    EXEC(N'CREATE SCHEMA [procurement] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'inventory') IS NULL
    EXEC(N'CREATE SCHEMA [inventory] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'production') IS NULL
    EXEC(N'CREATE SCHEMA [production] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'quality') IS NULL
    EXEC(N'CREATE SCHEMA [quality] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'sales') IS NULL
    EXEC(N'CREATE SCHEMA [sales] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'logistics') IS NULL
    EXEC(N'CREATE SCHEMA [logistics] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'finance') IS NULL
    EXEC(N'CREATE SCHEMA [finance] AUTHORIZATION [dbo];');

IF SCHEMA_ID(N'reporting') IS NULL
    EXEC(N'CREATE SCHEMA [reporting] AUTHORIZATION [dbo];');
GO

PRINT 'IM_ERP database and business schemas initialized.';
GO