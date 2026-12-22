# Phase 04 — Data Quality Assessment and Exploratory Analysis

## 1. Objective

Establish a reliable analytical foundation by assessing ERP data quality, implementing automated profiling and cleaning procedures, validating business integrity and conducting exploratory analysis across the major supply chain and financial domains of IM Apparel Manufacturing.

## 2. Data Quality Architecture

The data quality pipeline separates original reference data, simulated source extracts, cleaned records, quarantined records and validated analytical datasets.

| Directory | Purpose |
|---|---|
| `data/raw/master/` | Original ERP master data |
| `data/raw/transactions/` | Original ERP transactional data |
| `data/raw/extracts/` | Source extracts containing controlled data quality issues |
| `data/processed/cleaned/` | Cleaned and standardized records |
| `data/processed/quarantine/` | Records requiring investigation |
| `data/processed/validated/` | Approved analytical datasets |
| `data/processed/profiling/` | Data profiling and detection reports |
| `data/processed/validation/` | Integrity and reconciliation reports |
| `data/processed/eda/` | Analytical reports and visualizations |

The original ERP dataset remains unchanged throughout the data quality process.

## 3. Controlled Data Quality Issues

A reproducible issue injection process was implemented to simulate common enterprise data quality problems.

| Issue type | Injected issues |
|---|---:|
| Inconsistent date formats | 531 |
| Duplicate records | 393 |
| Unnecessary whitespace | 99 |
| Invalid categorical values | 47 |
| Negative quantities | 28 |
| Inconsistent capitalization | 12 |
| Orphan foreign keys | 10 |
| Missing descriptive values | 7 |
| **Total** | **1,127** |

The original dataset contained 618,090 records. Following controlled issue injection, the source extracts contained 618,483 records.

## 4. Automated Data Profiling

The profiling framework evaluates:

- Completeness
- Uniqueness
- Validity
- Consistency
- Referential integrity
- Numeric and temporal validity

Detected issues are classified according to severity and recorded in structured profiling reports.

### Detection Performance

| Metric | Result |
|---|---:|
| Injected issues | 1,127 |
| Detected issues | 1,127 |
| True positives | 1,127 |
| False positives | 0 |
| False negatives | 0 |
| Precision | 100% |
| Recall | 100% |
| F1-score | 100% |

These results apply specifically to the controlled issue injection scenario and do not guarantee equivalent performance on unseen enterprise data.

## 5. Data Cleaning and Standardization

The cleaning process applies rule-based corrections while maintaining an auditable record of modifications.

| Cleaning action | Count |
|---|---:|
| Corrected values | 642 |
| Removed duplicate records | 393 |
| Quarantined records | 47 |
| Recovered values | 38 |
| Assigned Unknown classifications | 7 |
| **Total actions** | **1,127** |

Cleaning techniques include:

- Exact duplicate removal.
- Whitespace normalization.
- Categorical standardization.
- ISO date conversion.
- Business-rule-based quantity recovery.
- Foreign key recovery using related transactional records.
- Explicit Unknown classification for unrecoverable descriptive attributes.
- Quarantine management.

Transactional quantities and financial amounts are not imputed using arbitrary statistical averages.

## 6. Post-Cleaning Validation

The post-cleaning validation process verifies structural integrity, business consistency and transactional completeness.

The 47 quarantined shipment records were released following validation of their identifiers and relationships. Their unresolved transportation modes were assigned an explicit Unknown classification.

| Dataset stage | Records |
|---|---:|
| Original ERP dataset | 618,090 |
| Source extracts | 618,483 |
| Cleaned dataset before quarantine release | 618,043 |
| Released shipment records | 47 |
| Final validated dataset | 618,090 |

The final analytical dataset contains 33 ERP tables and retains 54 unresolved descriptive attribute values.

The original ERP integrity framework contains 117 validation checks covering primary keys, foreign keys, inventory, procurement, production, sales, finance and temporal consistency.

Only validated datasets are permitted as inputs to the analytical modules.

## 7. Exploratory Data Analysis

### 7.1 Procurement and Supplier Performance

Implemented:

- Purchase order commitment analysis.
- Supplier expenditure analysis.
- Inbound delivery reliability.
- Procurement lead time analysis.
- Material rejection analysis.
- Outstanding purchase order analysis.
- Supplier performance classification.
- Material category expenditure analysis.

All 40 suppliers require review under the provisional supplier evaluation criteria.

### 7.2 Inventory and ABC Analysis

Implemented:

- Inventory valuation.
- Warehouse-level inventory analysis.
- Historical inventory trends.
- Stock health classification.
- Replenishment recommendations.
- ABC material classification.
- Daily inventory balance reconstruction.
- Inventory turnover and inventory days.

Key 2025 results:

| KPI | Result |
|---|---:|
| Raw material consumption | LKR 2,771,385,009.81 |
| Average raw material inventory | LKR 158,539,547.52 |
| Raw material inventory turnover | 17.48 |
| Raw material inventory days | 20.88 |
| Average daily closing finished goods inventory | LKR 0.00 |
| Finished goods turnover | Undefined |

Daily inventory values are reconstructed from the inventory movement ledger and reconciled against recorded inventory snapshots.

### 7.3 Production, OEE and Quality

Implemented:

- Production plan attainment.
- Accepted and rejected production analysis.
- Weighted Overall Equipment Effectiveness.
- Factory and production line performance.
- Downtime and idle time analysis.
- Manufacturing cost composition.
- Standard versus actual unit cost analysis.
- Quality defect Pareto analysis.

| KPI | Result |
|---|---:|
| Production orders | 11,745 |
| Planned production | 5,937,216 |
| Produced quantity | 4,256,818 |
| Accepted quantity | 4,107,813 |
| Rejected quantity | 149,005 |
| Production plan attainment | 71.70% |
| OEE | 58.80% |
| Rejection rate | 3.50% |
| Total production cost | LKR 8,978,177,830.79 |

Aggregate OEE is calculated using underlying production time and output measures rather than averaging individual OEE percentages.

### 7.4 Sales, Customer and Logistics Analysis

Implemented:

- Sales and revenue performance.
- Product category profitability.
- Domestic and export market analysis.
- Customer profitability.
- RFM customer segmentation.
- Sales backlog analysis.
- Order fulfillment analysis.
- Order-level OTIF.
- Shipment delivery performance.
- Freight expenditure analysis.
- Production and demand alignment.

| KPI | Result |
|---|---:|
| Sales orders | 17,038 |
| Customers | 100 |
| Sales invoices | 23,464 |
| Revenue | LKR 16,326,805,208.01 |
| Ordered quantity | 4,957,466 |
| Dispatched quantity | 4,119,900 |
| Outstanding quantity | 837,566 |
| Dispatch fulfillment | 83.10% |
| Order OTIF | 21.97% |
| Shipment on-time rate | 82.40% |
| Freight expenditure | LKR 360,917,260.84 |

Order-level and shipment-level delivery performance are calculated separately to avoid misleading service-level measurements.

### 7.5 Finance and Profitability

Implemented:

- Management profit and loss reporting.
- Annual financial performance.
- Gross and operating margin analysis.
- Budget versus actual expenditure.
- Departmental budget variance.
- Expense category analysis.
- Factory-level financial efficiency.
- Foreign exchange rate analysis.
- Currency-denominated revenue exposure.

| KPI | Result |
|---|---:|
| Revenue | LKR 16,326,805,208.01 |
| COGS | LKR 9,000,559,643.81 |
| Gross profit | LKR 7,326,245,564.20 |
| Operating profit | LKR 6,716,038,170.49 |
| Gross margin | 44.87% |
| Operating margin | 41.14% |
| Operating expenses | LKR 249,284,637.77 |
| Budget variance | LKR 3,760,637.69 |
| Budget variance percentage | 1.53% |

## 8. Technical Implementation

Reusable Python modules separate data quality processing and analytical business logic from notebook-based exploration.

| Component | Responsibility |
|---|---|
| `src/data_quality/source_extracts.py` | Controlled data quality issue generation |
| `src/data_quality/quality_rules.py` | Data quality rules and severity definitions |
| `src/data_quality/data_profiler.py` | Automated data profiling |
| `src/data_quality/profiling_evaluation.py` | Detection performance evaluation |
| `src/data_quality/data_cleaner.py` | Data cleaning and recovery |
| `src/data_quality/post_cleaning_validation.py` | Final validation and quarantine release |
| `src/data_quality/integrity_validator.py` | Structural and business integrity checks |
|