# Food Demand Analysis Project Guidance

## Business context

This project analyzes an anonymized meal-delivery network that purchases perishable inputs weekly. The business wants evidence about where demand concentrates, how promotions and discounts are associated with orders, which meals are volatile, and whether a demand forecast can improve purchasing decisions. The dataset does not contain inventory, waste, stockout, customer, cost, or profit records.

## Project objectives

- Preserve and validate the supplied data.
- Answer the six business questions in the official visible PDF rubric.
- Calculate reproducible KPIs and store the results in machine-readable files.
- Distinguish descriptive association from causal evidence.
- Produce a nontechnical client report, verified figures, an editable presentation, and an auditable forecasting comparison.

## Dataset schemas

- `data/raw/train.csv`: one observed center-meal-week row with identifiers, week metadata, prices, promotion indicators, and `num_orders`.
- `num_orders` is a finite, nonnegative whole count. An explicit zero is valid; an absent row is unobserved.
- `data/raw/test.csv`: future center-meal-week rows with the same predictors but no `num_orders`.
- `data/raw/meal_info.csv`: one row per `meal_id`, with `category` and `cuisine`.
- `data/raw/fulfilment_center_info.csv`: one row per `center_id`, with anonymized city and region codes, `center_type`, and `op_area`.

Join `train.csv` to the meal table on `meal_id` and to the center table on `center_id`. Both dimension joins must be many-to-one and must preserve row count and the sum of `num_orders`.

## Analysis methodology

- Profile schemas, missingness, duplicate rows and keys, invalid prices, order outliers, referential integrity, and weekly coverage before analysis.
- Compute revenue as `checkout_price * num_orders` and discount percentage as `(base_price - checkout_price) / base_price * 100` only for positive base prices.
- Compare promotion and non-promotion observations within the same center-meal group when both conditions exist. Report sample sizes, descriptive differences, a paired group-level test, effect size, and confidence interval.
- Use Spearman correlation as the primary discount-demand measure when skew and outliers violate Pearson assumptions. Report Pearson as a sensitivity result when useful.
- Define meal variability as sample standard deviation divided by mean orders. Never interpret this as observed waste or stockouts.
- Split forecasting data chronologically. Fit preprocessing on training weeks only and construct all lag or rolling features from prior weeks.

## Coding conventions

- Target Python 3.12 and use type hints for reusable functions.
- Keep data loading, analysis, modeling, and output generation in `src/`.
- Use deterministic random seeds for bootstrap and machine-learning operations.
- Keep functions focused and avoid unnecessary framework abstractions.
- Use explicit column validation and raise informative errors instead of silently coercing invalid data.

## Data protection rules

- Never edit files in `data/raw/`.
- Never add the `data/` directory to Git.
- Do not de-anonymize city, region, center, or meal identifiers.
- Write derived tables and predictions under `reports/`.

## Statistical interpretation rules

- Prefer medians and nonparametric tests for strongly skewed order data.
- Inspect matched sample size and assumptions before selecting a test.
- Report uncertainty and practical effect size, not p-values alone.
- Do not use causal words such as “caused” or “increased because of” for observational comparisons.
- State remaining confounders, including pricing, campaign targeting, seasonality, and repeated observations.

## Validation requirements

- Validate schema, unique keys, join cardinality, row count, total orders, KPI formulas, temporal separation, lag construction, and required outputs with automated tests.
- Execute `python main.py`, the notebook from top to bottom, and `pytest` before delivery.
- Reconcile numerical claims across JSON/CSV results, report, README, and presentation.

## Reporting standards

- Start the client report with a five-line executive summary whose first line contains the most important verified result.
- Answer all six questions and attach each claim to a generated table, JSON value, or figure.
- Give at least three recommendations, each with a decision, supporting number, and success KPI.
- Use week numbers in conclusions because the rubric states that real calendar dates are unavailable, even though date-like columns are present in the supplied CSVs.
- Include limitations and disclose AI-assisted drafting and coding accurately.

