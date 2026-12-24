USE [IM_ERP];
GO

IF OBJECT_ID(N'quality.quality_inspections', N'U') IS NULL
BEGIN
    CREATE TABLE quality.quality_inspections (
        inspection_id VARCHAR(30) NOT NULL PRIMARY KEY,
        inspection_date DATE NOT NULL,
        inspection_type VARCHAR(50) NOT NULL,
        reference_id VARCHAR(30) NOT NULL,
        factory_id VARCHAR(30) NOT NULL,
        item_type VARCHAR(20) NOT NULL,
        item_id VARCHAR(30) NOT NULL,
        inspected_quantity DECIMAL(19,3) NOT NULL,
        accepted_quantity DECIMAL(19,3) NOT NULL,
        rejected_quantity DECIMAL(19,3) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL,
        rejection_rate DECIMAL(12,8) NOT NULL,
        inspection_status VARCHAR(30) NOT NULL
    );
END;

IF OBJECT_ID(N'quality.quality_defects', N'U') IS NULL
BEGIN
    CREATE TABLE quality.quality_defects (
        defect_id VARCHAR(30) NOT NULL PRIMARY KEY,
        inspection_id VARCHAR(30) NOT NULL,
        defect_category VARCHAR(100) NOT NULL,
        defect_quantity DECIMAL(19,3) NOT NULL,
        unit_of_measure VARCHAR(15) NOT NULL
    );
END;
GO

PRINT 'Quality management tables initialized.';
GO