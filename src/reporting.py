from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import nbformat
import numpy as np
import pandas as pd

from src.config import DOCS_DIR, NOTEBOOKS_DIR, PROJECT_ROOT, REPORTS_DIR


def _json_default(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default),
        encoding="utf-8",
    )


def write_cleaning_decisions(quality: pd.DataFrame) -> None:
    lines = [
        "# Cleaning Decisions",
        "",
        "The original CSV files remain unchanged. Counts below come from the executed pipeline. No outlier was deleted automatically.",
        "",
        "| Detected issue | Affected records | Investigation findings | Decision | Justification | Impact on analysis |",
        "|---|---:|---|---|---|---|",
    ]
    for row in quality.itertuples(index=False):
        values = [
            str(row.issue),
            f"{int(row.affected_records):,}",
            str(row.investigation_findings),
            str(row.decision),
            str(row.justification),
            str(row.impact_on_analysis),
        ]
        values = [value.replace("|", "\\|").replace("\n", " ") for value in values]
        lines.append("| " + " | ".join(values) + " |")
    (DOCS_DIR / "cleaning_decisions.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )


def write_kpi_dictionary() -> None:
    content = """# KPI Dictionary

| KPI | Formula and aggregation | Interpretation | Limitation |
|---|---|---|---|
| Total orders | Sum of `num_orders` over historical rows | Network demand volume in the supplied history | Counts orders, not units, customers, or fulfilled inventory |
| Average weekly demand | Mean of weekly total `num_orders` over weeks 1–145 | Typical network demand per observed week | Week numbers are used because the rubric says real dates are unavailable |
| Total estimated revenue | Sum of `checkout_price * num_orders` | Gross sales-value estimate at listed checkout price | Currency, refunds, tax, fees, costs, and profit are unavailable |
| Average discount percentage | Observation-weighted mean of `(base_price - checkout_price) / base_price * 100` for positive base price | Typical relative price difference in an observed row | Negative values exist when checkout price exceeds base price; not order-weighted |
| Observations with promotion | Mean of the indicator that email or homepage promotion equals 1, multiplied by 100 | Share of center-meal-week rows carrying at least one promotion | Not the share of customers exposed or orders promoted |
| Meal demand variability | Sample standard deviation of network meal-week orders divided by mean network meal-week orders | Relative week-to-week variability for each meal | Missing meal-weeks are treated as unobserved rather than zero demand |
| Forecast MAE | Mean absolute difference between actual and predicted orders over validation weeks 136-145 | Typical absolute prediction error per center-meal-week | Primary model selection uses a recursive 10-week holdout; one-week-ahead results are secondary diagnostics |
"""
    (DOCS_DIR / "kpi_dictionary.md").write_text(content, encoding="utf-8")


def _promotion_markdown(promotion: pd.DataFrame) -> str:
    lines = [
        "| Promotion | Matched pairs | Mean orders without / with | Difference in orders | Percent higher | 95% interval |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in promotion.itertuples(index=False):
        lines.append(
            "| "
            f"{row.comparison} | {row.matched_center_meal_groups:,} | "
            f"{row.control_mean_orders:,.1f} / {row.promoted_mean_orders:,.1f} | "
            f"{row.matched_group_mean_difference_orders:,.1f} | "
            f"{row.matched_group_mean_uplift_percent:,.1f}% | "
            f"[{row.bootstrap_95_ci_low_uplift_percent:,.1f}%, "
            f"{row.bootstrap_95_ci_high_uplift_percent:,.1f}%] |"
        )
    return "\n".join(lines)


def _format_p(value: float) -> str:
    if value == 0:
        return "below numerical precision"
    if value < 0.001:
        return f"{value:.2e}"
    return f"{value:.3f}"


def _discount_interaction_markdown(interaction: pd.DataFrame) -> str:
    pivot = interaction.pivot(
        index="discount_band", columns="any_promotion", values="mean_orders"
    )
    lines = [
        "| Discount band | Mean orders without promotion | Mean orders with promotion |",
        "|---|---:|---:|",
    ]
    for band, row in pivot.iterrows():
        control = row.get(0, np.nan)
        promoted = row.get(1, np.nan)
        lines.append(f"| {band} | {control:,.1f} | {promoted:,.1f} |")
    return "\n".join(lines)


def write_weekly_forecast(predictions: pd.DataFrame, destination: Path) -> None:
    """Export forecast totals and counts without observations or source identifiers."""
    weekly = predictions.groupby("week", as_index=False).agg(
        predicted_orders=("predicted_num_orders", "sum"),
        forecast_rows=("predicted_num_orders", "size"),
    )
    weekly.to_csv(destination, index=False)


def _forecast_markdown(model_metrics: dict[str, Any]) -> str:
    lines = [
        "| Method | One-week-ahead MAE | Recursive 10-week MAE |",
        "|---|---:|---:|",
    ]
    for row in model_metrics["candidate_results"]:
        lines.append(
            f"| {row['model']} | {row['one_step_mae_all_rows']:.2f} | "
            f"{row['recursive_10_week_mae_all_rows']:.2f} |"
        )
    study = model_metrics["temporal_feature_study"]
    lines.append(
        f"| HistGradientBoosting with additional temporal features | Not evaluated | "
        f"{study['holdout_extended_mae']:.2f} |"
    )
    return "\n".join(lines)


def write_client_report(
    kpis: dict[str, Any],
    summary: dict[str, Any],
    promotion: pd.DataFrame,
    discount: dict[str, Any],
    discount_interaction: pd.DataFrame,
    op_area: dict[str, Any],
    variability: pd.DataFrame,
    model_metrics: dict[str, Any],
    temporal_metrics: dict[str, Any],
    segments: pd.DataFrame,
) -> None:
    top_candidate = variability.loc[
        variability["meal_id"] == summary["top_variability_candidate_meal_id"]
    ].iloc[0]
    largest_promotion = promotion.sort_values(
        "matched_group_mean_uplift_percent", ascending=False
    ).iloc[0]
    relative = temporal_metrics["relative_52_week"]
    season = temporal_metrics["seasonality"]
    study = model_metrics["temporal_feature_study"]
    rebound = max(temporal_metrics["major_week_context"], key=lambda row: row["wow_percent"])
    category = segments.loc[
        segments["dimension"].eq("category") & segments["segment"].eq(summary["top_category"])
    ].iloc[0]
    type_b = segments.loc[segments["dimension"].eq("center_type") & segments["segment"].eq("TYPE_B")].iloc[0]
    if model_metrics["selected_model_key"] == "previous_week":
        model_statement = (
            "The previous-week baseline had the lowest recursive validation MAE "
            f"at {model_metrics['selected_model_recursive_mae']:.1f}"
        )
    else:
        model_statement = (
            f"{model_metrics['selected_model']} had the lowest recursive validation "
            f"MAE at {model_metrics['selected_model_recursive_mae']:.1f}, compared "
            f"with {model_metrics['previous_week_baseline_mae']:.1f} for the "
            "previous-week baseline"
        )
    content = f"""# Food Demand Intelligence

Client report for a meal-delivery network

## Executive summary

1. {summary['meal_pareto_count']} of 51 meals generated {summary['meal_pareto_share_percent']:.1f}% of all historical orders, concentrating purchasing risk in a minority of the menu.
2. The network recorded {kpis['total_orders']:,} orders and averaged {kpis['average_weekly_demand']:,.0f} orders per week across 145 weeks.
3. {largest_promotion['comparison']} had {largest_promotion['matched_group_mean_uplift_percent']:.1f}% higher paired group-mean demand, but the observational data cannot establish causation.
4. Discount and demand had a Spearman rank correlation of {discount['spearman_rho']:.3f}; promotion overlap and campaign targeting remain important confounders.
5. {model_statement}, evaluated on all {model_metrics['comparison_rows_all_models']:,} rows in a 10-week recursive holdout.

## Business problem

The client buys perishable ingredients each week before actual orders arrive. Food Demand Intelligence is a reproducible analytical prototype for that decision. Purchasing can review forecast errors and prioritize ingredients for high-volume meals. Inventory planners and operations managers can investigate unusual weeks by coverage and center type. Marketing can use the matched comparisons to choose a campaign to test. Analysts and management can trace each metric to a table and rerun the analysis. A live planning interface and operational integration would require a separate pilot.

## Data description and preparation

The historical dataset contains {kpis['historical_rows']:,} unique center-meal-week observations for {kpis['centers']} centers, {kpis['meals']} meals, and weeks 1–145. Meal and center attributes were joined with many-to-one validation. Both row count and the {kpis['total_orders']:,}-order total remained unchanged after each join.

The raw files contain no missing values, exact duplicate rows, or duplicate center-meal-week keys. Some checkout prices exceed the base price. Those rows appear in the negative discount band, where readers can see their results separately. Large order observations were retained because the data supports treating them as plausible business activity. A missing center-meal week means demand was unobserved. [Cleaning decisions](../docs/cleaning_decisions.md) · [Arabic technical guide](../docs/project_structure_ar.md)

## Key performance indicators

| KPI | Verified value |
|---|---:|
| Total orders | {kpis['total_orders']:,} |
| Average weekly demand | {kpis['average_weekly_demand']:,.1f} |
| Total estimated revenue | {kpis['total_estimated_revenue']:,.2f} |
| Average discount | {kpis['average_discount_percent']:.2f}% |
| Observations with email or homepage promotion | {kpis['observations_with_any_promotion_percent']:.2f}% |

Revenue is an estimated gross sales value from checkout price multiplied by orders. Currency, costs, refunds, taxes and profit are unavailable. [KPI calculations](metrics/kpis.json) · [Join checks](metrics/merge_audit.json)

## 1. Weekly demand

Weekly demand averaged {kpis['average_weekly_demand']:,.0f} orders. Week {summary['highest_demand_week']} was highest at {summary['highest_demand_week_orders']:,} orders. Week {summary['lowest_demand_week']} was lowest at {summary['lowest_demand_week_orders']:,}. The largest increase occurred in week {summary['largest_wow_increase_week']} ({summary['largest_wow_increase_percent']:.1f}%), and the largest decline occurred in week {summary['largest_wow_decrease_week']} ({summary['largest_wow_decrease_percent']:.1f}%). The [weekly demand table](tables/weekly_demand.csv) also shows how many observations each week contains.

![Weekly demand](figures/01_weekly_demand.png)

The sharp week-to-week movements matter for a company that buys perishable ingredients. Review the weekly outlook before placing orders and use the coverage column to check whether fewer combinations were observed. The data does not identify the cause of an individual spike.

### Demand movement and coverage

The 4-, 8- and 13-week averages use complete trailing spans of observed weekly totals, including the displayed week. The fitted line was slightly upward ({temporal_metrics['linear_slope_orders_per_week']:+,.0f} orders per week), but the last 13 weeks averaged {temporal_metrics['last_13_week_mean_orders']:,.0f} orders, {abs(temporal_metrics['last_vs_first_13_week_change_percent']):.1f}% below the first 13. Relative weekly variability fell from {100*temporal_metrics['first_13_week_cv']:.1f}% to {100*temporal_metrics['last_13_week_cv']:.1f}% across those windows. The fitted direction is an overall summary of an uneven series.

Across the historical weeks, observed center–meal combinations ranged from {temporal_metrics['observations_per_week_min']:,} to {temporal_metrics['observations_per_week_max']:,}, with {temporal_metrics['active_centers_min']}–{temporal_metrics['active_centers_max']} observed centers and {temporal_metrics['observed_meals_min']}–{temporal_metrics['observed_meals_max']} meals. Orders rose {rebound['wow_percent']:.1f}% in the week {rebound['week']} rebound. They also rose {rebound['matched_wow_percent']:.1f}% for the same center–meal pairs, while promotion exposure moved from {rebound['prior_promo_share_percent']:.1f}% to {rebound['promo_share_percent']:.1f}% and median checkout price moved from {rebound['prior_median_checkout']:.2f} to {rebound['median_checkout']:.2f}. This offers leads for operational review. Availability, targeting and other coincident changes remain unmeasured or uncontrolled.

![Weekly demand with trailing averages and changes](figures/09_weekly_demand_rolling.png)

Across weeks, aggregate order changes moved with changes in observed combinations (Spearman {temporal_metrics['wow_change_in_levels_spearman']['observations']:.2f}) and promotion exposure ({temporal_metrics['wow_change_in_levels_spearman']['promo_share_percent']:.2f}). Coverage and demand are partly linked by construction. Read the [weekly diagnostics](tables/weekly_temporal_diagnostics.csv) before adjusting orders.

### Recurrence and comparisons over 52 weeks

Autocorrelation measures how similar a demand series is to earlier values of itself. After removing the linear trend, it was {season['detrended_acf_lag_1']:.2f} at one week and {season['detrended_acf_lag_52']:.2f} at 52 weeks. A frequency screen found a short exploratory peak near {season['frequency_full_2_to_52']['peak_period_weeks']:.1f} weeks, while the strongest peak changed between halves of the series. With {season['complete_52_week_blocks']} complete 52-week blocks, the evidence is insufficient for a stable seasonal purchasing rule. The date-like fields follow the sequential numbering, and the assignment supplies no verified real calendar mapping.

![Autocorrelation with and without the fitted linear trend](figures/10_weekly_autocorrelation.png)

Across {relative['comparisons']} relative comparisons, median demand change was {relative['median_all_change_percent']:+.1f}% across all rows and {relative['median_matched_change_percent']:+.1f}% for pairs seen in both weeks. Use the matched series when checking whether a change is driven by the same items at the same centers. Promotions and mix can still differ within matched pairs.

![Relative demand growth for all and comparable center–meal pairs](figures/11_relative_52_week_demand.png)

Segment movement differed from the network average. For example, {category['segment']} changed {category['weekly_change_percent']:+.1f}% in weekly observed volume between the first and last 13 weeks, while Type B centers changed {type_b['weekly_change_percent']:+.1f}%. [Segment changes](tables/temporal_segment_changes.csv) show total movement and orders per observation for categories, center types, promotion exposure and selected meals.

## 2. Meal, category, and cuisine performance

Meal {summary['top_meal_id']} leads with {summary['top_meal_orders']:,} orders, while meal {summary['lowest_meal_id']} has {summary['lowest_meal_orders']:,}. {summary['top_category']} is the largest category with {summary['top_category_orders']:,} orders ({summary['top_category_share_percent']:.1f}% of demand); {summary['lowest_category']} is lowest at {summary['lowest_category_orders']:,}. {summary['top_cuisine']} leads cuisines with {summary['top_cuisine_orders']:,} orders ({summary['top_cuisine_share_percent']:.1f}%). The Pareto crossing includes {summary['meal_pareto_count']} meals with {summary['meal_pareto_share_percent']:.1f}% of demand and {summary['category_pareto_count']} categories with {summary['category_pareto_share_percent']:.1f}%. Meal {summary['top_revenue_meal_id']} has the highest estimated revenue ({summary['top_revenue_meal_value']:,.2f}), and {summary['top_revenue_category']} leads categories by estimated revenue ({summary['top_revenue_category_value']:,.2f}).

![Category performance](figures/02_category_performance.png)

![Meal Pareto analysis](figures/03_meal_pareto.png)

[Meal results](tables/meal_performance.csv) · [Category results](tables/category_performance.csv) · [Cuisine results](tables/cuisine_performance.csv)

Prioritize the meals responsible for most orders when staff time for forecast review is limited. Use estimated sales value alongside order volume when discussing assortment, and collect costs before making margin decisions.

## 3. Fulfilment center performance

Center {summary['top_center_total_id']} has the highest total demand at {summary['top_center_total_orders']:,} orders. After normalizing by observed weeks, center {summary['top_center_normalized_id']} leads at {summary['top_center_average_weekly_orders']:,.0f} orders per week. {summary['leading_center_type_total']} leads center types by total volume, while {summary['leading_center_type_normalized']} leads at {summary['leading_center_type_normalized_weekly_orders']:,.0f} mean orders per center-week. Total performance and normalized performance answer different questions and should not be interchanged. Operational area and average weekly center demand have a Spearman correlation of {op_area['spearman_rho']:.3f} (p={_format_p(op_area['p_value'])}, n={op_area['n_centers']}); this is an association, not evidence that a larger area causes demand.

![Center performance](figures/04_center_performance.png)

![Center type normalized performance](figures/08_center_type_normalized.png)

The type comparison averages each center's own weekly average, giving each center equal weight. [Center results](tables/center_performance.csv) · [Center type results](tables/center_type_performance.csv)

Use total orders to allocate support where the network handles the most work. Use weekly orders per center to identify peers for operational benchmarking.

## 4. Promotional effectiveness

{_promotion_markdown(promotion)}

Each center-meal pair receives equal weight. Email and homepage comparisons can include the other channel. The combined comparison uses both channels versus neither. The [promotion results](tables/promotion_effectiveness.csv) include observation counts, medians, discount differences and effect sizes. For the combined comparison, the paired rank effect was {largest_promotion['effect_size']:.3f} and the Wilcoxon p-value was {_format_p(largest_promotion['p_value'])}. Shared centers, meals and campaign weeks limit how confidently these tests can generalize.

Resampling whole centers gave a sensitivity interval of {largest_promotion['center_bootstrap_95_ci_low_uplift_percent']:.1f}% to {largest_promotion['center_bootstrap_95_ci_high_uplift_percent']:.1f}% for the combined comparison. Pricing, campaign targeting and week-to-week changes may explain part of the observed differences. A controlled pilot is needed to estimate incremental orders.

![Email promotion demand comparison](figures/05_promotion_comparison.png)

## 5. Discount and demand

Discount and demand had a weak positive rank correlation (Spearman {discount['spearman_rho']:.3f} across {discount['n_observations']:,} rows). Pearson correlation was {discount['pearson_r']:.3f}. These are descriptive measures because the same centers and meals recur across weeks. Discounts often coincide with promotion. The [discount results](metrics/discount_correlation.json) and [comparison by discount band](tables/discount_promotion_interaction.csv) show the pattern without isolating a price effect.

{_discount_interaction_markdown(discount_interaction)}

The interaction table is descriptive. Within every discount band, promoted and non-promoted rows can still differ in meal, center, week, and campaign targeting.

![Discount versus demand](figures/06_discount_vs_demand.png)

If the company wants to set a discount policy, test different discount levels within comparable groups while holding promotion exposure steady.

## 6. Demand variability and inventory implications

{summary['high_volume_high_variability_meals']} meals are at or above the menu median for both total demand and relative variability. Meal {int(top_candidate['meal_id'])} ranks first on this combined screen. It had {int(top_candidate['total_demand']):,} orders, averaged {top_candidate['mean_weekly_demand']:,.1f} weekly and had a coefficient of variation of {top_candidate['coefficient_of_variation']:.3f} across {int(top_candidate['available_weeks'])} observed weeks. The [meal variability table](tables/meal_variability.csv) shows coverage for every meal.

This screen can guide forecast monitoring and ingredient review. It does not measure actual safety stock, waste, shortages, lead times, or service levels, so it cannot determine a reorder quantity on its own.

![Demand variability](figures/07_demand_variability.png)

## Forecasting bonus

The final 10 historical weeks (136-145) form the validation period; weeks 1-135 form training. The primary evaluation recursively feeds each method's predictions into the next validation week, matching the 10-week `test.csv` inference process. Every method is scored on the same {model_metrics['comparison_rows_all_models']:,} rows; the previous-week baseline uses a four-observation rolling fallback when an exact prior week is absent. A separate one-week-ahead diagnostic uses observed prior validation demand and is not used for model selection.

{_forecast_markdown(model_metrics)}

The original HistGradientBoosting model already used the week number, a one-week lag and trailing four-observation mean and variability. One candidate added exact lags of 2, 4 and 13 weeks, trailing eight-observation mean and variability, and a recent change measure. It beat the original at {study['development_wins']} of {len(study['development_origins'])} earlier ten-week origins. Pooled development MAE was {study['development_extended_mae']:.2f}, compared with {study['development_existing_mae']:.2f} for the original. The fixed candidate scored {study['holdout_extended_mae']:.2f} on the final holdout, compared with {study['holdout_existing_mae']:.2f} for the original. The selected feature set is recorded in the metrics. [Backtests](tables/temporal_feature_backtests.csv)

{model_statement}. MAE measures how many orders a prediction was off by on average, regardless of the direction of the error. The selected method generated {model_metrics['test_prediction_rows']:,} forecasts for weeks {model_metrics['test_week_min']}–{model_metrics['test_week_max']}. Results assume the menu, prices and promotion plans in the supplied future inputs are available at forecast time. [Forecast comparison](metrics/model_metrics.json) · [Weekly forecast error](tables/forecast_mae_by_week.csv) · [Weekly forecast totals](tables/future_demand_by_week.csv)

Forecasts can support purchasing by providing a center-meal order estimate before weekly ingredient decisions. Planners should combine the forecast with recipes, lead time, service-level targets, current stock, waste, and supplier constraints before calculating purchase quantities.

## Recommendations

1. **Purchasing. Pilot a weekly forecast review for the priority menu.** Start with the {summary['meal_pareto_count']} meals that generate {summary['meal_pareto_share_percent']:.1f}% of orders. Use the forecast and recipes to review ingredient purchases. Expected benefit is earlier review of high-volume exceptions. Track MAE on these meals and the share of flagged exceptions investigated.
2. **Marketing. Run a controlled campaign pilot.** Combined promotion had a {largest_promotion['matched_group_mean_uplift_percent']:.1f}% higher paired mean. Randomize comparable groups to estimate the additional orders. Expected benefit is better evidence for campaign spending. Track incremental orders and confidence intervals, with gross margin when costs become available.
3. **Inventory planning. Review the volatility watchlist.** Start with the {summary['high_volume_high_variability_meals']} flagged meals including meal {int(top_candidate['meal_id'])} (CV {top_candidate['coefficient_of_variation']:.3f}). Expected benefit is earlier investigation of demand swings. Track forecast MAE and begin collecting stockout and waste rates.
4. **Operations. Review week and center coverage alongside volumes.** The week {rebound['week']} rebound persisted in comparable pairs. Benchmark center {summary['top_center_normalized_id']} and peers by observed center-week. Expected benefit is separating coverage changes from potential demand risks. Track matched-pair coverage and weekly orders per center.

## Limitations

- The rubric states that real calendar dates are unavailable, so week numbers are used even though date-like fields exist.
- City and region codes are anonymized; market names and local events cannot be interpreted.
- The dataset records orders, prices, and promotion flags but not inventory, waste, stockouts, customers, costs, margins, capacity, recipes, or service levels.
- Missing center-meal weeks are unobserved rather than confirmed zero-demand periods.
- Promotion and discount results are observational; correlation and statistical significance do not establish causation.
- Forecast feature selection used three historical origins followed by one ten-week holdout. The folds are from the same network and no future actuals were available. The MAE gain measures forecast error. Operational savings and service improvements require a pilot with inventory and cost records.

## AI-assisted development disclosure

Codex assisted with code, tests, statistical review and drafting. The figures come from executed code and generated outputs. The student’s VS Code Copilot checks are recorded separately in [the manual test log](../docs/copilot_manual_test.md).
"""
    (REPORTS_DIR / "client_report.md").write_text(content, encoding="utf-8")


def write_readme(
    kpis: dict[str, Any], summary: dict[str, Any], model_metrics: dict[str, Any],
    temporal_metrics: dict[str, Any],
) -> None:
    if model_metrics["selected_model_key"] == "previous_week":
        comparison = (
            "The previous-week baseline had the lowest recursive MAE at "
            f"{model_metrics['selected_model_recursive_mae']:.2f}"
        )
    else:
        comparison = (
            f"{model_metrics['selected_model']} had the lowest recursive MAE at "
            f"{model_metrics['selected_model_recursive_mae']:.2f}, versus "
            f"{model_metrics['previous_week_baseline_mae']:.2f} for the "
            "previous-week baseline"
        )
    relative = temporal_metrics["relative_52_week"]
    study = model_metrics["temporal_feature_study"]
    content = f"""# Food Demand Intelligence

Food Demand Analysis is a reproducible decision-support prototype for a meal-delivery network. Purchasing can prioritize ingredients, operations can investigate demand shifts and marketing can choose suitable campaigns to test.

[GitHub repository](https://github.com/FaresAlnamla/food-demand-analysis)

Start with the [client report](reports/client_report.md), [executed notebook](notebooks/food_demand_analysis.ipynb), or Arabic presentation ([PowerPoint](reports/presentation/food_demand_analysis_ar.pptx) · [PDF](reports/presentation/food_demand_analysis_ar.pdf)).

## Findings

- {kpis['total_orders']:,} orders across {kpis['historical_weeks']} weeks. Mean weekly demand was {kpis['average_weekly_demand']:,.0f} orders.
- {summary['meal_pareto_count']} of {kpis['meals']} meals represented {summary['meal_pareto_share_percent']:.1f}% of orders. {summary['top_category']} led categories with {summary['top_category_share_percent']:.1f}%.
- {summary['high_volume_high_variability_meals']} meals had both above-or-equal-median volume and relative variability. Combined email and homepage promotion was associated with {summary['largest_observed_promotion_uplift_percent']:.1f}% higher matched demand. The comparison is observational.
- {comparison} on {model_metrics['comparison_rows_all_models']:,} shared validation rows. In this holdout, the selected model reduced MAE by {model_metrics['mae_improvement_percent']:.1f}% versus the previous-week baseline.
- Across {relative['comparisons']} 52-week comparisons, median change was {relative['median_all_change_percent']:+.1f}% across all rows and {relative['median_matched_change_percent']:+.1f}% for comparable center–meal pairs. Recurrence was insufficiently stable to assume calendar seasonality. [Temporal metrics](reports/metrics/temporal_metrics.json)

### Forecast comparison

{_forecast_markdown(model_metrics)}

Training used weeks 1–135. Recursive validation covered weeks 136–145. The selected method generated {model_metrics['test_prediction_rows']:,} predictions for weeks {model_metrics['test_week_min']}–{model_metrics['test_week_max']}. MAE is the average absolute error in orders per evaluated observation. [Forecast metrics](reports/metrics/model_metrics.json) · [Weekly forecast totals](reports/tables/future_demand_by_week.csv)

The longer-history candidate won {study['development_wins']} of {len(study['development_origins'])} earlier origins. On the final holdout it scored {study['holdout_extended_mae']:.2f}, compared with {study['holdout_existing_mae']:.2f} for the original HistGradientBoosting. [Rolling-origin backtests](reports/tables/temporal_feature_backtests.csv)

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
docs/          Requirements, audit, evidence and Arabic supporting material
scripts/       Notebook execution and presentation generation
tests/         Data, statistics, forecasting and output checks
AGENTS.md      Project-wide guidance
main.py        Pipeline entry point
requirements.txt and .gitignore
~~~

## Copilot and verification

The [project-wide guidance](AGENTS.md) sets the data contract and reporting standards. The [promotion](.github/skills/promotion-effectiveness-analysis/SKILL.md) and [variability](.github/skills/demand-variability-inventory-analysis/SKILL.md) Skills give task-specific analytical procedures. The [data integrity](.github/instructions/data-integrity.instructions.md) and [statistical reporting](.github/instructions/statistical-reporting.instructions.md) Rules apply to scoped files.

See the [Copilot evidence and limitations](docs/copilot_manual_test.md), [tests](tests/), [requirements checklist](docs/requirements_checklist.md), and [final independent audit](docs/final_audit.md). The evidence log separates what screenshots show from operator-reported outcomes. Codex assisted with implementation, testing, documentation and slide production.

## Presentation materials

[Arabic technical guide](docs/project_structure_ar.md) · [Presentation verification](docs/presentation_validation_ar.md)

## Data protection and limitations

Original CSVs are supplied separately. The repository includes aggregate results and weekly forecast totals. The pipeline also generates row-level validation and forecast files for local testing. Source identifiers and historical per-record demand in those files stay local.

The assignment gives no verified calendar mapping for the numbered weeks. The dataset measures orders, prices and promotion flags. Inventory, waste, stockouts, costs and profit are unavailable. Promotions and discounts overlap, so the observed associations cannot establish causality. Forecasting was assessed at four historical cutoffs. Actual future demand is unavailable.
"""
    (PROJECT_ROOT / "README.md").write_text(content, encoding="utf-8")


def create_notebook() -> None:
    """Generate the teaching walkthrough using verified outputs and shared analysis."""
    notebook = nbformat.v4.new_notebook()
    notebook["metadata"]["kernelspec"] = {
        "display_name": "Python 3",
        "language": "python",
        "name": "python3",
    }
    md = nbformat.v4.new_markdown_cell
    code = nbformat.v4.new_code_cell
    notebook["cells"] = [
        md("# Food Demand Analysis\n\n"
           "A meal-delivery company buys perishable ingredients before it knows next week's demand. "
           "We use the order history to set buying priorities, assess promotion associations, and test a ten-week forecast.\n\n"
           "Run `python main.py` first to refresh the canonical outputs. This walkthrough checks the original inputs and uses those outputs for the detailed comparisons. It leaves raw rows and model fitting out of the classroom view."),
        md("## Setup and output readers\n\nLoad the same project modules used by the pipeline. "
           "Relative paths support running the notebook from the repository root or from the notebooks directory."),
        code("""import json
import sys
from pathlib import Path

import pandas as pd
from IPython.display import Image, display

working_dir = Path.cwd()
project_dir = working_dir.parent if working_dir.name == "notebooks" else working_dir
if str(project_dir) not in sys.path:
    sys.path.insert(0, str(project_dir))

from src.analysis import compute_kpis, compute_weekly
from src.config import DATA_DIR, FIGURES_DIR, METRICS_DIR, TABLES_DIR
from src.data import load_raw_data, merge_historical, source_manifest

def metric(name):
    return json.loads((METRICS_DIR / f"{name}.json").read_text(encoding="utf-8"))

def table(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv")

def figure(name):
    display(Image(filename=str(FIGURES_DIR / f"{name}.png"), width=820))"""),
        md("## Data coverage and quality\n\nRead the historical and future datasets and their lookup tables. "
           "An observed row represents a meal, center and week. The future file has no actual order counts. "
           "Counts below summarize the data without exposing raw rows. A missing meal-week indicates missing coverage."),
        code("""bundle = load_raw_data(DATA_DIR)
assert all(item["matches_discovery_hash"] for item in source_manifest().values())
profile = metric("data_profile")
display(pd.DataFrame([
    {"source": name, "rows": result["rows"], "columns": result["columns"],
     "missing cells": sum(result["missing_values"].values()), "duplicate rows": result["duplicate_rows"]}
    for name, result in profile.items() if name.endswith(".csv")
]).set_index("source"))
display(table("data_quality_summary")[["issue", "affected_records", "decision"]])"""),
        md("## Integration and KPI checks\n\nMany historical rows can refer to the same meal or center. "
           "Each lookup contributes one description per key. Compare the totals after each join before using the resulting KPIs."),
        code("""merged, merge_audit = merge_historical(bundle)
display(pd.DataFrame({stage: merge_audit[stage] for stage in
                      ("before", "after_meal_merge", "after_center_merge")}).T)
weekly = compute_weekly(merged)
kpis = compute_kpis(merged, weekly)
assert kpis == metric("kpis")
summary = metric("summary_metrics")
kpi_labels = {
    "total_orders": "Orders",
    "average_weekly_demand": "Mean orders per week",
    "total_estimated_revenue": "Estimated gross sales value",
    "average_discount_percent": "Average discount (%)",
    "observations_with_any_promotion_percent": "Observations with promotion (%)",
}
display(pd.DataFrame({"measure": kpi_labels.values(),
                      "value": [f"{kpis[key]:,.2f}" for key in kpi_labels]}).set_index("measure"))"""),
        md("## Q1. How does demand change across weeks?\n\nWeeks 48 and 62 are the peak and low. "
           "Compare their totals with the weeks around them before revising the purchase plan. The dataset does not explain the cause of either movement."),
        code('figure("01_weekly_demand")'),
        md("### Demand shocks, rolling averages and comparable coverage\n\n"
           "Weeks are sequential. The date-like labels follow the sequence, and the assignment provides no verified calendar mapping. "
           "Use trailing averages to see movement that persists across multiple weeks. An unobserved week is missing, not zero. "
           "The week 63 rebound also appears among the same center–meal pairs. Compare exposure and coverage before following up."),
        code("""temporal = metric("temporal_metrics")
weekly_detail = table("weekly_temporal_diagnostics")
changes = weekly_detail.loc[weekly_detail["unusual_wow_change"],
    ["week", "wow_change_percent", "matched_wow_change_percent", "observed_pairs", "promo_share_percent"]]
display(changes.round(1))
figure("09_weekly_demand_rolling")"""),
        md("### Recurrence and period comparisons\n\n"
           "Autocorrelation compares weekly demand with its own earlier values. The detrended check removes an overall linear drift. "
           "Use relative 52-week comparisons and matched pairs to assess coverage. A short spectral peak that changes across sample halves is exploratory. "
           "Two complete 52-week blocks give limited evidence for a stable seasonal schedule."),
        code("""display(table("temporal_autocorrelation").round(3))
display(pd.DataFrame([temporal["relative_52_week"]]).round(3))
figure("10_weekly_autocorrelation")
figure("11_relative_52_week_demand")"""),
        md("## Q2. Which meals and categories drive demand?\n\nRanking meals by total orders makes the first crossing of the 80% threshold useful for prioritization. "
           "Beverages lead the categories. The priority list is a starting point for reviewing forecast errors and ingredient needs."),
        code("""display(pd.DataFrame({
    "group": ["Meals", "Categories"],
    "items at first 80% crossing": [summary["meal_pareto_count"], summary["category_pareto_count"]],
    "share (%)": [summary["meal_pareto_share_percent"], summary["category_pareto_share_percent"]],
}).round(2))
figure("03_meal_pareto")"""),
        md("## Q3. Which centers perform best?\n\nCompare each center's weekly average alongside its total. "
           "Center 13 leads on both. Type A leads by total orders and Type B leads by mean center demand. "
           "The normalized measure helps compare center types of different sizes."),
        code('figure("08_center_type_normalized")'),
        md("### Temporal differences by segment\n\n"
           "First and last 13-week windows show whether the network-wide change hides different movements in categories, center types and high-priority meals. "
           "Weekly totals reflect coverage. Orders per observation provide a second descriptive view."),
        code("""segment_changes = table("temporal_segment_changes")
display(segment_changes.loc[segment_changes["dimension"].isin(["category", "center_type"]),
    ["segment", "weekly_change_percent", "orders_per_observation_change_percent"]].round(1))"""),
        md("## Q4. How is promotion associated with demand?\n\nWithin each center and meal, compare mean orders for eligible rows with and without the specified promotion. "
           "Give each matched pair equal weight. The pair-resampled 95% intervals describe uncertainty in these comparisons. "
           "Discounts, timing and campaign targeting can differ between conditions."),
        code("""promotion = table("promotion_effectiveness")
display(promotion[[
    "comparison", "matched_center_meal_groups", "matched_group_mean_uplift_percent",
    "bootstrap_95_ci_low_uplift_percent", "bootstrap_95_ci_high_uplift_percent",
]].round(1))
figure("05_promotion_comparison")"""),
        md("## Q5. How is discount associated with demand?\n\nSpearman correlation uses ranks to summarize a skewed relationship. "
           "The weak positive association motivates a test that varies price and promotion separately. Rows in the same discount band may still differ in other ways."),
        code('print(f"Spearman rank correlation: {metric(\'discount_correlation\')[\'spearman_rho\']:.3f}")\nfigure("06_discount_vs_demand")'),
        md("## Q6. Which high-volume meals also fluctuate?\n\nThe coefficient of variation measures weekly variation relative to a meal's mean. "
           "Reading both axes helps buyers distinguish volatile popular meals from low-volume meals. A stock policy also needs inventory and lead-time data."),
        code('figure("07_demand_variability")'),
        md("## Forecasting for purchasing\n\nWeeks 1–135 supply training data. A fixed-origin validation forecasts weeks 136–145 recursively, "
           "and every method is evaluated on the same rows. MAE is average absolute error in orders per observation. "
           "Three earlier rolling origins evaluated one fixed extended model before final holdout scoring. "
           "Predictors use only prior demand or earlier predictions. The selected method forecasts weeks 146–155, whose actual orders are unavailable."),
        code("""model_metrics = metric("model_metrics")
forecast_comparison = pd.DataFrame(model_metrics["candidate_results"])[
    ["model", "one_step_mae_all_rows", "recursive_10_week_mae_all_rows"]
]
display(forecast_comparison.round(2))
display(table("temporal_feature_backtests").round(2))
print(f"Selected: {model_metrics['selected_model']} ({model_metrics['selected_feature_set']})")"""),
        md("## Recommendations and limits\n\n"
           "1. Prioritize the Pareto meal set and monitor its weekly forecast MAE.\n"
           "2. Monitor high-volume, volatile meals and start recording spoilage and stockouts.\n"
           "3. Randomize a promotion pilot across comparable groups and measure incremental orders.\n\n"
           "Week identifiers and anonymized center attributes limit contextual interpretation. "
           "The order data cannot establish cause, profitability, future forecast accuracy or inventory requirements. "
           "See the [client report](../reports/client_report.md) for actions and the [technical guide](../docs/project_structure_ar.md) for implementation."),
    ]
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    nbformat.write(notebook, NOTEBOOKS_DIR / "food_demand_analysis.ipynb")

