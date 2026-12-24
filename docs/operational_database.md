# Operational Database Implementation

## 1. Overview

The operational database of the Enterprise Supply Chain & Business Intelligence Platform provides a centralized relational data management layer for IM Apparel Manufacturing.

The database integrates procurement, inventory, production, quality, sales, logistics, finance and master data into a structured SQL Server environment.

The implementation supports transactional data storage, data integrity enforcement, automated ingestion, operational analytics and downstream data warehouse integration.

## 2. Database Environment

| Component | Configuration |
|---|---|
| Database management system | Microsoft SQL Server 2022 |
| Edition | Developer Edition |
| Database name | IM_ERP |
| Compatibility level | 160 |
| Recovery model | SIMPLE |
| Authentication | Windows Authentication |
| Database connectivity | Python and pyodbc |
| ODBC driver | Microsoft ODBC Driver 17 for SQL Server |
| Development tools | SQL Server Management Studio, VS Code, sqlcmd |
| Base currency | LKR |
| Transaction period | January 2023 – December 2025 |

## 3. Database Architecture

The database follows a normalized relational operational architecture with separate schemas for individual business domains.

| Schema | Tables | Records |
|---|---:|---:|
| master | 9 | 871 |
| procurement | 6 | 62,190 |
| inventory | 3 | 189,002 |
| production | 4 | 101,443 |
| quality | 2 | 127,484 |
| sales | 3 | 57,540 |
| logistics | 3 | 70,392 |
| finance | 3 | 9,168 |
| reporting | 0 | Not applicable |
| **Total** | **33** | **618,090** |

The reporting schema contains reusable SQL views rather than physical transaction tables.

### 3.1 Master Data

- factories
- warehouses
- production_lines
- suppliers
- customers
- products
- materials
- supplier_materials
- bill_of_materials

### 3.2 Procurement

- purchase_requisitions
- purchase_orders
- purchase_order_items
- inbound_deliveries
- goods_receipts
- goods_receipt_items

### 3.3 Inventory

- inventory_movements
- inventory_snapshots
- inventory_policies

### 3.4 Production

- production_plans
- production_orders
- material_consumption
- production_operations

### 3.5 Quality

- quality_inspections
- quality_defects

### 3.6 Sales

- sales_orders
- sales_order_items
- sales_invoices

### 3.7 Logistics

- outbound_deliveries
- outbound_delivery_items
- shipments

### 3.8 Finance

- exchange_rates
- department_budgets
- operating_expenses

## 4. Database Design and Data Types

Database columns were defined using appropriate SQL Server data types based on their business meaning, expected precision and source data characteristics.

| Data type | Application |
|---|---|
| VARCHAR | Identifiers, codes and categorical attributes |
| NVARCHAR | Names and descriptive text |
| CHAR | Currency codes and fixed-length classifications |
| INT and SMALLINT | Counts and whole-number quantities |
| DECIMAL | Monetary amounts, fractional quantities, exchange rates and ratios |
| DATE | Transaction and reporting dates |
| BIT | Boolean indicators |

Fixed-precision decimal data types are used for financial calculations to avoid floating-point representation errors.

Source-to-database compatibility validation was performed before ingestion.

## 5. Database Integrity and Constraints

The operational database implements declarative integrity controls to enforce structural and business rules.

| Constraint type | Count |
|---|---:|
| Primary keys | 33 |
| Foreign keys | 56 |
| Unique constraints | 8 |
| Check constraints | 48 |
| **Total** | **145** |

Primary keys enforce record uniqueness. Foreign keys maintain relationships between business entities. Unique constraints protect business identifiers and composite keys. Check constraints enforce valid quantities, financial values, date relationships, classifications and reconciliation rules.

Constraint enforcement was verified through controlled negative tests.

Polymorphic inventory and quality references are additionally evaluated through explicit validation logic.

## 6. Python Database Connectivity

A reusable database connection module was implemented using pyodbc.

The connectivity layer provides:

- Centralized database connection configuration.
- Windows Authentication.
- Connection timeout configuration.
- Context-managed database connections.
- Automatic transaction commits.
- Automatic rollback on failure.
- Connection cleanup.
- Parameterized SQL execution.
- Database connectivity verification.

Database credentials are not hardcoded into the application.

## 7. Automated Data Ingestion

A metadata-driven Python ingestion pipeline transfers validated ERP extracts into SQL Server.

### 7.1 Ingestion Workflow

1. Verify the Phase 04 data readiness report.
2. Confirm the availability of all validated source tables.
3. Validate source-to-database schema compatibility.
4. Inspect database foreign key relationships.
5. Determine the dependency-aware table loading order.
6. Verify that the destination database is empty.
7. Acquire an application-level ingestion lock.
8. Convert source values into compatible SQL data types.
9. Insert records using parameterized batch execution.
10. Reconcile source, inserted and database record counts.
11. Verify database constraints.
12. Commit the transaction.
13. Export ingestion reports.

### 7.2 Technical Implementation

The pipeline uses topological sorting to resolve parent-child table dependencies.

Data is loaded in batches of 5,000 records using pyodbc fast_executemany.

The initial ingestion is performed within an atomic database transaction. If a loading or reconciliation failure occurs, the transaction is rolled back.

The ingestion process prevents accidental duplicate initial loads by refusing to load into a populated destination database.

### 7.3 Ingestion Results

| Metric | Result |
|---|---:|
| Source tables | 33 |
| Successfully loaded tables | 33 |
| Source records | 618,090 |
| Inserted records | 618,090 |
| Database records | 618,090 |
| Record difference | 0 |
| Transaction status | COMMITTED |
| Ingestion status | PASS |

## 8. Database Indexing and Query Optimization

The database implements 29 additional nonclustered indexes to support representative operational reporting workloads.

The indexing strategy includes foreign key indexes, composite indexes and covering indexes.

Index selection considers query predicates, join conditions, frequently accessed columns and reporting requirements.

Query execution plans and logical reads were evaluated before and after index creation.

### 8.1 Performance Benchmark Results

| Query | Before | After | Reduction |
|---|---:|---:|---:|
| Supplier purchase orders | 105 | 4 | 96.19% |
| Warehouse inventory movements | 2,435 | 16 | 99.34% |
| Factory production performance | 231 | 18 | 92.21% |
| Customer revenue and profitability | 360 | 3 | 99.17% |
| Shipment performance | 278 | 14 | 94.96% |
| Product demand analysis | 426 | 175 | 58.92% |
| **Total logical reads** | **3,835** | **230** | **94.00%** |

All six benchmark queries demonstrated improved logical-read performance, with no logical-read regressions.

These results measure logical page reads for the selected workloads. They do not imply an equivalent reduction in execution time or guarantee identical performance improvements for every database workload.

## 9. Database Validation and Reconciliation

A multi-layered validation framework verifies the completeness, accuracy and consistency of the operational database.

The framework includes:

- Full source-to-database record reconciliation.
- Primary key coverage.
- Attribute-level comparison.
- Database structure validation.
- Referential integrity validation.
- Business rule validation.
- Inventory movement reconciliation.
- Procurement and production reconciliation.
- Sales and logistics reconciliation.
- Financial reconciliation.

### 9.1 Validation Results

| Validation category | Passed | Failed |
|---|---:|---:|
| Table reconciliation | 33 | 0 |
| SQL validation | 30 | 0 |
| ERP integrity validation | 117 | 0 |
| Financial reconciliation | 9 | 0 |
| **Total** | **189** | **0** |

### 9.2 Data Migration Accuracy

| Metric | Result |
|---|---:|
| Source records | 618,090 |
| Database records | 618,090 |
| Missing records | 0 |
| Unexpected records | 0 |
| Mismatched records | 0 |
| Mismatched values | 0 |
| Validation duration | 31.662 seconds |
| Database readiness | READY |

The validation results confirm that the operational database accurately represents the validated ERP source dataset.

## 10. Operational Reporting Layer

Sixteen SQL views were implemented within the reporting schema to provide reusable analytical interfaces.

| View | Purpose |
|---|---|
| vw_purchase_order_details | Detailed procurement transactions |
| vw_supplier_performance | Supplier delivery and procurement performance |
| vw_open_purchase_orders | Outstanding purchase orders and delivery risk |
| vw_inventory_position | Latest inventory quantities and valuation |
| vw_inventory_replenishment | Material replenishment recommendations |
| vw_production_details | Production order performance and costs |
| vw_factory_performance | Factory-level production KPIs |
| vw_quality_performance | Inspection and rejection performance |
| vw_defect_pareto | Defect rankings and cumulative percentages |
| vw_sales_invoice_details | Invoice revenue and profitability |
| vw_customer_performance | Customer demand and financial performance |
| vw_product_demand | Product demand and production coverage |
| vw_order_fulfillment | Sales order fulfillment and OTIF |
| vw_shipment_performance | Shipment and freight performance |
| vw_budget_variance | Actual expenses against budgets |
| vw_monthly_financials | Monthly management profitability |

The reporting implementation uses joins, common table expressions, window functions, conditional aggregation, weighted KPI calculations and null-safe arithmetic.

Reporting grain and relationship cardinality are explicitly considered to prevent duplicate records and inflated business totals.

## 11. Executive Business Reporting

A consolidated executive KPI query integrates procurement, inventory, production, sales, logistics and financial indicators.

The report is generated through Python and exported as a CSV file for downstream reporting and validation.

### 11.1 Key Business Results

| KPI | Result |
|---|---:|
| Purchase orders | 9,519 |
| Production orders | 11,745 |
| Sales orders | 17,038 |
| Shipments | 23,464 |
| Production plan attainment | 71.70% |
| Overall equipment effectiveness | 58.80% |
| Production rejection rate | 3.50% |
| Sales dispatch rate | 83.10% |
| Order OTIF | 21.97% |
| Shipment on-time delivery | 82.40% |
| Revenue | LKR 16,326,805,208.01 |
| Cost of goods sold | LKR 9,000,559,643.81 |
| Gross profit | LKR 7,326,245,564.20 |
| Operating profit | LKR 6,716,038,170.49 |
| Gross margin | 44.87% |
| Operating margin | 41.14% |
| Budget variance | LKR 3,760,637.69 |

The SQL reporting results were reconciled against the business analytics developed during Phase 04.

## 12. Automated Testing

The operational database implementation includes automated tests covering:

- Database connection configuration and lifecycle management.
- Transaction commit and rollback behavior.
- Database connectivity.
- Foreign key dependency resolution.
- SQL-compatible data type conversion.
- Data ingestion safeguards.
- Indexing and performance analysis.
- Database validation and reconciliation.
- Reporting view availability.
- Reporting grain and record coverage.
- Business KPI reconciliation.
- Financial reporting accuracy.

All 72 operational reporting integration tests passed.

The complete project regression suite is executed using:

`python -m pytest tests -v`

## 13. Generated Reports

| Report directory | Purpose |
|---|---|
| data/processed/ingestion/ | Ingestion execution and reconciliation reports |
| data/processed/performance/ | Query performance benchmark results |
| data/processed/validation/database/ | Database validation and readiness reports |
| data/processed/reporting/ | Executive business KPI summary |

## 14. Implementation Limitations

- The operational database uses synthetic ERP data representing a fictional apparel manufacturing organization.
- The implementation simulates SAP-related business processes but does not connect to an actual SAP system.
- The database uses SQL Server Developer Edition for development and demonstration purposes.
- Local Windows Authentication and trusted server certificates are development configurations and require review before production deployment.
- The ingestion pipeline supports initial full loading. Incremental ETL and historical change management will be addressed in subsequent phases.
- The reporting cutoff is December 31, 2025, to match the simulated transaction period.
- The reporting views are ordinary SQL views rather than materialized reporting structures.
- Physical quantities with different units of measure require separate interpretation.
- Financial reporting represents simplified management profitability rather than statutory financial statements.
- Indexing results are specific to the selected benchmark workloads and dataset.
- Database readiness reports represent the most recent successful validation rather than continuous monitoring.

## 15. Phase Outcome

Phase 05 establishes a validated, indexed and reporting-ready SQL Server operational database.

The database provides the foundation for advanced SQL analytics, Oracle PL/SQL exercises, dimensional data warehouse development, automated ETL pipelines, semantic modeling and enterprise business intelligence reporting.