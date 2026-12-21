# ERP Data Architecture and Synthetic Data Generation

## 1. Overview

The Enterprise Supply Chain & Business Intelligence Platform uses a simulated enterprise resource planning system representing IM Apparel Manufacturing, a fictional Sri Lankan apparel manufacturing company.

The dataset supports procurement, inventory management, manufacturing, quality management, sales, logistics, financial reporting and business intelligence.

All records are synthetic and do not represent confidential information from an actual organization.

## 2. Simulation Configuration

| Parameter | Value |
|---|---|
| Organization | IM Apparel Manufacturing |
| Start date | 2023-01-01 |
| End date | 2025-12-31 |
| Simulation duration | 1,096 calendar days |
| Base currency | LKR |
| Random seed | 42 |
| Manufacturing factories | 3 |
| Warehouses | 6 |
| Production lines | 15 |
| Suppliers | 40 |
| Customers | 100 |
| Finished products | 60 |
| Raw materials | 80 |
| ERP tables | 33 |
| Total records | 618,090 |

## 3. Business Domain Architecture

The simulated ERP system incorporates concepts from the following SAP functional modules.

| SAP module | Business functionality |
|---|---|
| MM | Materials management, procurement and inventory |
| PP | Production planning and manufacturing |
| QM | Incoming material and production quality management |
| SD | Sales, distribution and customer fulfillment |
| FI/CO | Financial reporting and departmental cost management |

The implementation simulates ERP business processes using Python. It is not connected to an actual SAP installation.

## 4. Data Generation Architecture

The system follows a modular architecture with separate components for master data, supplier sourcing, BOM generation, product costing, procurement, inventory, production, quality, sales, logistics, exchange rates, financial management and inventory planning.

A central transaction simulator coordinates these components chronologically using a shared inventory ledger.

This architecture preserves operational relationships and prevents independently generated transactions from producing inconsistent business outcomes.

## 5. Master Data Generation

Nine master data tables define the organizational structure and business entities.

Supplier-material relationships support alternative sourcing and preferred supplier selection. Bills of materials define finished product material requirements, including expected wastage.

Standard product costs incorporate material, labour and manufacturing overhead components.

## 6. Procurement and Inventory Management

Procurement follows the purchase requisition, purchase order, inbound delivery and goods receipt lifecycle.

Supplier selection incorporates preferred supplier relationships, lead times, minimum order quantities and delivery reliability.

Partial deliveries, delayed deliveries and material rejections are simulated.

Only accepted material quantities are added to available inventory.

Inventory valuation uses the moving weighted average costing method. Inventory movements maintain opening and closing quantities and monetary balances.

Weekly and month-end snapshots support historical inventory reporting.

## 7. Production and Quality Management

Production assignments are driven by outstanding customer demand, finished goods buffer requirements, material availability and production line capacity.

The simulation combines make-to-order and make-to-stock manufacturing strategies.

Production records incorporate material consumption, downtime, manufacturing efficiency, accepted output and rejected output.

Incoming quality inspections reuse procurement rejection quantities to preserve cross-process consistency.

## 8. Sales and Logistics

Customer demand incorporates seasonal patterns, customer demand weights and product popularity.

The sales and logistics engines support customer orders, partial fulfillment, outbound deliveries, shipments and invoicing.

Sales invoices incorporate transaction currencies, synthetic daily exchange rates, revenue, inventory-based cost of goods sold and gross profit.

Outstanding customer orders and incomplete shipments are retained at the simulation cutoff.

## 9. Financial Management

Departmental budgets and operating expenses are generated at a monthly factory-department-expense-category grain.

Budget variance analysis supports management reporting.

Additional operating expenses exclude costs already represented in production costing and outbound freight to reduce double-counting.

## 10. Inventory Planning

Baseline material inventory policies are derived from estimated finished product demand, BOM requirements, factory production capacity and preferred supplier lead times.

The initial policy incorporates:

- Target cycle service level: 95%.
- Demand variability assumption: 30%.
- Additional inventory coverage: 14 days.
- Estimated company-wide daily product demand: 6,000 units.

Replenishment decisions consider on-hand stock, outstanding purchase quantities, reorder points, target stock and minimum order quantities.

These assumptions establish a baseline for later forecasting and inventory optimization.

## 11. Generated Dataset

| Table | Records |
|---|---:|
| factories | 3 |
| warehouses | 6 |
| production_lines | 15 |
| suppliers | 40 |
| customers | 100 |
| products | 60 |
| materials | 80 |
| supplier_materials | 237 |
| bill_of_materials | 330 |
| exchange_rates | 6,576 |
| inventory_policies | 240 |
| inventory_movements | 113,027 |
| inventory_snapshots | 75,735 |
| purchase_requisitions | 9,519 |
| purchase_orders | 9,519 |
| purchase_order_items | 9,519 |
| inbound_deliveries | 11,211 |
| goods_receipts | 11,211 |
| goods_receipt_items | 11,211 |
| quality_inspections | 22,953 |
| quality_defects | 104,531 |
| production_plans | 11,745 |
| production_orders | 11,745 |
| material_consumption | 66,208 |
| production_operations | 11,745 |
| sales_orders | 17,038 |
| sales_order_items | 17,038 |
| outbound_deliveries | 23,464 |
| outbound_delivery_items | 23,464 |
| shipments | 23,464 |
| sales_invoices | 23,464 |
| department_budgets | 1,296 |
| operating_expenses | 1,296 |
| **Total** | **618,090** |

## 12. Software Testing

The automated test suite contains 87 tests.

| Component | Tests |
|---|---:|
| Exchange rates | 3 |
| Inventory ledger | 9 |
| Procurement | 10 |
| Quality management | 9 |
| Production management | 10 |
| Sales management | 12 |
| Logistics management | 10 |
| Finance | 6 |
| Inventory planning | 9 |
| Integration testing | 9 |
| **Total** | **87** |

Execution result: 87 passed in 4.92 seconds.

## 13. Dataset Integrity Validation

The complete exported dataset was evaluated using 117 configured integrity checks.

| Validation category | Passed |
|---|---:|
| Primary keys | 33 |
| Foreign keys | 47 |
| Inventory | 12 |
| Procurement | 5 |
| Production | 1 |
| Sales | 3 |
| Finance | 5 |
| Temporal integrity | 11 |
| **Total** | **117** |

All configured integrity checks passed with zero failures.

The validation report is stored at:

`data/processed/validation/integrity_report.csv`

## 14. Data Dictionary

The data dictionary generator documents table grain, primary keys, configured foreign keys, observed column data types, missing values, distinct values and sample records.

Metadata outputs are stored under `data/processed/metadata/`.

## 15. Reproducibility

Execute the following commands from the project root using the configured Python virtual environment.

```powershell
python -m src.data_generation.master_data
python -m src.data_generation.supplier_materials
python -m src.data_generation.bill_of_materials
python -m src.data_generation.product_costing
python -m pytest tests -q
python -m src.data_generation.transaction_simulator
python -m src.data_quality.integrity_validator
python -m src.data_quality.data_dictionary
```

## 16. Assumptions and Limitations

- The ERP system represents simulated business processes rather than an actual SAP deployment.
- Exchange rates and business transactions are synthetic.
- Inventory policies use baseline assumptions rather than optimized parameters.
- Production scheduling uses heuristic prioritization.
- Physical warehouse capacity is not enforced.
- The procurement implementation uses one material line per purchase order.
- Inbound delivery records are generated upon receipt.
- Financial records represent management-level aggregates rather than complete accounting journals.
- Passing configured integrity checks does not establish that every possible business rule has been audited.

## 17. Phase Outcome

Phase 03 establishes a reproducible, relational and validated ERP source dataset for subsequent data quality assessment, operational database implementation, dimensional modeling, ETL development, business intelligence, forecasting and inventory optimization.