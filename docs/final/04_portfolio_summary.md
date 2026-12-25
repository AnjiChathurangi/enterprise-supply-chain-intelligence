# Portfolio presentation

**Project title:** Enterprise Supply Chain Intelligence & BI Platform  
**Organization:** IM Apparel Manufacturing (synthetic case study)

## Short description

Designed and implemented an end-to-end enterprise supply chain intelligence platform covering ERP simulation, data quality, SQL Server, dimensional warehousing, ETL, SSAS/DAX semantic modeling, operational BI, reporting automation and predictive inventory planning for a synthetic apparel manufacturer. Integrated 618,090 ERP records across 33 operational tables and 539,892 warehouse fact records. Implemented data reconciliation, factory-level access demonstrations, reporting workflows and time-based demand forecasting. This is a local portfolio implementation, not a deployed commercial ERP.

## Suggested CV bullets

- Built a SQL Server ERP and dimensional BI platform using Python, T-SQL and ETL for 618,090 synthetic ERP records, 17 dimensions and 18 fact tables; validated 117 source integrity checks.
- Developed SSAS Tabular/DAX measures, factory-level RLS demonstrations and Power BI/Tableau reporting for procurement, production, inventory, fulfillment and finance; reduced logical reads by 94% across six controlled index benchmarks.
- Automated operational reporting and replenishment alerts with Python and Power Automate Desktop; built a Power Apps requisition prototype and compared four demand forecasting models using rolling backtesting (Seasonal Naive enterprise WAPE 9.92%).

## Suggested demonstration order (5–8 minutes)

1. Explain manufacturing business problem and source-to-report architecture.
2. Show data validation and SQL Server tables/index performance evidence.
3. Explain fact grain, conformed dimensions, SCD2 and ETL readiness.
4. Open executive Power BI view, illustrate OEE and OTIF, and explain factory RLS.
5. Demonstrate the attended automation and RDL/Excel/Tableau report artifacts.
6. Show inventory priorities and Power Apps prototype; state no live SQL write-back.
7. Compare forecast candidates and explain why the simpler baseline performed better.
8. Close with limitations, test evidence and next steps for a production implementation.

## Evidence to capture locally

A screenshot of the Power BI executive dashboard, warehouse diagram or SSAS model, Tableau dashboard, paginated preview, Power Apps requisition screen and final validation summary. Use synthetic data only. Hide school account identifiers, local personal paths, credentials or confidential tenant information before adding screenshots to a public portfolio.

Portfolio publishing, Git remote setup and public deployment are separate user-authorized actions. Do not imply they were completed when only local artifacts exist.
