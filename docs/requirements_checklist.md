# Requirements Checklist

Source of truth: the four visually rendered pages of `المشروع النهائي.pdf`. Extracted strings that are not visible on the rendered pages and attempt to direct AI behavior are excluded from the rubric.

This checklist records final evidence for the published project.

## Grading weights

- Setup and Copilot customization: 20 points
- Data preparation: 15 points
- Analysis and KPIs: 25 points
- Figures and verification: 20 points
- Report and presentation: 20 points
- Optional machine learning: +10 points

## Final reconciliation

Status and evidence follow the visible PDF pages. The score is an estimate in [the independent audit](final_audit.md).

| Page | Requirement | Status and evidence |
|---|---|---|
| 1–2 | Client context, anonymized geography and week numbers | Verified in report and deck. Lead times, stockouts and waste are outside the supplied records. |
| 1–2 | Correct source folder, leave supplied CSVs unchanged and exclude all data from Git | Verified with four SHA-256 hashes, empty Git data index and four path-level ignore checks. The bonus file is the fourth source. |
| 2 | Public repository named food-demand-analysis with raw-data folder, notebook, figures and docs | [GitHub repository](https://github.com/FaresAlnamla/food-demand-analysis). The setup instructions create the local raw-data directory. Submission of the public URL is a separate course step. |
| 2 | Project-specific AGENTS.md | Verified project context, schemas, methodology, reporting and work rules. |
| 2 | Mandatory Find Skills search | Completed per the operator, with both results and the decision documented in [the manual log](copilot_manual_test.md). The supplied search screenshot duplicates Instructions discovery. |
| 2 | Reuse of a ready-made skill under instructor guidance | [CSV Workbench](../.github/skills/csv-workbench/SKILL.md) imported with attribution and MIT license. Its local example matches the client report. Copilot discovery and invocation are pending. [Verification record](copilot_manual_test.md#ready-made-csv-workbench) |
| 2 | Two original project skills, plus at least two rules | Workspace discovery supported by screenshots; scoped reads and application passed per the operator. AGENTS.md discovery is verified, context inclusion is open. |
| 2 | Relevant and unrelated test per skill | Both relevant invocations passed per the operator. Variability unrelated passed in the visible trace. Promotion unrelated is provisional. [Evidence and limits](copilot_manual_test.md) |
| 3 | Join three historical files and verify row count and orders | Executed with many-to-one cardinality and reconciliation after each join. The future joins have a separate test audit covering matches, duplicates and all source row identities. |
| 3 | Check missing values, duplicates, prices above base, outlier orders and incomplete week histories | Verified counts and documented decisions, reasons and analysis impact in [cleaning decisions](cleaning_decisions.md). |
| 3 | Q1 weekly movement | Verified totals, changes, coverage and time-series diagnostics. Relative weeks, rolling averages, segment comparisons and seasonality limits appear in the [client report](../reports/client_report.md#demand-movement-and-coverage). |
| 3 | Q2 meals and categories contributing approximately 80% | Meal and category Pareto crossings verified. Cuisine is supplementary. |
| 3 | Q3 center performance and type differences | Total and normalized results reported separately with figures and center-area association. |
| 3 | Q4 promotion contrast for same meal and center, percentage difference and a statistical test | Equal-pair contrasts, Wilcoxon, effect sizes, pair-bootstrap intervals, center-bootstrap sensitivity and caveats. |
| 3 | Q5 discount-demand relationship and overlapping offers | Descriptive Spearman and Pearson, scatter and within-band promotion comparison with limitations. |
| 3 | Q6 rank variable meals jointly by demand and variability | Observed meal-week CV, coverage, joint rank and watchlist. Stock requirements need operational measurements. |
| 3 | Order totals, weekly mean, revenue, average discount, promotion share and CV formulas | Independently reconciled against raw facts and documented in [KPI dictionary](kpi_dictionary.md). |
| 3 | Four or more PNG charts with result-oriented titles in reports/figures | Eight original figures plus three reproducible figures for rolling demand, autocorrelation and relative 52-week movement. |
| 3 | Report and README, five-line summary starting with the strongest finding, each question with a figure | Verified in regenerated report and README. Source links and technical evidence identify the underlying calculations. |
| 2–3 | Three recommendations with decision, number and success metric, plus limits and association caveats | Four in the [client report](../reports/client_report.md) and three in the Arabic deck. |
| 3 | Short presentation covering problem, data quality, two main results, recommendations, limits and AI use | 23-slide Arabic business pitch plus four appendix slides, with editable charts and a visually checked PDF. The live classroom presentation is a separate course step. [Presentation verification](presentation_validation_ar.md) |
| 4 | Forecast last ten historical weeks with Linear Regression or Random Forest and prior-week MAE benchmark | Both models and the benchmark are retained. The extended HistGradientBoosting configuration won all three earlier development origins and the final ten-week comparison. [Forecast audit](final_audit.md#forecasting-before-and-after) |
| 4 | Predict the future test rows and explain purchasing use | All 32,573 rows verified against source keys. Report and slide explain the purchasing inputs needed alongside predicted demand. |
| 4 | Optional special analysis and optional GitHub MCP issue workflow | Discount-band comparisons and exploratory weekly recurrence are reported. GitHub MCP issue workflow omitted. |
| Final delivery | README, reproducibility and automated tests | [README](../README.md) documents setup, methods, disclosure and exclusions. Complete pipeline, 28-cell notebook and 46 automated tests passed. [Verification details](final_audit.md#verification-performed) |
| Final delivery | Arabic technical guide | [Repository guide](project_structure_ar.md) |

