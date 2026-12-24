# Advanced SQL and Oracle PL/SQL Development

## 1. Overview

Phase 06 extends the operational database of the Enterprise Supply Chain & Business Intelligence Platform through advanced SQL analytics, procedural database programming, operational controls and cross-database development.

The implementation uses the validated ERP dataset of IM Apparel Manufacturing, containing 618,090 records across 33 operational tables.

## 2. Objectives

- Develop advanced SQL queries addressing realistic supply chain business requirements.
- Implement reusable stored procedures and user-defined functions.
- Develop database triggers and audit logging.
- Apply transaction management and structured error handling.
- Evaluate temporary database objects and query processing strategies.
- Establish an Oracle database development environment.
- Implement Oracle SQL and PL/SQL programming techniques.
- Validate equivalent analytical results across SQL Server and Oracle.

## 3. Business Requirements

| Domain | Requirement IDs | Analytical Focus |
|---|---|---|
| Procurement | SQL-01 to SQL-06 | Supplier intelligence, procurement costs and delivery risks |
| Inventory | SQL-07 to SQL-12 | Material consumption, stockouts and replenishment |
| Production and Quality | SQL-13 to SQL-18 | Production efficiency, costs and recurring defects |
| Sales and Customers | SQL-19 to SQL-24 | Customer activity, segmentation and revenue trends |
| Logistics and Finance | SQL-25 to SQL-30 | Fulfillment, shipments, profitability and budgets |
| Database Programming | SQL-31 to SQL-36 | Auditing, controlled updates, transactions and intermediate processing |
| Oracle Development | ORA-01 to ORA-14 | Oracle integration, analytical SQL, PL/SQL and cross-database validation |

## 4. Technical Scope

### SQL Server

- Advanced joins and APPLY operators.
- Correlated and non-correlated subqueries.
- EXISTS and NOT EXISTS.
- UNION, UNION ALL, INTERSECT and EXCEPT.
- Common table expressions and recursive CTEs.
- Analytical window functions.
- Stored procedures.
- Scalar and inline table-valued functions.
- Temporary tables and table variables.
- Triggers and audit logging.
- Transaction management and error handling.

### Oracle Database

- Oracle Database Free and SQL Developer.
- Oracle relational schema implementation.
- Oracle SQL analytical queries.
- PL/SQL anonymous blocks.
- Stored procedures and functions.
- PL/SQL packages.
- Explicit and implicit cursors.
- Exception handling.
- BULK COLLECT and FORALL.
- Triggers and auditing.
- Python database connectivity.

## 5. Architecture

SQL Server remains the primary operational database.

Oracle provides a secondary database development environment for selected ERP business domains and equivalent analytical workloads.

Python is used for database connectivity, integration and cross-platform reconciliation.

## 6. Implementation Standards

- Preserve the validated operational ERP dataset.
- Use parameterized SQL and explicit data types.
- Implement appropriate database constraints and error handling.
- Avoid unnecessary duplication of existing reporting logic.
- Maintain meaningful automated tests.
- Reconcile business results against previously validated data.
- Store credentials securely outside source code.
- Maintain reproducible database scripts through Git.

## 7. Implementation Progress

| Step | Development Stage | Status |
|---|---|---|
| 6.1 | Advanced SQL Analytical Requirements | Completed |
| 6.2 | Advanced Joins, Subqueries and Set Operations | Pending |
| 6.3 | Advanced CTEs and Window Functions | Pending |
| 6.4 | Stored Procedures | Pending |
| 6.5 | User-Defined Functions | Pending |
| 6.6 | Temporary Tables and Table Variables | Pending |
| 6.7 | Triggers and Audit Logging | Pending |
| 6.8 | Transaction Management and Error Handling | Pending |
| 6.9 | Oracle Environment Setup | Pending |
| 6.10 | Oracle Schema and Data Integration | Pending |
| 6.11 | Oracle SQL and PL/SQL Development | Pending |
| 6.12 | Cross-Database SQL Comparison | Pending |
| 6.13 | Testing, Documentation and Git Commit | Pending |