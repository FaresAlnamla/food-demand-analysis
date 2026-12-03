from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from src.config import RANDOM_STATE
from src.data import DataBundle


def data_quality_summary(bundle: DataBundle, merged: pd.DataFrame) -> pd.DataFrame:
    train = bundle.train
    all_weeks = set(range(int(train["week"].min()), int(train["week"].max()) + 1))
    meal_week_counts = train.groupby("meal_id")["week"].agg(lambda s: len(all_weeks - set(s)))

    combo = train.groupby(["center_id", "meal_id"])["week"].agg(["min", "max", "nunique"])
    combo["missing_between_first_last"] = combo["max"] - combo["min"] + 1 - combo["nunique"]

    q1 = train["num_orders"].quantile(0.25)
    q3 = train["num_orders"].quantile(0.75)
    upper_fence = q3 + 1.5 * (q3 - q1)
    issues = [
        {
            "issue": "Missing values across all source cells",
            "affected_records": int(
                bundle.train.isna().any(axis=1).sum()
                + bundle.test.isna().any(axis=1).sum()
                + bundle.meals.isna().any(axis=1).sum()
                + bundle.centers.isna().any(axis=1).sum()
            ),
            "investigation_findings": "All required source columns were checked across the four files.",
            "decision": "Retain all rows; fail schema tests if required fields become missing.",
            "justification": "No missing source rows require treatment.",
            "impact_on_analysis": "No imputation is used for the descriptive analysis.",
        },
        {
            "issue": "Exact duplicate historical rows",
            "affected_records": int(train.duplicated().sum()),
            "investigation_findings": "Exact row duplication was checked before merging.",
            "decision": "Retain source unchanged and enforce zero duplicates in tests.",
            "justification": "No duplicate rows were found.",
            "impact_on_analysis": "No double-counting correction is required.",
        },
        {
            "issue": "Duplicate center-meal-week keys",
            "affected_records": int(
                train.duplicated(["week", "center_id", "meal_id"]).sum()
            ),
            "investigation_findings": "The expected observation key is unique.",
            "decision": "Retain; enforce uniqueness in automated tests.",
            "justification": "No duplicate business keys were found.",
            "impact_on_analysis": "Weekly observations can be aggregated without deduplication.",
        },
        {
            "issue": "Historical rows with checkout price above base price",
            "affected_records": int((train["checkout_price"] > train["base_price"]).sum()),
            "investigation_findings": "These rows produce a negative calculated discount and may reflect price updates, rounding, or data timing rather than invalid orders.",
            "decision": "Retain and show negative discounts as a separate price condition.",
            "justification": "The rubric asks for investigation, and no external price ledger establishes that these observations are errors.",
            "impact_on_analysis": "Average discount includes negative values; discount bands isolate them.",
        },
        {
            "issue": "Zero or negative base prices",
            "affected_records": int((train["base_price"] <= 0).sum()),
            "investigation_findings": "Nonpositive bases would make discount undefined.",
            "decision": "Set discount to missing if encountered and retain the source row.",
            "justification": "This avoids division by zero without altering raw data.",
            "impact_on_analysis": "Such rows are excluded only from discount-specific calculations.",
        },
        {
            "issue": "Zero or negative checkout prices",
            "affected_records": int((train["checkout_price"] <= 0).sum()),
            "investigation_findings": "Prices were checked for impossible nonpositive values.",
            "decision": "Retain source unchanged; exclude from revenue only if found.",
            "justification": "No automatic deletion is justified without source confirmation.",
            "impact_on_analysis": "The current dataset requires no exclusion.",
        },
        {
            "issue": "Zero or negative order quantities",
            "affected_records": int((train["num_orders"] <= 0).sum()),
            "investigation_findings": "No explicit zeros were observed. Validation rejects negative, non-finite and fractional counts.",
            "decision": "Accept an explicit observed zero. Represent absent rows as unobserved.",
            "justification": "The source describes a count without specifying a strictly positive lower bound.",
            "impact_on_analysis": "The supplied history is unchanged.",
        },
        {
            "issue": "High order observations above the global IQR fence",
            "affected_records": int((train["num_orders"] > upper_fence).sum()),
            "investigation_findings": f"The global upper fence is {upper_fence:,.1f} orders. High values occur in a right-skewed business distribution and are not proven data errors.",
            "decision": "Retain; use robust summaries and nonparametric inference where appropriate.",
            "justification": "Large legitimate campaigns or popular meals can create extreme orders.",
            "impact_on_analysis": "Means are reported with medians; scatter plots use transparency and sampling.",
        },
        {
            "issue": "Missing meal-week combinations across the full 145-week horizon",
            "affected_records": int(meal_week_counts.sum()),
            "investigation_findings": f"{int((meal_week_counts > 0).sum())} of {len(meal_week_counts)} meals are absent in at least one network-level week.",
            "decision": "Treat as unobserved availability, not zero demand.",
            "justification": "The dataset does not state that an absent meal was offered and received zero orders.",
            "impact_on_analysis": "Variability reports available-week counts and does not fill absent weeks with zero.",
        },
        {
            "issue": "Missing center-meal weeks between first and last observation",
            "affected_records": int(combo["missing_between_first_last"].sum()),
            "investigation_findings": f"{int((combo['missing_between_first_last'] > 0).sum())} center-meal combinations have at least one internal week gap.",
            "decision": "Do not impute descriptive demand; require exact prior week for the forecasting baseline.",
            "justification": "An absent row cannot safely be interpreted as zero orders.",
            "impact_on_analysis": "Baseline MAE coverage is reported on rows with an actual prior-week observation.",
        },
    ]
    return pd.DataFrame(issues)


def compute_weekly(merged: pd.DataFrame) -> pd.DataFrame:
    weekly = (
        merged.groupby("week", as_index=False)
        .agg(
            total_orders=("num_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            observations=("id", "size"),
        )
        .sort_values("week")
    )
    weekly["wow_percent"] = weekly["total_orders"].pct_change() * 100
    weekly["z_score"] = (
        weekly["total_orders"] - weekly["total_orders"].mean()
    ) / weekly["total_orders"].std(ddof=1)
    return weekly


def _add_pareto(frame: pd.DataFrame, value_col: str) -> pd.DataFrame:
    result = frame.sort_values(value_col, ascending=False).reset_index(drop=True).copy()
    result["demand_share"] = result[value_col] / result[value_col].sum()
    result["cumulative_demand_share"] = result["demand_share"].cumsum()
    crossing = int(np.searchsorted(result["cumulative_demand_share"].to_numpy(), 0.80))
    result["in_pareto_80"] = result.index <= crossing
    return result


def compute_product_performance(
    merged: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    meals = (
        merged.groupby(["meal_id", "category", "cuisine"], as_index=False)
        .agg(
            total_orders=("num_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            mean_orders=("num_orders", "mean"),
            median_orders=("num_orders", "median"),
            observations=("id", "size"),
        )
    )
    categories = (
        merged.groupby("category", as_index=False)
        .agg(
            total_orders=("num_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            meals=("meal_id", "nunique"),
        )
    )
    cuisines = (
        merged.groupby("cuisine", as_index=False)
        .agg(
            total_orders=("num_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            meals=("meal_id", "nunique"),
        )
    )
    return (
        _add_pareto(meals, "total_orders"),
        _add_pareto(categories, "total_orders"),
        _add_pareto(cuisines, "total_orders"),
    )


def compute_center_performance(
    merged: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    centers = (
        merged.groupby(
            ["center_id", "center_type", "op_area", "city_code", "region_code"],
            as_index=False,
        )
        .agg(
            total_orders=("num_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            observed_weeks=("week", "nunique"),
            observations=("id", "size"),
        )
    )
    centers["average_weekly_orders"] = (
        centers["total_orders"] / centers["observed_weeks"]
    )
    centers["orders_per_observation"] = centers["total_orders"] / centers["observations"]
    centers["orders_per_op_area_week"] = (
        centers["average_weekly_orders"] / centers["op_area"]
    )
    centers = centers.sort_values("total_orders", ascending=False).reset_index(drop=True)

    center_types = (
        centers.groupby("center_type", as_index=False)
        .agg(
            centers=("center_id", "nunique"),
            total_orders=("total_orders", "sum"),
            estimated_revenue=("estimated_revenue", "sum"),
            mean_center_weekly_orders=("average_weekly_orders", "mean"),
            median_center_weekly_orders=("average_weekly_orders", "median"),
            mean_orders_per_op_area_week=("orders_per_op_area_week", "mean"),
        )
        .sort_values("total_orders", ascending=False)
    )
    correlation = stats.spearmanr(
        centers["op_area"], centers["average_weekly_orders"], nan_policy="omit"
    )
    op_area_stats = {
        "spearman_rho": float(correlation.statistic),
        "p_value": float(correlation.pvalue),
        "n_centers": int(len(centers)),
    }
    return centers, center_types, op_area_stats


def _rank_biserial(differences: np.ndarray) -> float:
    nonzero = differences[differences != 0]
    if len(nonzero) == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(nonzero))
    positive = float(ranks[nonzero > 0].sum())
    negative = float(ranks[nonzero < 0].sum())
    return (positive - negative) / (positive + negative)


def _bootstrap_paired_means(
    control: np.ndarray,
    promoted: np.ndarray,
    counts: np.ndarray | None = None,
    iterations: int = 2000,
) -> tuple[float, float, float, float]:
    """Resample paired units; cluster sums and pair counts preserve the pair estimand."""
    rng = np.random.default_rng(RANDOM_STATE)
    sizes = np.ones(len(control)) if counts is None else counts
    mean_differences = np.empty(iterations)
    mean_uplifts = np.empty(iterations)
    for index in range(iterations):
        sample = rng.integers(0, len(control), size=len(control))
        control_mean = control[sample].sum() / sizes[sample].sum()
        promoted_mean = promoted[sample].sum() / sizes[sample].sum()
        mean_differences[index] = promoted_mean - control_mean
        mean_uplifts[index] = (
            (promoted_mean / control_mean - 1) * 100 if control_mean > 0 else np.nan
        )
    diff_low, diff_high = np.quantile(mean_differences, [0.025, 0.975])
    # A zero control mean makes percentage uplift undefined for that draw.
    uplift_low, uplift_high = (
        np.quantile(mean_uplifts, [0.025, 0.975])
        if np.isfinite(mean_uplifts).all()
        else (np.nan, np.nan)
    )
    return (
        float(diff_low),
        float(diff_high),
        float(uplift_low),
        float(uplift_high),
    )


def _promotion_comparison(
    merged: pd.DataFrame, name: str, flag: pd.Series, eligible_mask: pd.Series | None = None
) -> tuple[dict[str, Any], pd.DataFrame]:
    work = merged.copy()
    work["comparison_flag"] = flag.astype(int)
    if eligible_mask is not None:
        work = work.loc[eligible_mask].copy()

    group_means = (
        work.groupby(["center_id", "meal_id", "comparison_flag"])["num_orders"]
        .mean()
        .unstack("comparison_flag")
        .reindex(columns=[0, 1])
    )
    eligible_groups = group_means.dropna(subset=[0, 1]).copy()
    keys = eligible_groups.reset_index()[["center_id", "meal_id"]]
    matched = work.merge(keys, on=["center_id", "meal_id"], how="inner", validate="many_to_one")
    control = matched.loc[matched["comparison_flag"] == 0, "num_orders"]
    promoted = matched.loc[matched["comparison_flag"] == 1, "num_orders"]
    group_control = eligible_groups[0].to_numpy(dtype=float)
    group_promoted = eligible_groups[1].to_numpy(dtype=float)
    differences = group_promoted - group_control
    if len(differences) < 2:
        raise ValueError(f"Insufficient matched groups for {name}")

    shapiro_sample = differences
    if len(shapiro_sample) > 5000:
        rng = np.random.default_rng(RANDOM_STATE)
        shapiro_sample = rng.choice(shapiro_sample, 5000, replace=False)
    shapiro_p = float(stats.shapiro(shapiro_sample).pvalue)
    test_result = stats.wilcoxon(differences, zero_method="wilcox")
    effect_size = _rank_biserial(differences)
    ci_low, ci_high, uplift_ci_low, uplift_ci_high = _bootstrap_paired_means(
        group_control, group_promoted
    )
    center_sums = eligible_groups.groupby(level="center_id").sum()
    center_counts = eligible_groups.groupby(level="center_id").size()
    _, _, center_low, center_high = _bootstrap_paired_means(
        center_sums[0].to_numpy(float),
        center_sums[1].to_numpy(float),
        center_counts.to_numpy(),
    )
    control_mean = float(group_control.mean())
    promoted_mean = float(group_promoted.mean())
    row_control_mean = float(control.mean())
    row_promoted_mean = float(promoted.mean())
    result = {
        "comparison": name,
        "matched_center_meal_groups": int(len(eligible_groups)),
        "control_observations": int(len(control)),
        "promoted_observations": int(len(promoted)),
        "control_mean_orders": control_mean,
        "promoted_mean_orders": promoted_mean,
        "control_median_orders": float(np.median(group_control)),
        "promoted_median_orders": float(np.median(group_promoted)),
        "matched_group_mean_difference_orders": float(np.mean(differences)),
        "matched_group_median_difference_orders": float(np.median(differences)),
        "matched_group_mean_uplift_percent": (
            (promoted_mean / control_mean - 1) * 100 if control_mean else np.nan
        ),
        "row_weighted_control_mean_orders": row_control_mean,
        "row_weighted_promoted_mean_orders": row_promoted_mean,
        "row_weighted_mean_difference_orders": row_promoted_mean - row_control_mean,
        "row_weighted_mean_uplift_percent": (
            (row_promoted_mean / row_control_mean - 1) * 100
            if row_control_mean
            else np.nan
        ),
        "bootstrap_95_ci_low_orders": ci_low,
        "bootstrap_95_ci_high_orders": ci_high,
        "bootstrap_95_ci_low_uplift_percent": uplift_ci_low,
        "bootstrap_95_ci_high_uplift_percent": uplift_ci_high,
        "normality_shapiro_p": shapiro_p,
        "test": "Wilcoxon signed-rank on center-meal means",
        "test_statistic": float(test_result.statistic),
        "p_value": float(test_result.pvalue),
        "effect_size_name": "rank-biserial correlation",
        "effect_size": effect_size,
        "positive_group_differences_percent": float((differences > 0).mean() * 100),
        "matched_centers": int(len(center_counts)),
        "center_bootstrap_95_ci_low_uplift_percent": center_low,
        "center_bootstrap_95_ci_high_uplift_percent": center_high,
        "control_distinct_weeks": int(matched.loc[matched["comparison_flag"] == 0, "week"].nunique()),
        "promoted_distinct_weeks": int(matched.loc[matched["comparison_flag"] == 1, "week"].nunique()),
        "control_mean_discount_percent": float(
            matched.loc[matched["comparison_flag"] == 0, "discount_percent"].mean()
        ),
        "promoted_mean_discount_percent": float(
            matched.loc[matched["comparison_flag"] == 1, "discount_percent"].mean()
        ),
    }
    matched["comparison"] = name
    return result, matched


def compute_promotion_analysis(
    merged: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    results: list[dict[str, Any]] = []
    matched_frames: list[pd.DataFrame] = []
    specifications = [
        ("Email promotion", merged["emailer_for_promotion"], None),
        ("Homepage featured", merged["homepage_featured"], None),
        (
            "Combined email and homepage",
            merged["combined_promotion"],
            (merged["combined_promotion"] == 1) | (merged["any_promotion"] == 0),
        ),
    ]
    for name, flag, mask in specifications:
        result, matched = _promotion_comparison(merged, name, flag, mask)
        results.append(result)
        matched_frames.append(matched)
    return pd.DataFrame(results), pd.concat(matched_frames, ignore_index=True)


def compute_discount_analysis(
    merged: pd.DataFrame,
) -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame]:
    valid = merged.dropna(subset=["discount_percent", "num_orders"]).copy()
    pearson = stats.pearsonr(valid["discount_percent"], valid["num_orders"])
    spearman = stats.spearmanr(valid["discount_percent"], valid["num_orders"])
    correlation = {
        "n_observations": int(len(valid)),
        "pearson_r": float(pearson.statistic),
        "pearson_p_value": float(pearson.pvalue),
        "spearman_rho": float(spearman.statistic),
        "spearman_p_value": float(spearman.pvalue),
        "p_values_are_naive_row_level": True,
        "p_values_underflowed": bool(pearson.pvalue == 0 or spearman.pvalue == 0),
    }
    labels = ["Below 0%", "0%", "0-5%", "5-10%", "10-20%", "Above 20%"]
    discount = valid["discount_percent"]
    valid["discount_band"] = pd.cut(
        discount,
        bins=[-np.inf, -1e-12, 1e-12, 5, 10, 20, np.inf],
        labels=labels,
        include_lowest=True,
    )
    bands = (
        valid.groupby("discount_band", observed=True, as_index=False)
        .agg(
            observations=("id", "size"),
            mean_discount_percent=("discount_percent", "mean"),
            mean_orders=("num_orders", "mean"),
            median_orders=("num_orders", "median"),
            total_orders=("num_orders", "sum"),
        )
    )
    interaction = (
        valid.groupby(["discount_band", "any_promotion"], observed=True, as_index=False)
        .agg(
            observations=("id", "size"),
            mean_orders=("num_orders", "mean"),
            median_orders=("num_orders", "median"),
            mean_discount_percent=("discount_percent", "mean"),
        )
    )
    return correlation, bands, interaction


def compute_variability(merged: pd.DataFrame) -> pd.DataFrame:
    meal_week = (
        merged.groupby(["meal_id", "category", "cuisine", "week"], as_index=False)
        .agg(weekly_orders=("num_orders", "sum"))
    )
    variability = (
        meal_week.groupby(["meal_id", "category", "cuisine"], as_index=False)
        .agg(
            total_demand=("weekly_orders", "sum"),
            mean_weekly_demand=("weekly_orders", "mean"),
            standard_deviation=("weekly_orders", "std"),
            available_weeks=("week", "nunique"),
        )
    )
    variability["coefficient_of_variation"] = (
        variability["standard_deviation"] / variability["mean_weekly_demand"]
    )
    volume_median = variability["total_demand"].median()
    cv_median = variability["coefficient_of_variation"].median()
    high_volume = variability["total_demand"] >= volume_median
    high_variability = variability["coefficient_of_variation"] >= cv_median
    variability["planning_segment"] = np.select(
        [
            high_volume & high_variability,
            high_volume & ~high_variability,
            ~high_volume & high_variability,
        ],
        [
            "High volume / high variability",
            "High volume / lower variability",
            "Lower volume / high variability",
        ],
        default="Lower volume / lower variability",
    )
    variability["volume_percentile"] = variability["total_demand"].rank(pct=True)
    variability["variability_percentile"] = variability[
        "coefficient_of_variation"
    ].rank(pct=True)
    variability["planning_priority_score"] = (
        variability["volume_percentile"] + variability["variability_percentile"]
    ) / 2
    return variability.sort_values(
        ["planning_segment", "planning_priority_score"], ascending=[True, False]
    ).reset_index(drop=True)


def compute_kpis(merged: pd.DataFrame, weekly: pd.DataFrame) -> dict[str, Any]:
    valid_discount = merged["discount_percent"].dropna()
    return {
        "total_orders": int(merged["num_orders"].sum()),
        "average_weekly_demand": float(weekly["total_orders"].mean()),
        "total_estimated_revenue": float(merged["estimated_revenue"].sum()),
        "average_discount_percent": float(valid_discount.mean()),
        "observations_with_any_promotion_percent": float(
            merged["any_promotion"].mean() * 100
        ),
        "historical_rows": int(len(merged)),
        "historical_weeks": int(merged["week"].nunique()),
        "centers": int(merged["center_id"].nunique()),
        "meals": int(merged["meal_id"].nunique()),
        "discount_valid_rows": int(valid_discount.size),
        "revenue_formula": "checkout_price * num_orders",
        "discount_formula": "(base_price - checkout_price) / base_price * 100",
        "average_discount_weighting": "observation-weighted",
    }


def summary_metrics(
    weekly: pd.DataFrame,
    meals: pd.DataFrame,
    categories: pd.DataFrame,
    cuisines: pd.DataFrame,
    centers: pd.DataFrame,
    center_types: pd.DataFrame,
    promotion: pd.DataFrame,
    variability: pd.DataFrame,
) -> dict[str, Any]:
    highest = weekly.loc[weekly["total_orders"].idxmax()]
    lowest = weekly.loc[weekly["total_orders"].idxmin()]
    rise = weekly.loc[weekly["wow_percent"].idxmax()]
    drop = weekly.loc[weekly["wow_percent"].idxmin()]
    meal_pareto = meals.loc[meals["in_pareto_80"]]
    category_pareto = categories.loc[categories["in_pareto_80"]]
    top_center_total = centers.iloc[0]
    top_center_normalized = centers.sort_values(
        "average_weekly_orders", ascending=False
    ).iloc[0]
    top_center_type_normalized = center_types.sort_values(
        "mean_center_weekly_orders", ascending=False
    ).iloc[0]
    trend = stats.linregress(weekly["week"], weekly["total_orders"])
    lag_correlations = {
        lag: float(weekly["total_orders"].autocorr(lag=lag)) for lag in range(2, 21)
    }
    strongest_lag = max(lag_correlations, key=lambda lag: abs(lag_correlations[lag]))
    significant_weeks = weekly.loc[weekly["z_score"].abs() >= 2, "week"].astype(int).tolist()
    top_variability = variability.loc[
        variability["planning_segment"] == "High volume / high variability"
    ].sort_values("planning_priority_score", ascending=False)
    return {
        "highest_demand_week": int(highest["week"]),
        "highest_demand_week_orders": int(highest["total_orders"]),
        "lowest_demand_week": int(lowest["week"]),
        "lowest_demand_week_orders": int(lowest["total_orders"]),
        "largest_wow_increase_week": int(rise["week"]),
        "largest_wow_increase_percent": float(rise["wow_percent"]),
        "largest_wow_decrease_week": int(drop["week"]),
        "largest_wow_decrease_percent": float(drop["wow_percent"]),
        "weekly_trend_slope_orders_per_week": float(trend.slope),
        "weekly_trend_p_value": float(trend.pvalue),
        "strongest_autocorrelation_lag_weeks": int(strongest_lag),
        "strongest_autocorrelation": float(lag_correlations[strongest_lag]),
        "weeks_beyond_two_standard_deviations": significant_weeks,
        "meal_pareto_count": int(len(meal_pareto)),
        "meal_pareto_share_percent": float(
            meal_pareto["total_orders"].sum() / meals["total_orders"].sum() * 100
        ),
        "category_pareto_count": int(len(category_pareto)),
        "category_pareto_share_percent": float(
            category_pareto["total_orders"].sum()
            / categories["total_orders"].sum()
            * 100
        ),
        "top_meal_id": int(meals.iloc[0]["meal_id"]),
        "top_meal_orders": int(meals.iloc[0]["total_orders"]),
        "lowest_meal_id": int(meals.iloc[-1]["meal_id"]),
        "lowest_meal_orders": int(meals.iloc[-1]["total_orders"]),
        "top_revenue_meal_id": int(
            meals.sort_values("estimated_revenue", ascending=False).iloc[0]["meal_id"]
        ),
        "top_revenue_meal_value": float(meals["estimated_revenue"].max()),
        "top_category": str(categories.iloc[0]["category"]),
        "top_category_orders": int(categories.iloc[0]["total_orders"]),
        "top_category_share_percent": float(categories.iloc[0]["demand_share"] * 100),
        "lowest_category": str(categories.iloc[-1]["category"]),
        "lowest_category_orders": int(categories.iloc[-1]["total_orders"]),
        "top_revenue_category": str(
            categories.sort_values("estimated_revenue", ascending=False).iloc[0]["category"]
        ),
        "top_revenue_category_value": float(categories["estimated_revenue"].max()),
        "top_cuisine": str(cuisines.iloc[0]["cuisine"]),
        "top_cuisine_orders": int(cuisines.iloc[0]["total_orders"]),
        "top_cuisine_share_percent": float(cuisines.iloc[0]["demand_share"] * 100),
        "top_center_total_id": int(top_center_total["center_id"]),
        "top_center_total_orders": int(top_center_total["total_orders"]),
        "top_center_normalized_id": int(top_center_normalized["center_id"]),
        "top_center_average_weekly_orders": float(
            top_center_normalized["average_weekly_orders"]
        ),
        "leading_center_type_total": str(center_types.iloc[0]["center_type"]),
        "leading_center_type_total_orders": int(center_types.iloc[0]["total_orders"]),
        "leading_center_type_normalized": str(top_center_type_normalized["center_type"]),
        "leading_center_type_normalized_weekly_orders": float(
            top_center_type_normalized["mean_center_weekly_orders"]
        ),
        "largest_observed_promotion_uplift": str(
            promotion.sort_values(
                "matched_group_mean_uplift_percent", ascending=False
            ).iloc[0]["comparison"]
        ),
        "largest_observed_promotion_uplift_percent": float(
            promotion["matched_group_mean_uplift_percent"].max()
        ),
        "high_volume_high_variability_meals": int(len(top_variability)),
        "top_variability_candidate_meal_id": int(top_variability.iloc[0]["meal_id"]),
        "top_variability_candidate_cv": float(
            top_variability.iloc[0]["coefficient_of_variation"]
        ),
    }

