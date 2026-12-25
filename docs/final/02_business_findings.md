# Business findings from the synthetic 2023–2025 dataset

## Executive overview

| Metric | Result |
|---|---:|
| Revenue | LKR 16.3268 billion |
| Gross profit | LKR 7.3262 billion |
| Operating profit | LKR 6.7160 billion |
| Gross margin | 44.87% |
| Operating margin | 41.14% |
| Accepted production | 4,107,813 units |
| Weighted OEE | 58.80% |
| Order OTIF | 21.97% |
| Sales orders | 17,038 |
| Ordered units | 4,957,466 |
| Undispatched units | 837,566 |
| Overdue units | 730,898 |
| Latest inventory valuation | LKR 146,906,519.33 |

High simulated operating margins should not be interpreted as a real company's profitability or comprehensive accounting statements; the model includes only generated cost categories.

## Findings and recommended investigation

- Revenue increased from LKR 5.028 billion in 2023 to LKR 5.758 billion in 2025, while production demand coverage deteriorated from 87.81% to 77.78%. Investigate capacity allocation and production planning.
- Weighted OEE increased from 56.09% in 2023 to 60.16% in 2024 and 60.15% in 2025. Idle time (17.27% of planned minutes) and downtime (10.09%) are opportunities for investigation, not proven causal explanations.
- Material cost represented 89.96% of generated production costs. Stitching defects represented 35.17% of recorded production defects. Prioritize cost control and quality root-cause analysis.
- Procurement supplier classification placed all 40 suppliers in Needs Review under the proposed thresholds. Examine threshold suitability, delivery behavior and generated data distribution before assigning blame.
- Finished-goods daily closing balances are zero in the simulation, so finished-goods turnover is undefined, not zero. Raw-material turnover for 2025 is 17.48, approximately 20.88 inventory days.
- Overall budget variance was unfavorable by LKR 3.76 million (1.53%). Review spend by department and factory.
- Export revenue represented approximately 84% of simulated revenue. Review concentration and foreign-exchange assumptions without treating synthetic rates as market observations.

## Predictive analytics

| 2025 rolling backtest | Seasonal baseline | Product-selected models |
|---|---:|---:|
| Product-month WAPE | 42.200880% | 43.404099% |
| Enterprise-month WAPE | 9.922211% | 16.552424% |
| Bias | -7.768580% | -2.003433% |

Seasonal Naive performed better on most observed error metrics. A provisional choice based on this comparison requires a further, unseen validation period before claiming generalization. The selected strategy is retained as a comparison; both sets of forecasts are in the generated output.

| Forecast month | Product-selected quantity (rounded) | Seasonal Naive |
|---|---:|---:|
| Jan 2026 | 167,169 | 126,203 |
| Feb 2026 | 163,801 | 96,748 |
| Mar 2026 | 179,293 | 125,489 |
| Total | 510,263 | 348,440 |

The forecast horizon follows the simulation cutoff, not today's date. No actual Q1 2026 outcomes were included.

Inventory recommendations: 150 no reorder; 73 review reorder; 15 review snapshot; 2 review no observed consumption. Total 240 policies. The target service level (95%) and review horizon (30 days) are proposed planning assumptions. Recommendations do not automatically create purchase orders or guarantee service levels.

## Quality and performance evidence

The project demonstrated exact identification of 1,127 deliberately injected issues in the controlled reference/extract comparison. This result is not a general claim of perfect anomaly detection. Six indexed operational benchmark queries reduced aggregate logical reads from 3,835 to 230 (94%); it is not evidence of a 94% runtime reduction across the entire system. Report-query timeout mitigation was applied during automation; further workload-based tuning may be appropriate.
