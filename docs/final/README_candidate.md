# Enterprise Supply Chain Intelligence
### IM Apparel Manufacturing | End-to-end enterprise BI and analytics portfolio project

A locally executed, synthetic apparel manufacturing analytics platform integrating procurement, inventory, production, quality, sales, logistics and finance. The platform demonstrates an end-to-end workflow from ERP data generation and quality assurance to a dimensional warehouse, semantic modeling, BI dashboards, operational automation and predictive planning.

**Scope:** Synthetic demonstration, January 2023–December 2025; not a live commercial ERP implementation. No Oracle server, Docker, WSL, virtual machine or paid cloud deployment is required.

## Architecture

```mermaid
flowchart LR
  A[Synthetic ERP CSVs] --> B[Profiling and remediation]
  B --> C[IM_ERP: SQL Server]
  C --> D[Staging and ETL]
  D --> E[IM_DW: dimensional warehouse]
  E --> F[SSAS tabular model and DAX]
  F --> G[Power BI]
  E --> H[Excel-compatible / Tableau / RDL reports]
  E --> I[Python inventory alerts and forecasting]
  H --> J[Power Automate Desktop]
  I --> J
  K[Power Apps requisition prototype]
```

Power Apps is an isolated session-based prototype, not a live ERP write-back path. Tableau uses an aggregated synthetic CSV extract. The RDL report is locally previewed, not published to an SSRS service.

## Scale and previously verified results

| Measure | Result |
|---|---:|
| Operational source tables | 33 |
| ERP records | 618,090 |
| Quality issues injected and detected | 1,127 |
| Detection precision / recall (synthetic issue set) | 100% / 100% |
| Integrity checks | 117 passed |
| Warehouse dimensions / facts / reference tables | 17 / 18 / 3 |
| Warehouse fact records | 539,892 |
| Logical reads, six indexed query benchmarks | 3,835 → 230 (94.0% reduction) |
| Revenue | LKR 16,326,805,208.01 |
| Gross profit | LKR 7,326,245,564.20 |
| Operating profit | LKR 6,716,038,170.49 |
| Weighted OEE | 58.80% |
| Order OTIF | 21.97% |
| Inventory snapshot value | LKR 146,906,519.33 |

These are results from the validated historical simulation. They do not represent an actual company's finances or operational performance. Final regression count and runtime should be taken from the generated validation evidence, not inferred from earlier phase totals.

## Main technologies

Python, pandas, NumPy, pytest, pyodbc; SQL Server 2022 Developer, T-SQL, SSMS, sqlcmd; dimensional modeling, SCD Type 1 and Type 2, SQL/Python ETL; SSAS Tabular, DAX, row-level security; Power BI Desktop, Tableau Public, Power BI Report Builder, XlsxWriter; Power Automate Desktop and Power Apps.

## Repository navigation

- `src/` — Python generation, quality, analytics, database, warehouse, ETL, semantic, reporting, automation and forecasting modules.
- `sql/` — database setup, reporting, warehouse, ETL and validation scripts.
- `tests/` — unit and integration tests arranged by domain.
- `semantic/ssas/` — tabular model artifacts.
- `reports/` — Power BI project files, report artifacts, forecasting exports and validation evidence.
- `apps/powerapps/` — requisition workflow prototype.
- `scripts/automation/` — attended reporting orchestration.
- `docs/final/` — final phase register, architecture, requirements, results and runbook.

## Local execution

Use the existing Windows virtual environment and local SQL Server instances (IM_ERP and IM_DW). The detailed operating sequence is in `docs/final/03_runbook_and_uat.md`. Review prerequisites before running setup scripts on a fresh machine. No production database deployment is claimed.

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest tests -q
python -m src.database.database_validator
python -m src.forecasting.planning
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File scripts/validation/run_final_validation.ps1
```

Report generation and analytics are read-only. Regression tests may use controlled, isolated transactions and test fixtures; run them only on the demonstration database.

## Forecasting results

Four models were compared using 2024 model selection and rolling 2025 backtesting. Seasonal Naive achieved lower product-level WAPE (42.20% vs 43.40%) and enterprise-level WAPE (9.92% vs 16.55%) than the product-selected strategy. The selected strategy had lower absolute bias. The provisional seasonal baseline for Q1 2026 is 348,440 units. These are forecasts from a historical simulation, not realized demand.

## Security and limitations

Windows integrated authentication for local database access; SSAS roles demonstrate factory-specific filtering. The source and reports are synthetic. The Power Apps prototype uses an in-memory collection; Power Automate is attended. No public production deployment, real-company data or paid connector is included. The 95% service-level assumption is an analytical approximation, not a guaranteed achieved service level.

See `docs/final/02_business_findings.md` for further interpretation and `docs/final/03_runbook_and_uat.md` for validation evidence and manual acceptance checks.
