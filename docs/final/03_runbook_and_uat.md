# Local runbook and final acceptance checklist

## Environment

Windows with SQL Server 2022 Developer, SSMS, sqlcmd, ODBC Driver 17, Python 3.12 virtual environment and project requirements. SSAS Tabular and Power BI Desktop for the semantic/reporting demonstration. Tableau Public browser account for the public synthetic workbook. Power BI Report Builder local preview. Power Automate Desktop and authorized Power Apps account for the operational prototype. Do not provision paid services, Docker, Oracle, WSL or virtual machines for this scope.

## Reproduce existing validated environment

1. Keep IM_ERP and IM_DW backups separately from the public repository. Use the original ordered SQL scripts and data generation/quality modules for fresh setup; inspect deployment order and paths before executing.
2. Activate the existing environment, install project requirements if necessary, and keep secrets out of tracked files. Do not commit the virtual environment, raw generated bulk data, credentials, cached BI files or database backups.
3. Use source readiness and operational database validation before refreshing warehouse ETL. Do not rerun destructive database creation against an existing environment.
4. Deploy or refresh the tabular model from the existing semantic scripts; confirm the warehouse is ready before processing. Review factory RLS as each role.
5. Open saved Power BI projects and refresh only as appropriate. Tableau uses the synthetic monthly extract. Preview the RDL in Report Builder.
6. Use `python -m src.reporting.excel_report --output <new-path.xlsx>` or the existing Power Automate reporting workflow. It produces unique execution directories.
7. Use `python -m src.forecasting.planning` for a new time-stamped forecasting report. Seasonal baseline outputs can be reproduced from the corresponding 2025 months in demand_history.csv.

## Automated acceptance

From the project root, with both databases and dependent local services available:
```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File scripts/validation/run_final_validation.ps1
```
The script runs full regression, operational database reconciliation and frozen warehouse KPI/grain checks. Review its timestamped evidence under reports/validation. Treat any failure or unexpected skipped test as requiring review. The script checks artifact existence, not runtime behavior. It cannot validate or publish cloud reports by itself.

## Manual UAT checklist

Mark pass, fail, or not applicable, and record the actual date/result/evidence during final sign-off:

- [ ] All regression tests passed; skipped tests reviewed; actual count retained in JUnit output.
- [ ] IM_ERP validator confirms 33 tables, 618,090 records and READY, no unexpected/mismatched values.
- [ ] Warehouse final checks pass: 18 facts, 539,892 fact records, executive KPI totals and trusted fact/reference foreign keys.
- [ ] SSAS model processed; executive and factory role visibility verified (no cross-factory exposure).
- [ ] Power BI enterprise and monthly pages open with working filters and matching totals.
- [ ] Tableau dashboard opens with 3 worksheets; synthetic-data sharing approved; local workbook or saved public URL retained if available.
- [ ] RDL preview works for All years and 2025; 2025 PDF export retained.
- [ ] Excel-compatible report and companion HTML/audit export open and match controls.
- [ ] Power Automate Desktop reports success; each execution creates a new folder; intentional invalid command or controlled failure produces failure notification, not success.
- [ ] Inventory alert counts reconcile to policies; no automatic warehouse writes occur.
- [ ] Power Apps valid submission, invalid quantity rejection, approval, rejection, and KPI update work; processed buttons are disabled; local app file exported if authorized.
- [ ] Forecast output has 60 products, 180 future product-month rows and 240 policy recommendations; baseline comparison and assumptions recorded.
- [ ] Repository excludes credentials, raw caches, private tenant data and database backups; only intentional artifacts are staged.
- [ ] README and final documentation reviewed; local project can be presented from the recorded evidence.

## Measured performance

Retain the earlier six-query index benchmark (logical reads 3,835 before / 230 after). The final validation script records elapsed seconds for each gate, not a controlled index A/B experiment. Report timeouts were extended during orchestration; if long queries recur, capture SQL waits, blocking sessions and plans and review indexes/aggregation. Do not terminate unknown SQL sessions or weaken constraints simply to pass tests.

## Known limitations

Synthetic ERP and exchange rates; fixed cutoff; zero closing finished-goods inventory; no commercial accounting ledger; no production/cloud deployment; Tableau public synthetic extract; Report Builder local preview; attended PAD flow; Power Apps in-memory app and simulated approval; no production security claim. No Oracle integration. Forecasts are not validated on post-2025 real demand. Safety-stock calculations assume a simplified stationary demand model.

## Sign-off

Complete after reviewing actual generated evidence. Record the final regression count and date, any failures or acceptable skips, artifact paths and manual verification notes. Do not claim final acceptance where an artifact has only been generated or a preview has not been exercised.
