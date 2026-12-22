# Enterprise Supply Chain & Business Intelligence Platform

## Consolidated Business Insights and Recommendations

**Organization:** IM Apparel Manufacturing  
**Analysis period:** January 2023 – December 2025  
**Reporting currency:** LKR  
**Data source:** Validated synthetic ERP dataset

## 1. Executive Summary

The exploratory analysis evaluated procurement, inventory, production, quality, sales, logistics and financial performance across an integrated ERP dataset containing 618,090 records distributed across 33 operational tables.

IM Apparel Manufacturing generated LKR 16.33 billion in revenue, LKR 7.33 billion in gross profit and LKR 6.72 billion in operating profit during the analysis period.

Despite positive profitability, the organization faces significant operational challenges related to supplier performance, manufacturing efficiency, production capacity, order fulfillment and customer delivery reliability.

Customer demand increased by 21.51% between 2023 and 2025, while accepted production increased by only 7.63%. This imbalance represents a major operational improvement opportunity.

## 2. Data Quality and Governance

Controlled data quality testing introduced 1,127 issues into simulated ERP source extracts.

The automated profiling process detected all injected issues, achieving 100% precision and recall within the controlled testing scenario.

Cleaning, recovery, deduplication and controlled quarantine release produced a validated dataset containing 618,090 records.

The original integrity validation completed 117 checks successfully.

A total of 54 unresolved descriptive attribute values were retained using an explicit Unknown classification to preserve transactional and financial completeness.

Recommendations:

- Implement automated data quality monitoring.
- Enforce primary and foreign key constraints.
- Maintain standardized master data domains.
- Establish exception handling and data correction workflows.
- Monitor the financial impact of incomplete master data.

## 3. Procurement and Supplier Performance

All 40 suppliers require performance review under the provisional supplier evaluation criteria.

Supplier performance monitoring should consider procurement commitment, delivery reliability, lead time, outstanding purchase quantities and material rejection rates.

Recommendations:

- Establish supplier performance scorecards.
- Prioritize high-spend suppliers with weak delivery or quality performance.
- Monitor overdue purchase orders.
- Evaluate alternative sourcing arrangements.
- Validate supplier performance thresholds against contractual requirements.

## 4. Inventory Performance

Raw material inventory turnover reached 17.48 times in 2025, representing approximately 20.88 inventory days.

Annual raw material consumption amounted to LKR 2.77 billion, with an average daily inventory valuation of LKR 158.54 million.

Average daily closing finished goods inventory was zero during 2025. Finished goods turnover is therefore undefined using daily closing balances.

This result indicates rapid absorption of available finished goods by customer demand, but does not measure intraday inventory holding.

Recommendations:

- Implement inventory health monitoring.
- Apply ABC inventory classification.
- Monitor stockout and excess inventory risks.
- Establish demand-driven safety stock and reorder policies.
- Integrate open purchase quantities into replenishment decisions.

## 5. Production and Quality Performance

Total planned production amounted to 5,937,216 units, while actual production reached 4,256,818 units.

Accepted production amounted to 4,107,813 units, with 149,005 rejected units.

Key manufacturing indicators:

| KPI | Result |
|---|---:|
| Production plan attainment | 71.70% |
| Good output attainment | 69.19% |
| Availability | 72.65% |
| Performance | 83.88% |
| Quality | 96.50% |
| Overall Equipment Effectiveness | 58.80% |
| Rejection rate | 3.50% |
| Downtime rate | 10.09% |
| Idle time rate | 17.27% |

Stitching defects and measurement errors collectively represent 55.13% of recorded finished product defects.

Materials account for 89.96% of total manufacturing costs.

IM Biyagama achieved the highest factory-level OEE at 60.63%, while IM Koggala recorded the lowest at 56.39%.

Recommendations:

- Investigate production downtime and idle time.
- Prioritize stitching and measurement quality improvements.
- Monitor material utilization and manufacturing cost variances.
- Evaluate production line capacity and scheduling.
- Investigate the causes of lower OEE at IM Koggala.

## 6. Sales and Customer Performance

The organization processed 17,038 sales orders from 100 customers.

Total customer demand amounted to 4,957,466 units, with 4,119,900 units dispatched and 837,566 units awaiting dispatch.

Outstanding sales order value amounted to LKR 3.70 billion.

Annual production demand coverage declined from 87.81% in 2023 to 77.78% in 2025.

Activewear generated the highest revenue among known product categories, while Workwear recorded the lowest dispatch fulfillment rate at 79.35%.

Champions and Loyal customers collectively accounted for 33% of customers and 56.46% of 2025 revenue.

Recommendations:

- Align production capacity with customer demand.
- Establish backlog monitoring and prioritization.
- Improve fulfillment for high-value customers.
- Investigate category-specific production constraints.
- Monitor customer engagement through RFM segmentation.

Outstanding order value should not be interpreted as confirmed lost revenue. RFM classifications represent relative purchasing behavior rather than validated churn predictions.

## 7. Logistics Performance

Order-level On Time In Full performance was 21.97%, compared with a shipment-level on-time rate of 82.40%.

A total of 12,844 eligible orders failed OTIF requirements, and 730,898 units remained overdue and undelivered.

Export OTIF was 20.94%, compared with domestic OTIF of 27.48%.

Total freight expenditure amounted to LKR 360.92 million.

Air freight accounted for approximately 20.79% of shipments but 53.73% of freight expenditure.

Recommendations:

- Monitor customer-level delivery commitments.
- Implement overdue order alerts.
- Improve coordination between production and logistics.
- Evaluate shipment consolidation opportunities.
- Assess transportation cost and delivery time trade-offs.

## 8. Financial Performance

| Financial KPI | Result |
|---|---:|
| Revenue | LKR 16,326,805,208.01 |
| Cost of goods sold | LKR 9,000,559,643.81 |
| Gross profit | LKR 7,326,245,564.20 |
| Gross margin | 44.87% |
| Freight expenditure | LKR 360,917,260.84 |
| Operating expenses | LKR 249,284,637.77 |
| Operating profit | LKR 6,716,038,170.49 |
| Operating margin | 41.14% |

Operating profit increased approximately 21.82% between 2023 and 2025.

Total operating expenditure exceeded its allocated budget by LKR 3.76 million, representing an unfavorable variance of 1.53%.

Sales and Marketing recorded the largest departmental budget variance at LKR 1.58 million.

IM Katunayake was the only factory operating below its allocated operating expense budget.

Foreign currency invoices accounted for 84.11% of total revenue, indicating significant currency-denominated revenue exposure.

Recommendations:

- Monitor manufacturing cost and profitability variances.
- Implement monthly budget versus actual reporting.
- Investigate marketing expenditure effectiveness.
- Evaluate freight optimization opportunities.
- Monitor foreign currency revenue exposure.

## 9. Proposed Performance Targets

| KPI | Baseline | Initial Target | Long-Term Target |
|---|---:|---:|---:|
| OEE | 58.80% | 65% | 75% |
| Production plan attainment | 71.70% | 80% | 90% |
| Rejection rate | 3.50% | 3% | 2% |
| Production demand coverage | 77.78% | 85% | 95% |
| Dispatch fulfillment | 83.10% | 90% | 97% |
| OTIF | 21.97% | 50% | 90% |
| Shipment on-time rate | 82.40% | 90% | 95% |
| Budget overspending | 1.53% | ≤1% | ≤0% |

These targets are provisional project assumptions and require management approval and feasibility assessment in a real organization.

## 10. Strategic Implementation Priorities

### Priority 1 — Customer Fulfillment

- Production and demand alignment.
- Backlog monitoring.
- OTIF improvement.
- Overdue order notifications.

### Priority 2 — Operational Efficiency

- Manufacturing OEE monitoring.
- Supplier performance management.
- Material availability and inventory optimization.
- Quality defect reduction.

### Priority 3 — Financial Performance

- Manufacturing cost monitoring.
- Budget variance reporting.
- Freight expenditure optimization.
- Product and customer profitability analysis.

### Priority 4 — Data Governance and Automation

- Centralized relational database.
- Automated ETL pipelines.
- Dimensional data warehouse.
- Consistent enterprise KPI definitions.
- Automated reporting and exception workflows.

## 11. Analytical Limitations

- All business records and exchange rates are synthetically generated.
- The controlled data quality detection results do not establish equivalent performance on unseen real-world data.
- Observed relationships between procurement, production, inventory and customer fulfillment do not establish causality.
- Factory-level unit cost comparisons are not adjusted for product mix.
- Customer RFM segments are descriptive and do not constitute churn predictions.
- Freight comparisons are not adjusted for shipment weight, distance or contractual terms.
- Daily closing inventory balances do not capture intraday inventory holding.
- Financial reporting uses simplified management accounting conventions.
- Taxation