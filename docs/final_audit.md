# Final Submission Audit

Basis: all four rendered pages of the original rubric, the final executed outputs, and the supplied Copilot screenshots. Unrendered PDF text was excluded. The [requirement matrix](requirements_checklist.md) lists evidence and pending items.

## Verified findings and corrections

| Finding | Correction or interpretation |
|---|---|
| The historical joins preserved 456,548 rows and 119,557,485 orders. All four SHA-256 hashes matched the discovery manifest. | Added a separate future-join audit. Each many-to-one join preserved all 32,573 row IDs, observation keys and their order. Each duplicate and unmatched count was zero. [Future join audit](../reports/metrics/test_merge_audit.json) |
| The loader previously accepted negative or fractional orders and allowed invalid dimension attributes to reach the join. | Counts must be finite, nonnegative and integral. The documented count contract specifies no positive minimum, so an explicit zero is accepted. There are no explicit zeros in the supplied history. Missing rows remain unobserved. Dimension keys and geographic codes must be finite and integral. Operating area must be finite and positive because it is a denominator. |
| Weekly mean was 824,534.38. Week 48 peaked at 1,303,457 and week 62 reached 380,065. The largest change upward was 113.67% in week 63. | Recomputed from the raw facts. Weekly totals track observed orders and depend on coverage. Removed the exploratory trend p-value from the client narrative because its ordinary regression standard error assumes independent residuals. |
| Estimated sales value was 31,922,771,040.11 in unspecified price units, the row-weighted discount was 5.7195%, and 14.8230% of observations had at least one promotion. | Confirmed the price, weighting and flag formulas. There were 116,101 historical checkout prices above base price and 32,937 observations above the upper IQR fence. Retained both. |
| The 80% crossing used 22 meals (81.18%) and five categories (81.40%). Beverages had 33.86% of orders. Center 13 led total and average weekly orders. | Reconciled totals, documented the crossing rule and distinguished TYPE_A’s network total from TYPE_B’s higher average across its centers. Area and demand correlate at 0.684 across 77 centers, with possible geography and capacity confounding. |
| Six meals had 222 missing network meal-weeks. There were 40,548 internal gaps across 2,129 center-meal pairs. | Absences remain unobserved. CV uses the sample standard deviation of observed meal-week totals divided by their mean. The 14-meal screen reflects both volume and CV. Meal 2290’s CV is 0.900. Changes in center participation can contribute to weekly variation. |
| The promotion table mixed row-weighted means with equal-pair tests and bootstrap intervals. | Aligned the headline means, percentage difference, Wilcoxon, rank-biserial effect and intervals with equal center-meal weights. The matched email plot now shows the distribution of pair means. Row-weighted diagnostics remain available separately. |
| The discount result printed a p-value of zero and treated repeated rows as independent in its naive significance calculation. | Reported Spearman 0.122 and Pearson 0.205 as descriptive. The discount-band comparison shows overlap with promotions and does not adjust for the full joint influence of menu, center, pricing or time. |
| The initial one-week-ahead validation used prior observed demand from inside the holdout. The original ten-week inference substituted predictions for those observations. | Retained the one-week diagnostic and made the recursive holdout the selection criterion. The recursive function explicitly rejects future outcome columns and overlapping history. The deck now reads the canonical forecast and promotion results and omits a stale test count. |

## Promotion estimand and inference

| Comparison | Control / promoted rows | Matched pairs | Old row-weighted uplift | Equal-pair uplift | Rank-biserial effect |
|---|---:|---:|---:|---:|---:|
| Email | 338,694 / 37,050 | 2,830 | 147.8% | 165.0% | 0.997 |
| Homepage | 338,548 / 49,855 | 2,928 | 146.5% | 152.5% | 0.985 |
| Both versus neither | 275,612 / 19,231 | 2,489 | 233.9% | 228.0% | 0.998 |

**Target estimand.** Among eligible center-meal pairs, average the promoted mean per pair and the comparison mean per pair with equal weight for every pair. The absolute difference is the difference of those means. Percentage uplift is 100 times the ratio of the promoted and comparison means minus 100. It is neither an average of the individual percentage changes nor an estimate that weights centers equally.

**Resampling and weighting.** For the main interval, draw the original number of pairs uniformly with replacement and keep their two condition means together. For the whole-center sensitivity analysis, draw the original number of eligible centers uniformly with replacement. Bring all matched pairs from each selected center into the replicate, including multiplicity when a center is selected twice. Pool the two sums of paired means and divide each by the sampled pair count. A center with more pairs contributes more to both pooled means. This preserves the equal-pair estimand. Switching to equal weighting of center means would answer a different question. An uplift interval is undefined if a bootstrap draw has a zero control mean. No such draws occur for the supplied data.

**Intervals.** The production bootstrap uses 2,000 draws and the 2.5th and 97.5th percentiles. The combined interval is **218.8%–237.4%** for resampled pairs and **215.9%–241.4%** for resampled centers. The separate earlier 5,000-draw raw-data check gave **219.0%–237.1%**. New tests reconstruct the equal-pair statistic and the whole-center resampling with deliberately unequal cluster sizes.

**Dependence and interpretation.** The whole-center procedure keeps within-center dependence intact. Pairs can still share meals and common campaign weeks across centers. Prices, targeting and timing can differ across conditions. Wilcoxon signed ranks assumes independent paired differences and symmetry for its usual location interpretation. Here the differences are asymmetric and share dependencies. The reported Wilcoxon test is nominal and does not provide cluster-robust significance. Extremely small p-values underflow to zero in floating point. A stored zero means below numerical precision. The effect sizes and intervals describe observational comparisons and cannot establish causality.

**Overlapping channels.** The email comparison can include homepage promotions on either side. The homepage comparison can include emailed observations on either side. The combined comparison uses both versus neither and excludes the single-channel rows. Each contrast has a separate matched cohort, so the three uplifts are not head-to-head causal effects. [Full promotion outputs](../reports/tables/promotion_effectiveness.csv)

## Forecasting before and after

The previous work’s exact-lag one-week diagnostic reproduced the prior-week MAE of **81.78** and Linear Regression MAE of **86.03** on **31,245** of 32,821 rows (95.2%). These values describe weekly updates with newly observed actuals. A fixed-origin forecast has no access to actuals after week 135.

| Method | One-week-ahead MAE, all rows | Ten-week recursive MAE, all rows |
|---|---:|---:|
| Previous-week baseline | 79.11 | 110.015 |
| Four-observation rolling average | 81.68 | 110.023 |
| Linear Regression | 84.12 | 116.23 |
| Random Forest | 65.26 | 83.32 |
| HistGradientBoosting, original features | 61.32 | 70.38 |
| HistGradientBoosting, extended temporal features | Not evaluated | **68.08** |

The final comparison trains on weeks 1–135 and scores the same 32,821 rows from weeks 136–145. The previous-week baseline uses the exact preceding week when present, then a trailing four-observation mean, then the training median. The original model already used relative week index, one-week lag and shifted four-observation mean and standard deviation. We evaluated one fixed extension using exact 2-, 4- and 13-week lags, shifted eight-observation mean and standard deviation, and a recent order difference. Exact lags remain missing when the pair-week is absent. Rolling observation windows can span gaps.

The prespecified promotion rule required lower MAE at all three earlier origins and on final holdout. The extension won the 96–105, 116–125 and 126–135 development windows. Pooled MAE moved from **85.55 to 83.86** over 98,062 shared rows. The smallest fold gain was **0.12 orders**. The final MAE was **68.08**, down **3.3%** from the original HistGradientBoosting and **38.1%** from the previous-week baseline. Repeated evaluation uses one network. No validated calendar information enters the model. [Rolling-origin results](../reports/tables/temporal_feature_backtests.csv)

The selected configuration refit through week 145 and produced **32,573** recursive forecasts for weeks 146–155. Tests reconstruct the exact lags, rolling statistics and recent change from historical actuals and earlier predictions, and reconcile every forecast key to the source. The forecasts sum to **7,337,222** orders, compared with **7,376,651** in the prior configuration. Actual future outcomes are unavailable. Use requires knowing the menu, prices and planned promotions. The public forecast table aggregates predictions by week. [Forecast metrics](../reports/metrics/model_metrics.json) · [Weekly forecast totals](../reports/tables/future_demand_by_week.csv)

## Temporal verification and limitations

- The raw files contain date-like labels consistent with the sequence across 155 weeks. The assignment gives no verified real calendar mapping. The analysis uses integer weeks and excludes month, year, events and holidays.
- Historical network totals cover all 145 weeks. Observed center–meal combinations ranged from 2,786 to 3,359, with 76–77 centers and 45–51 meals per week. Trailing 4-, 8- and 13-week descriptive means require complete week windows. The series-wide fitted slope is slightly positive (324 orders per week), while the last 13-week mean is 3.6% below the first. The 13-week CV fell from 18.7% to 10.0% between those windows. A robust threshold flagged nine large week-to-week shifts for review, including the 113.7% week-63 rebound. The same pairs rose 107.9%. Exposure to promotions, pricing and observation coverage also moved. The data lacks a causal design and a measure of actual product availability. [Weekly diagnostics](../reports/tables/weekly_temporal_diagnostics.csv) · [Segment changes](../reports/tables/temporal_segment_changes.csv)
- Detrended autocorrelation was 0.258 at one week, 0.201 at eight weeks, and 0.106 at 52 weeks. The strongest periodogram peak in the full sample was near 3.8 weeks, with about 8.1% of power in the screened band. The strongest peak changed from about 3.8 to 7.3 weeks between halves. Only two complete 52-week blocks plus 41 weeks are available. These exploratory checks do not support a stable seasonal planning rule. No STL components or calendar features were used. [Temporal metrics](../reports/metrics/temporal_metrics.json)
- Across 93 relative 52-week comparisons, median change was **+6.6%** for all rows and **+0.5%** for coincident center–meal pairs. The median common-pair share of later observations was 90.4%. Matching improves coverage comparability while price, marketing and location-level operating conditions may still vary. [Comparable-week results](../reports/tables/relative_52_week_demand.csv)

## Verification performed

- The publication suite returned **46 passed in 17.14 seconds**, including checks on the public forecast summary and Arabic deck. The full pipeline previously ran on Python 3.12, and the notebook executed all 13 code cells in order (28 cells total). All four original data files still match their reference hashes.
- The independent review rebuilt weekly totals, 4-, 8- and 13-week means, detrended lag-52 autocorrelation and matched 52-week medians from raw records. It scored all six final-holdout candidates using source actuals. Existing promotion results were reproduced independently before the update and kept their reference hashes.
- Added focused tests for exact lags, missing weeks, relative comparisons, date-like label semantics, autocorrelation, forecast leakage and inference feature parity. Kept the two original Skills and two Rules. They already cover temporal leakage and evidence reporting. Their detailed workflows and manual status appear in the [Arabic guide](project_structure_ar.md) and [Copilot log](copilot_manual_test.md).
- Native PowerPoint opened and exported the **27-slide Arabic pitch**, including four appendix slides. All visible slides and nine native chart datasets were verified. The public deck removes speaker notes and personal document properties. [Presentation checks](presentation_validation_ar.md)
- The publication checks compare the review manifest with the staged tree, verify raw file exclusions and check public text, Office parts, metadata and documentation links.

## Reproducibility and data protection

- Kept the existing entry point. Added `src/temporal.py` for the descriptive time-series methods, and extended `src/modeling.py` with the fixed feature study and selected test inference. The notebook reuses shared analysis functions and reads canonical JSON/CSV for the temporal results and forecast comparison.
- Full reproduction needs the four supplied CSVs. The published forecasts are weekly aggregates, and the evaluation uses aggregate tables and model metrics. The row-level files needed for the local tests retain their original data and stay outside the repository.
- Published center and meal summaries omit dimension fields that would allow readers to extract the supplied lookup tables directly. The omission changes no reported result. The [Arabic technical guide](project_structure_ar.md) shows the execution flow.

## Estimated rubric score

| Area | Estimate | Basis |
|---|---:|---|
| Setup and Copilot customization | 17/20 | Workspace discovery and reported live cases documented. Some full trace evidence and the university submission remain open. |
| Data preparation | 15/15 | Hashes, schemas, joins, row totals and cleaning decisions reconciled. |
| Analysis and KPIs | 24/25 | All six questions and KPI formulas verified. Campaign and shared-meal dependence limits the statistical evidence. |
| Figures and verification | 20/20 | Eight unchanged source figures, three new time-series figures and audited forecasts reproduced locally. |
| Report and presentation | 19/20 | Client summary, Arabic slides and native export verified. The live class presentation remains open. |
| **Mandatory subtotal** | **95/100** | Reviewer estimate. |
| Forecasting bonus | **10/10** | Final ten weeks compared with the prior-week baseline by MAE, then applied to the future test rows with a purchasing explanation. |
| **Total** | **105/110** | The instructor may allocate deductions differently. |

## Remaining manual delivery

1. Obtain the complete execution trace for the unrelated promotion prompt and evidence of `AGENTS.md` inclusion on a real request. Capture a genuine Find Skills result and visible invocation or rule-read events if the instructor requires screenshot-level proof. [Actual manual test record](copilot_manual_test.md)
2. Deliver the classroom presentation.
3. Submit the [public repository URL](https://github.com/FaresAlnamla/food-demand-analysis) through the university’s submission channel.

### Ready-made skill follow-up

[CSV Workbench](../.github/skills/csv-workbench/SKILL.md) was adapted from the upstream example for a read-only weekly summary. The local playbook verified the required columns, found zero missing required cells and zero duplicate week keys, and reproduced the client report’s totals and extrema. The visible PDF requires a Find Skills search and two original skills under the 20-point setup section. It does not name CSV Workbench individually. Copilot invocation evidence is pending. [Verification record](copilot_manual_test.md#ready-made-csv-workbench)
