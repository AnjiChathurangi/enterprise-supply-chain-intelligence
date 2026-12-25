# Final architecture, requirements and project register

## Business requirements and traceability

| ID | Requirement | Implementation and acceptance evidence |
|---|---|---|
| BR01 | Generate a realistic integrated ERP dataset | 33 tables, 618,090 transactions/master/reference records, 2023–2025; 117 integrity checks |
| BR02 | Detect and resolve source quality issues | Profiling, cleaning, quarantine, validated data readiness gate; compare injection and detection manifests |
| BR03 | Analyze procurement, inventory, production, sales and finance | Five analytical domains, reconciled KPI exports and exploratory notebooks |
| BR04 | Persist validated ERP data in a relational database | IM_ERP schemas, explicit SQL metadata, constraints, indexes and operational reporting views |
| BR05 | Provide advanced database operations | T-SQL joins, CTEs/windows, procedures, UDFs, temp objects, audit triggers, transactions |
| BR06 | Provide conformed historical reporting | IM_DW, 17 dimensions, 18 facts, 3 references, surrogate keys, SCD1/2, star-schema views |
| BR07 | Repeatable ingestion | 33 staged extracts, ETL mappings, control tables, referential and business validation |
| BR08 | Reusable semantic model and data access controls | SSAS import model, DAX, date dimension, factory RLS role tests |
| BR09 | Accessible reporting | Power BI, Tableau Public aggregate extract, local RDL preview, Python-generated XLSX and HTML |
| BR10 | Improve operating workflow | Power Automate Desktop reports and inventory exceptions; Power Apps session-only requisition prototype |
| BR11 | Demand and replenishment recommendations | Chronological backtesting, four model candidates, baseline comparison, inventory policy recommendations |
| BR12 | Repeatability and portfolio handoff | Regression, frozen KPI control checks, manual UAT, local runbook, evidence and documented limitations |

## Phase register

| Phase | Scope and completed implementation |
|---|---|
| 01 | Project planning, manufacturing domain and requirements |
| 02 | Python/SQL Server environment and repository foundation |
| 03 | Integrated ERP simulation, source quality, remediation and data readiness |
| 04 | Procurement, inventory, production, sales/logistics and finance exploration |
| 05 | SQL Server operational database, ingestion, constraints, indexes, operational views |
| 06 | Advanced T-SQL and transactional operational logic; Oracle removed from scope |
| 07 | Warehouse bus/grain, star schema, dimension/fact/reference tables, SCD and analytical views |
| 08 | ETL staging, dimension and fact loading, reconciliation |
| 09 | SSAS tabular model, DAX, hierarchies, factory RLS |
| 10 | Power BI enterprise dashboard and monthly reporting project |
| 11 | Python-generated Excel-compatible workbook and companion reports (no Office activation needed) |
| 12 | Tableau dashboard and parameterized paginated report local preview |
| 13 | Attended desktop automation, inventory alerts and simulated requisition prototype |
| 14 | Product demand forecasting and inventory policy recommendations |
| 15 | Final regression, data reconciliation, UAT and performance diagnostics — complete only once evidence passes |
| 16 | Local handoff, final documentation and portfolio evidence — complete after manual sign-off and commit |

Phases 01–14 are based on the reported successful implementation milestones. The final gate is intentionally not pre-marked as passed.

## Data architecture and grain

- Operational tables retain business primary and foreign keys, transactional integrity, and source-grain columns.
- Staging retains validated extracts for repeatable warehouse loading with ETL batch control.
- Dimensions use surrogate keys and explicit unknown/not-applicable members. Historically tracked business dimensions use validity intervals and a current version.
- Facts represent single procurement item, delivery, receipt, inventory movement or snapshot/policy, production plan/order/operation, consumption, inspection/defect, sales order/item, outbound delivery, shipment/invoice, budget or expense. The grain must be preserved through joins.
- Role-playing dates support order, delivery, production, invoice, snapshot and other business dates.
- Measures use additive numerators and denominators for OEE and OTIF rather than averages of percentages. Fiscal amounts use LKR; inventory quantity is not summed across incompatible units.
- Reporting cutoff is the historical date 2025-12-31. Historical fulfillment uses explicit dates and eligibility, while warehouse inventory projections use the recorded observation cutoff.

## Security and operational boundaries

The relational databases and SSAS are local development services. SQL Server uses Windows integrated authentication. RLS demonstrations restrict factory-filterable facts to authorized factory roles and hide unrelated facts rather than fabricate a factory allocation. The school-tenant Power Apps/Power Automate tools must only be used while authorized. No secrets or real personal data should be committed or shared. A user session prototype does not establish production access control or multi-user approvals.
