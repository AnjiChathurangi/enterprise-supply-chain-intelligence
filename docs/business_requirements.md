# Business Requirements Document (BRD)

## 1. Document Information

| Attribute | Description |
|---|---|
| Project | Enterprise Supply Chain & Business Intelligence Platform |
| Organization | Nexora Apparel Manufacturing |
| Industry | Apparel Manufacturing |
| Version | 1.0 |
| Author | Anjana Kuruppuarachchi |
| Date | 2026-12-21 |
| Status | Initial Requirements Baseline |

## 2. Executive Summary

Nexora Apparel Manufacturing requires a centralized analytics platform to improve operational visibility, supply chain efficiency, management reporting and business decision-making.

The proposed platform integrates synthetic ERP operational data into a structured analytical environment, enabling stakeholders to monitor performance, identify operational issues and make informed decisions.

## 3. Business Problems

| ID | Business Problem |
|---|---|
| BP-01 | Fragmented operational data across departments |
| BP-02 | Inventory shortages and excess stock |
| BP-03 | Delayed supplier deliveries |
| BP-04 | Increasing procurement and manufacturing costs |
| BP-05 | Inefficient production planning |
| BP-06 | High defect and rejection rates |
| BP-07 | Delayed customer shipments |
| BP-08 | Manual and time-consuming reporting |
| BP-09 | Limited visibility into profitability |
| BP-10 | Inaccurate demand forecasting |

## 4. Business Objectives

| ID | Objective |
|---|---|
| BO-01 | Establish centralized operational and analytical data management |
| BO-02 | Improve supply chain performance visibility |
| BO-03 | Identify inventory replenishment requirements |
| BO-04 | Evaluate supplier reliability and purchasing efficiency |
| BO-05 | Monitor manufacturing productivity and quality |
| BO-06 | Analyze revenue, costs and profitability |
| BO-07 | Improve demand planning through predictive analytics |
| BO-08 | Reduce manual reporting through automation |
| BO-09 | Provide accessible management reporting |

## 5. Stakeholders

| Stakeholder | Business Responsibility |
|---|---|
| Senior Management | Strategic performance and profitability |
| Procurement Manager | Purchasing and supplier management |
| Inventory Manager | Stock control and replenishment |
| Production Manager | Production planning and efficiency |
| Quality Manager | Quality inspections and defect management |
| Sales Manager | Sales and customer performance |
| Logistics Manager | Shipment and delivery performance |
| Finance Manager | Revenue, costs and margins |
| Planning Manager | Demand forecasting and material planning |
| Data and BI Team | Data integration, reporting and analytics |

## 6. Project Scope

### In Scope

- ERP-style master and transactional data
- Procurement and supplier analytics
- Inventory and warehouse analytics
- Production and quality analytics
- Sales and customer analytics
- Logistics and delivery analytics
- Financial performance analytics
- Operational database development
- Enterprise data warehouse
- Automated data integration
- Semantic modeling
- Business intelligence dashboards
- Enterprise reporting
- Business process automation
- Demand forecasting
- Inventory replenishment recommendations
- Public analytics demonstration

### Out of Scope

- Integration with a live production SAP system
- Processing real confidential company data
- Production financial accounting or statutory reporting
- Real purchasing, payment or shipment execution
- Production-grade enterprise infrastructure

## 7. Functional Requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Integrate ERP-style operational data | High |
| FR-02 | Clean and validate incoming data | High |
| FR-03 | Maintain a relational operational database | High |
| FR-04 | Maintain an analytical data warehouse | High |
| FR-05 | Automate ETL and pipeline execution | High |
| FR-06 | Analyze procurement and supplier performance | High |
| FR-07 | Monitor inventory and replenishment | High |
| FR-08 | Analyze production and quality performance | High |
| FR-09 | Analyze sales and financial performance | High |
| FR-10 | Monitor shipment and delivery performance | High |
| FR-11 | Forecast product demand | High |
| FR-12 | Generate inventory replenishment recommendations | High |
| FR-13 | Provide interactive Power BI dashboards | High |
| FR-14 | Provide Tableau visual analytics | Medium |
| FR-15 | Generate Excel and SSRS reports | High |
| FR-16 | Automate selected reporting workflows | Medium |
| FR-17 | Provide a Power Apps operational interface | Medium |
| FR-18 | Provide a publicly accessible analytics application | High |

## 8. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | Data accuracy and consistency |
| NFR-02 | Reproducible data processing |
| NFR-03 | Efficient database queries |
| NFR-04 | Maintainable and modular implementation |
| NFR-05 | User-friendly reporting interfaces |
| NFR-06 | Secure credential management |
| NFR-07 | Reliable error handling |
| NFR-08 | Clear technical and business documentation |
| NFR-09 | Free development tools wherever possible |
| NFR-10 | Public accessibility of the demonstration application |

## 9. Business Performance Indicators

| Business Domain | Key Performance Indicators |
|---|---|
| Procurement | Purchase spend, purchase order fulfillment, procurement lead time |
| Suppliers | On-time delivery, rejection rate, supplier OTIF |
| Inventory | Stock on hand, inventory turnover, stockout rate, inventory value |
| Production | Planned versus actual output, capacity utilization, OEE |
| Quality | Defect rate, rejection rate, first-pass yield |
| Sales | Revenue, sales volume, order fulfillment |
| Logistics | On-time delivery, shipment lead time, customer OTIF |
| Finance | COGS, gross profit, gross margin, cost variance |
| Planning | Forecast accuracy, forecast bias, reorder point, safety stock |

## 10. Success Criteria

| ID | Acceptance Criterion |
|---|---|
| SC-01 | Generated data satisfies defined business rules |
| SC-02 | Primary and foreign key relationships are valid |
| SC-03 | ETL pipelines load and transform data successfully |
| SC-04 | Operational and analytical totals reconcile |
| SC-05 | Dashboard KPIs match validated source calculations |
| SC-06 | Forecasting performance is evaluated against a baseline |
| SC-07 | Inventory recommendations follow documented business rules |
| SC-08 | Reporting and automation workflows are demonstrated |
| SC-09 | Essential user acceptance tests are completed |
| SC-10 | A public analytics demonstration is accessible |
| SC-11 | Implementation is reproducible using project documentation |

## 11. Assumptions

- All operational data is synthetic.
- Business processes are modeled using realistic apparel manufacturing scenarios.
- SAP concepts are represented through simulated ERP transactions.
- Local development uses Windows.
- SQL Server Developer Edition is used for development and testing.
- External services depend on available free-tier access.

## 12. Constraints and Risks

- Five-day development target.
- No local Docker, Linux or WSL installations.
- Potential limitations in free enterprise software licensing.
- Apache Airflow requires a supported remote execution environment.
- Power Apps and Power Automate availability depends on account eligibility.
- Public deployment must not expose local databases or credentials.
- Synthetic data does not demonstrate actual company performance.

## 13. Requirements Validation

Requirements will be validated through database integrity checks, data reconciliation, KPI verification, pipeline execution, forecasting evaluation and user acceptance testing.

Any changes to the initial requirements will be documented during development.

## Infrastructure and Resource Constraints

The Enterprise Supply Chain Intelligence Platform shall use a resource-efficient architecture suitable for a Windows-based personal development environment.

### Infrastructure Restrictions

- Docker Desktop shall not be required.
- WSL 2 shall not be required.
- Virtual machines shall not be required.
- BIOS modifications shall not be required.
- Local Oracle Database server installation shall not be required.
- Paid software and infrastructure services shall not be required.

### Database Architecture

Microsoft SQL Server shall serve as the primary relational database management system for operational data processing, analytical reporting and dimensional data warehousing.

Oracle Database, Oracle SQL Developer, PL/SQL and cross-database migration are excluded from the project scope because they are not required to satisfy the platform's functional requirements.

### Technology Selection Principles

- Reuse existing software installations wherever possible.
- Select technologies according to demonstrated business and architectural requirements.
- Avoid unnecessary duplication of functionality.
- Prefer resource-efficient and freely available implementation environments.
- Maintain reproducible source code, automated validation and technical documentation.
- Preserve the accuracy, consistency and traceability of business KPIs across analytical layers.