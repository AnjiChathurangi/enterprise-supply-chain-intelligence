# Enterprise Supply Chain & Business Intelligence Platform

## Project Overview

An end-to-end enterprise data engineering, business intelligence and predictive analytics platform designed for the apparel manufacturing industry.

The platform integrates simulated ERP operational data across procurement, inventory, production, quality management, sales, logistics and finance to support data-driven business decisions.

## Business Scenario

Nexora Apparel Manufacturing is a fictional manufacturing company facing challenges related to fragmented operational data, inventory shortages, supplier delays, production inefficiencies and manual management reporting.

This project addresses these challenges through centralized data management, automated data pipelines, enterprise reporting and predictive analytics.

## Project Objectives

- Integrate ERP-style operational data.
- Develop a relational operational database.
- Build an enterprise analytical data warehouse.
- Automate data integration and transformation.
- Develop interactive business intelligence dashboards.
- Analyze supply chain and manufacturing performance.
- Forecast product demand.
- Generate inventory replenishment recommendations.
- Automate selected reporting and operational workflows.
- Deploy a publicly accessible analytics application.

## Business Domains

- Procurement and supplier management
- Inventory and warehouse management
- Production planning and manufacturing
- Quality management
- Sales and customer management
- Logistics and shipment management
- Financial performance
- Demand forecasting and inventory optimization

## ERP Dataset

The platform uses a reproducible synthetic ERP dataset representing
three years of operations at IM Apparel Manufacturing.

| Metric | Value |
|---|---:|
| Simulation period | 2023–2025 |
| Calendar days | 1,096 |
| Manufacturing factories | 3 |
| Warehouses | 6 |
| Production lines | 15 |
| ERP tables | 33 |
| Total records | 618,090 |
| Purchase orders | 9,519 |
| Production orders | 11,745 |
| Sales orders | 17,038 |
| Automated tests passed | 87 |
| Dataset integrity checks passed | 117 |

The dataset is generated through interconnected business process
simulation, with chronological transaction processing, shared
inventory balances and automated reconciliation.

For implementation details, see
[ERP Data Architecture and Generation](docs/erp_data_generation.md).

## Planned Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python, T-SQL, PL/SQL, VBA |
| Databases | Microsoft SQL Server, Oracle Database |
| Data Engineering | SSIS, Apache Airflow, Pandas |
| Data Warehousing | Dimensional Modeling, Star Schema |
| Semantic Modeling | SSAS |
| Business Intelligence | Power BI, DAX, Power Query, Tableau |
| Enterprise Reporting | SSRS, Microsoft Excel, Power Pivot |
| Business Automation | Power Automate, Power Apps |
| Predictive Analytics | Statistical Forecasting, Machine Learning |
| ERP Domain | SAP MM, PP, SD, QM, FI/CO Concepts |
| Application Development | Streamlit |
| Version Control | Git, GitHub |
| Deployment | Streamlit Community Cloud, Tableau Public |

## Development Environment

- Windows
- Visual Studio Code
- Python 3.12.3
- SQL Server 2022 Developer Edition
- SQL Server Management Studio
- Microsoft ODBC Driver 17 for SQL Server

## Project Structure

    enterprise-supply-chain-intelligence/
    ├── app/
    ├── assets/
    ├── automation/
    ├── data/
    │   ├── raw/
    │   ├── processed/
    │   └── exports/
    ├── docs/
    ├── etl/
    │   ├── airflow/
    │   └── ssis/
    ├── notebooks/
    ├── reports/
    │   ├── excel/
    │   ├── powerbi/
    │   ├── ssas/
    │   ├── ssrs/
    │   └── tableau/
    ├── sql/
    │   ├── operational/
    │   ├── warehouse/
    │   ├── analytics/
    │   └── oracle/
    ├── src/
    ├── tests/
    ├── .gitignore
    ├── requirements.txt
    └── README.md

## Documentation

- [Project Development Plan](docs/project_plan.md)
- [Business Requirements](docs/business_requirements.md)

## Data Disclaimer

All company information, customer records, supplier records and operational transactions used in this project are synthetic and generated for educational and demonstration purposes.

The ERP data model is inspired by enterprise business processes and does not represent a direct connection to a production SAP system.

## Data Quality and Exploratory Analysis

The platform includes an automated data quality framework
for profiling, cleaning, recovery and validation of ERP data.

### Data Quality Results

| Metric | Result |
|---|---:|
| ERP tables | 33 |
| Original records | 618,090 |
| Source extract records | 618,483 |
| Injected data quality issues | 1,127 |
| Detected issues | 1,127 |
| Controlled detection precision | 100% |
| Controlled detection recall | 100% |
| Validated records | 618,090 |

### Analytical Domains

- Procurement and supplier performance
- Inventory management and ABC classification
- Production, OEE and quality performance
- Sales, customer and logistics performance
- Finance and profitability

### Selected Business Results

| KPI | Result |
|---|---:|
| Total revenue | LKR 16.33 billion |
| Operating profit | LKR 6.72 billion |
| Gross margin | 44.87% |
| Operating margin | 41.14% |
| Overall Equipment Effectiveness | 58.80% |
| Order OTIF | 21.97% |
| Dispatch fulfillment | 83.10% |

### Documentation

- [Data Quality and EDA](docs/data_quality_and_eda.md)
- [Business Insights](docs/business_insights.md)

## Author

Anjana Kuruppuarachchi

BSc (Hons) in Information Technology
Specializing in Data Science
