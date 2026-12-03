# Food Demand Intelligence

Food Demand Analysis is a reproducible decision-support prototype for a meal-delivery network. Purchasing can prioritize ingredients, operations can investigate demand shifts and marketing can choose suitable campaigns to test.

[GitHub repository](https://github.com/FaresAlnamla/food-demand-analysis)

Start with the [client report](reports/client_report.md), [Arabic technical report](docs/project_structure_ar.md), [executed notebook](notebooks/food_demand_analysis.ipynb), or Arabic presentation ([PowerPoint](reports/presentation/food_demand_analysis_ar.pptx) · [PDF](reports/presentation/food_demand_analysis_ar.pdf)).

## Findings

- 119,557,485 orders across 145 weeks. Mean weekly demand was 824,534 orders.
- 22 of 51 meals represented 81.2% of orders. Beverages led categories with 33.9%.
- 14 meals had both above-or-equal-median volume and relative variability. Combined email and homepage promotion was associated with 228.0% higher matched demand. The comparison is observational.
- HistGradientBoosting had the lowest recursive MAE at 68.08, versus 110.02 for the previous-week baseline on 32,821 shared validation rows. In this holdout, the selected model reduced MAE by 38.1% versus the previous-week baseline.
- Across 93 52-week comparisons, median change was +6.6% across all rows and +0.5% for comparable center–meal pairs. Recurrence was insufficiently stable to assume calendar seasonality. [Temporal metrics](reports/metrics/temporal_metrics.json)

### Forecast comparison

| Method | One-week-ahead MAE | Recursive 10-week MAE |
|---|---:|---:|
| Previous-week baseline | 79.11 | 110.02 |
| Historical rolling-average baseline | 81.68 | 110.02 |
| Linear Regression | 84.12 | 116.23 |
| Random Forest | 65.26 | 83.32 |
| HistGradientBoosting | 61.32 | 70.38 |
| HistGradientBoosting with additional temporal features | Not evaluated | 68.08 |

Training used weeks 1–135. Recursive validation covered weeks 136–145. The selected method generated 32,573 predictions for weeks 146–155. MAE is the average absolute error in orders per evaluated observation. [Forecast metrics](reports/metrics/model_metrics.json) · [Weekly forecast totals](reports/tables/future_demand_by_week.csv)

The longer-history candidate won 3 of 3 earlier origins. On the final holdout it scored 68.08, compared with 70.38 for the original HistGradientBoosting. [Rolling-origin backtests](reports/tables/temporal_feature_backtests.csv)

## Data and methods

| Input file, placed in data/raw/ | Purpose |
|---|---|
| train.csv | Observed demand by center, meal and week, with prices and promotion flags |
| meal_info.csv | Meal category and cuisine by meal ID |
| fulfilment_center_info.csv | Center type, anonymized location and operating area by center ID |
| test.csv | Future predictor rows. Actual order counts are unavailable. |

Python 3.12, pandas and NumPy handle validation, joins and aggregation. SciPy supports statistical comparisons. scikit-learn fits forecasting models, Matplotlib and seaborn generate figures, Jupyter presents the analysis, and pytest verifies the implementation.

The analysis checks many-to-one joins and stable historical totals, calculates KPIs and Pareto concentration, compares promotion conditions within the same center and meal, and measures relative variability from observed weekly history. [Cleaning decisions](docs/cleaning_decisions.md) · [KPI definitions](docs/kpi_dictionary.md) · [Promotion inference](docs/final_audit.md#promotion-estimand-and-inference) · [Discount-band comparison](reports/tables/discount_promotion_interaction.csv)

## Running the project

From the repository root, place the four original CSVs in data/raw/. The pipeline verifies their SHA-256 hashes. Use Python 3.12:

~~~text
python -m venv .venv
# Activate .venv for your shell, or use its Python executable below.
python -m pip install -r requirements.txt
python main.py
python scripts/execute_notebook.py
python -m pytest -q
~~~

The pipeline refreshes the results, report, README and notebook template. The next command executes the notebook and saves its displayed outputs. Open the [executed notebook](notebooks/food_demand_analysis.ipynb) directly for review, or select the project environment in Jupyter and run all cells after the pipeline. The notebook reads detailed model results without refitting the models.

## Repository map

~~~text
.github/       Copilot Skills and scoped Rules
data/raw/      Four original CSVs, local only
src/           Data, temporal and statistical analysis, forecasting and reporting
notebooks/     Executed classroom walkthrough
reports/       Figures, metrics, analytical tables, client report,
               weekly forecast totals and Arabic PPTX/PDF
docs/          Arabic technical report, requirements and Copilot evidence
scripts/       Notebook execution and presentation generation
tests/         Data, statistics, forecasting and output checks
AGENTS.md      Project-wide guidance
main.py        Pipeline entry point
requirements.txt and .gitignore
~~~

## Copilot and verification

The [project-wide guidance](AGENTS.md) sets the data contract and reporting standards. The [promotion](.github/skills/promotion-effectiveness-analysis/SKILL.md) and [variability](.github/skills/demand-variability-inventory-analysis/SKILL.md) Skills give task-specific analytical procedures. The [data integrity](.github/instructions/data-integrity.instructions.md) and [statistical reporting](.github/instructions/statistical-reporting.instructions.md) Rules apply to scoped files.

[CSV Workbench](.github/skills/csv-workbench/SKILL.md) is a ready-made skill adapted for read-only checks of the published weekly demand CSV. Its example verified the required columns and reconciled 119,557,485 orders across 145 weeks. Live Copilot invocation is pending. [Source and verification](docs/skill_research.md#ready-made-skill-adopted-for-weekly-demand)

See the [Copilot evidence and limitations](docs/copilot_manual_test.md), [tests](tests/), [requirements checklist](docs/requirements_checklist.md), and [final independent audit](docs/final_audit.md). The evidence log separates what screenshots show from operator-reported outcomes. Codex assisted with implementation, testing, documentation and slide production.

## Presentation materials

[Arabic technical guide](docs/project_structure_ar.md) · [Presentation verification](docs/presentation_validation_ar.md)

## Data protection and limitations

Original CSVs are supplied separately. The repository includes aggregate results and weekly forecast totals. The pipeline also generates row-level validation and forecast files for local testing. Source identifiers and historical per-record demand in those files stay local.

The assignment gives no verified calendar mapping for the numbered weeks. The dataset measures orders, prices and promotion flags. Inventory, waste, stockouts, costs and profit are unavailable. Promotions and discounts overlap, so the observed associations cannot establish causality. Forecasting was assessed at four historical cutoffs. Actual future demand is unavailable.
