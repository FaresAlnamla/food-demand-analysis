"""Descriptive time-series analysis on integer weeks and observed demand."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy.signal import periodogram


ROLLING_WINDOWS = (4, 8, 13)
ACF_LAGS = (1, 2, 4, 8, 13, 26, 52, 104)
PAIR_KEYS = ["center_id", "meal_id"]


def verify_week_metadata(historical: pd.DataFrame, future: pd.DataFrame) -> dict[str, Any]:
    """Check the supplied date-like labels without asserting a real calendar mapping."""
    columns = ["week", "week_start", "week_end"]
    if any(not set(columns).issubset(frame.columns) for frame in (historical, future)):
        return {"date_like_fields_present": False, "calendar_mapping_verified": False}
    labels = pd.concat([frame[columns].drop_duplicates() for frame in (historical, future)])
    labels = labels.drop_duplicates().sort_values("week")
    starts = pd.to_datetime(labels["week_start"], errors="coerce", format="mixed")
    ends = pd.to_datetime(labels["week_end"], errors="coerce", format="mixed")
    start_ns = starts.astype("datetime64[ns]").array.asi8
    end_ns = ends.astype("datetime64[ns]").array.asi8
    index_steps = np.diff(labels["week"].to_numpy(dtype=np.int64))
    nanoseconds_per_second = 1_000_000_000
    week_ns = 7 * 24 * 60 * 60 * nanoseconds_per_second
    consistent = bool(
        not labels["week"].duplicated().any()
        and starts.notna().all() and ends.notna().all()
        and np.array_equal(np.diff(start_ns), index_steps * week_ns)
        and np.all(end_ns - start_ns == week_ns - nanoseconds_per_second)
    )
    return {
        "date_like_fields_present": True,
        "labeled_weeks": int(labels["week"].nunique()),
        "date_like_labels_follow_week_index": consistent,
        "calendar_mapping_verified": False,
        "authoritative_index": "integer week",
    }


def rolling_diagnostics(orders: pd.Series) -> pd.DataFrame:
    """Return trailing calendar-week summaries. Missing weeks break full windows."""
    orders = _week_grid(orders)
    output = pd.DataFrame(index=orders.index)
    previous = orders.shift(1)
    output["wow_change_orders"] = orders - previous
    output["wow_change_percent"] = 100 * (orders - previous) / previous.where(previous != 0)
    for window in ROLLING_WINDOWS:
        output[f"rolling_mean_{window}w"] = orders.rolling(window).mean()
    output["rolling_sd_13w"] = orders.rolling(13).std(ddof=1)
    output["rolling_cv_13w"] = (
        output["rolling_sd_13w"] / output["rolling_mean_13w"].where(output["rolling_mean_13w"] > 0)
    )
    changes = output["wow_change_orders"]
    median = changes.median()
    scale = 1.4826 * (changes - median).abs().median()
    output["unusual_wow_change"] = (
        (changes - median).abs() > 3 * scale if scale > 0 else False
    )
    return output


def lag_autocorrelations(orders: pd.Series, lags: tuple[int, ...] = ACF_LAGS) -> pd.DataFrame:
    """Use exact prior weeks and normalize autocovariance by the centered sum of squares."""
    grid = _week_grid(orders)
    present = grid.notna()
    values = grid.to_numpy(dtype=float)
    if present.sum() >= 2:
        slope, intercept = np.polyfit(grid.index[present], grid[present], 1)
        residuals = values - (slope * grid.index.to_numpy() + intercept)
    else:
        residuals = np.full(len(grid), np.nan)
    centered = [values - grid.mean(), residuals]
    denominators = [np.nansum(series**2) for series in centered]
    if denominators[1] <= np.finfo(float).eps * denominators[0]:
        denominators[1] = 0.0
    records = []
    for lag in lags:
        if lag <= 0:
            raise ValueError("Autocorrelation lags must be positive")
        pairs = int((present & present.shift(lag, fill_value=False)).sum())
        results = [
            float(np.nansum(series[lag:] * series[:-lag]) / denominator)
            if pairs and denominator > 0 else np.nan
            for series, denominator in zip(centered, denominators)
        ]
        records.append((lag, pairs, *results))
    return pd.DataFrame(records, columns=["lag_weeks", "paired_weeks", "raw_acf", "detrended_acf"])


def _week_grid(orders: pd.Series) -> pd.Series:
    if orders.empty or not orders.index.is_unique:
        raise ValueError("Temporal summaries require at least one week and unique week numbers")
    first, last = int(orders.index.min()), int(orders.index.max())
    return orders.reindex(pd.RangeIndex(first, last + 1, name=orders.index.name))


def matched_week_totals(merged: pd.DataFrame, lag: int) -> pd.DataFrame:
    """Compare orders for the intersection of observed center-meal pairs at each lag."""
    if lag <= 0:
        raise ValueError("The comparison lag must be positive")
    current = merged[["week", *PAIR_KEYS, "num_orders"]]
    prior = current.assign(week=current["week"] + lag)
    pairs = current.merge(
        prior, on=["week", *PAIR_KEYS], suffixes=("_now", "_prior"), validate="one_to_one"
    )
    return pairs.groupby("week").agg(
        matched_pairs=("num_orders_now", "size"),
        matched_current_orders=("num_orders_now", "sum"),
        matched_previous_orders=("num_orders_prior", "sum"),
    )


def _comparison_52(merged: pd.DataFrame, weekly: pd.DataFrame) -> pd.DataFrame:
    totals = weekly[["total_orders", "observed_pairs"]]
    comparison = totals.join(totals.shift(52), lsuffix="_now", rsuffix="_earlier")
    comparison = comparison.dropna(subset=["total_orders_now", "total_orders_earlier"])
    comparison = comparison.join(matched_week_totals(merged, 52))
    comparison["matched_pairs"] = comparison["matched_pairs"].fillna(0).astype(int)
    comparison["matched_share_of_current_pairs"] = (
        comparison["matched_pairs"] / comparison["observed_pairs_now"]
    )
    for prefix, current, prior in [
        ("all_pair", "total_orders_now", "total_orders_earlier"),
        ("matched_pair", "matched_current_orders", "matched_previous_orders"),
    ]:
        denominator = comparison[prior].where(comparison[prior] > 0)
        comparison[f"{prefix}_change_percent"] = 100 * (comparison[current] - comparison[prior]) / denominator
    comparison.insert(0, "earlier_week", comparison.index - 52)
    return comparison


def _within_period_profiles(orders: pd.Series) -> list[dict[str, Any]]:
    """Compare repeat-position shapes after detrending, across nonoverlapping blocks."""
    profiles: list[pd.Series] = []
    for offset in range(0, len(orders), 52):
        block = orders.iloc[offset:offset + 52].reset_index(drop=True)
        available = block.dropna()
        if len(available) < 3:
            break
        slope, intercept = np.polyfit(available.index, available, 1)
        profiles.append(block - (slope * block.index + intercept))
    comparisons = []
    for left, right in ((0, 1), (1, 2), (0, 2)):
        if right >= len(profiles):
            continue
        a, b = profiles[left].align(profiles[right])
        corr = a.corr(b)
        comparisons.append({
            "earlier_block": left + 1,
            "later_block": right + 1,
            "paired_positions": int((a.notna() & b.notna()).sum()),
            "detrended_profile_correlation": _number(corr),
        })
    return comparisons


def _number(value: float) -> float | None:
    return float(value) if np.isfinite(value) else None


def _frequency_screen(series: pd.Series, max_period: int) -> dict[str, Any]:
    if series.isna().any() or len(series) < 8 or series.nunique() < 2:
        return {"peak_period_weeks": None, "peak_share_of_band_power": None}
    frequency, power = periodogram(series, fs=1.0, window="hann", detrend="linear")
    band = (frequency >= 1 / max_period) & (frequency <= 0.5)
    band_power = power[band]
    if not len(band_power) or band_power.sum() == 0:
        return {"peak_period_weeks": None, "peak_share_of_band_power": None}
    peak = int(band_power.argmax())
    return {
        "peak_period_weeks": float(1 / frequency[band][peak]),
        "peak_share_of_band_power": float(band_power[peak] / band_power.sum()),
    }


def _segment_changes(
    merged: pd.DataFrame, weeks: pd.Index, meals: pd.DataFrame, variability: pd.DataFrame
) -> pd.DataFrame:
    work = merged[["week", "category", "center_type", "any_promotion", "meal_id", "num_orders"]].copy()
    for name, selected in (
        ("pareto_meal", meals.loc[meals["in_pareto_80"], "meal_id"]),
        ("priority_meal", variability.loc[
            variability["planning_segment"].eq("High volume / high variability"), "meal_id"
        ]),
    ):
        work[name] = np.where(work["meal_id"].isin(selected), "Selected", "Other")
    frames = []
    for dimension in ("category", "center_type", "any_promotion", "pareto_meal", "priority_meal"):
        grouped = work.groupby([dimension, "week"]).agg(orders=("num_orders", "sum"), rows=("num_orders", "size"))
        for segment in grouped.index.get_level_values(0).unique():
            segment_weeks = grouped.loc[segment].reindex(weeks)
            blocks = (segment_weeks.iloc[:13], segment_weeks.iloc[-13:])
            early, recent = (part["orders"].mean() for part in blocks)
            rate_early, rate_recent = (
                part["orders"].sum() / part["rows"].sum() if part["rows"].sum() else np.nan
                for part in blocks
            )
            frames.append({
                "dimension": dimension, "segment": str(segment),
                "early_weeks_observed": int(blocks[0]["orders"].count()),
                "recent_weeks_observed": int(blocks[1]["orders"].count()),
                "early_mean_weekly_orders": early, "recent_mean_weekly_orders": recent,
                "weekly_change_percent": 100 * (recent / early - 1) if early > 0 else np.nan,
                "early_orders_per_observation": rate_early, "recent_orders_per_observation": rate_recent,
                "orders_per_observation_change_percent": (
                    100 * (rate_recent / rate_early - 1) if rate_early > 0 else np.nan
                ),
            })
    return pd.DataFrame(frames)


def compute_temporal_analysis(
    merged: pd.DataFrame, weekly: pd.DataFrame, meals: pd.DataFrame, variability: pd.DataFrame,
) -> tuple[dict[str, Any], dict[str, pd.DataFrame]]:
    """Describe movement, coverage, comparable pairs, and exploratory periodicity."""
    weeks = pd.RangeIndex(int(weekly["week"].min()), int(weekly["week"].max()) + 1, name="week")
    coverage = merged.groupby("week").agg(
        active_centers=("center_id", "nunique"), observed_meals=("meal_id", "nunique"),
        promo_share=("any_promotion", "mean"), median_checkout=("checkout_price", "median"),
        median_discount_percent=("discount_percent", "median"),
    )
    diagnostic = weekly.set_index("week")[["total_orders", "observations"]].reindex(weeks).join(coverage)
    # The validated source has one row per observed center-meal combination in each week.
    diagnostic["observed_pairs"] = diagnostic["observations"].fillna(0).astype(int)
    diagnostic["orders_per_observation"] = diagnostic["total_orders"] / diagnostic["observations"]
    diagnostic["promo_share_percent"] = 100 * diagnostic.pop("promo_share")
    orders = diagnostic["total_orders"]
    diagnostic = diagnostic.join(rolling_diagnostics(orders)).join(matched_week_totals(merged, 1))
    diagnostic["matched_wow_change_percent"] = 100 * (
        diagnostic["matched_current_orders"] - diagnostic["matched_previous_orders"]
    ) / diagnostic["matched_previous_orders"].where(diagnostic["matched_previous_orders"] > 0)
    acf = lag_autocorrelations(orders)
    comparative = _comparison_52(merged, diagnostic)
    segments = _segment_changes(merged, weeks, meals, variability)
    deltas = diagnostic[
        ["total_orders", "observations", "promo_share_percent", "median_checkout",
         "median_discount_percent", "active_centers", "observed_meals"]
    ].diff()
    covariates = deltas.corr(method="spearman")["total_orders"].drop("total_orders")
    first, last = orders.iloc[:13].mean(), orders.iloc[-13:].mean()
    observations = orders.dropna()
    slope = np.polyfit(observations.index, observations, 1)[0] if len(observations) >= 2 else np.nan
    context_weeks = {int(orders.idxmin()), int(orders.idxmax())}
    changes = diagnostic["wow_change_percent"].dropna()
    if not changes.empty:
        context_weeks.update([int(changes.idxmin()), int(changes.idxmax())])
    contexts = []
    for week in sorted(context_weeks):
        row = diagnostic.loc[week]
        previous = diagnostic.reindex([week - 1]).iloc[0]
        contexts.append({
            "week": week, "orders": int(row["total_orders"]),
            "wow_percent": _number(row["wow_change_percent"]),
            "matched_wow_percent": _number(row["matched_wow_change_percent"]),
            "observed_pairs": int(row["observed_pairs"]),
            "prior_observed_pairs": _number(previous["observed_pairs"]),
            "active_centers": int(row["active_centers"]),
            "observed_meals": int(row["observed_meals"]),
            "promo_share_percent": _number(row["promo_share_percent"]),
            "prior_promo_share_percent": _number(previous["promo_share_percent"]),
            "median_checkout": _number(row["median_checkout"]),
            "prior_median_checkout": _number(previous["median_checkout"]),
            "next_four_week_mean_orders": _number(orders.loc[week + 1:week + 4].mean()),
            "previous_four_week_mean_orders": _number(orders.loc[week - 4:week - 1].mean()),
        })
    metrics = {
        "observed_weeks": int(orders.count()), "unobserved_weeks": int(orders.isna().sum()),
        "mean_weekly_orders": float(orders.mean()),
        "observations_per_week_min": int(diagnostic["observations"].min()),
        "observations_per_week_max": int(diagnostic["observations"].max()),
        "active_centers_min": int(diagnostic["active_centers"].min()),
        "active_centers_max": int(diagnostic["active_centers"].max()),
        "observed_meals_min": int(diagnostic["observed_meals"].min()),
        "observed_meals_max": int(diagnostic["observed_meals"].max()),
        "linear_slope_orders_per_week": _number(slope),
        "first_13_week_mean_orders": _number(first),
        "last_13_week_mean_orders": _number(last),
        "last_vs_first_13_week_change_percent": _number(100 * (last / first - 1)) if first > 0 else None,
        "first_13_week_cv": _number(diagnostic["rolling_cv_13w"].iloc[12]) if len(weeks) >= 13 else None,
        "last_13_week_cv": _number(diagnostic["rolling_cv_13w"].iloc[-1]),
        "flagged_wow_weeks": diagnostic.index[diagnostic["unusual_wow_change"]].to_list(),
        "major_week_context": contexts,
        "wow_change_in_levels_spearman": {key: _number(value) for key, value in covariates.items()},
        "seasonality": {
            "observed_52_week_equivalents": float(orders.count() / 52),
            "complete_52_week_blocks": sum(
                bool(orders.iloc[i:i + 52].count() == 52) for i in range(0, len(orders), 52)
            ),
            "detrended_acf_lag_1": _number(acf.set_index("lag_weeks").loc[1, "detrended_acf"]),
            "detrended_acf_lag_52": _number(acf.set_index("lag_weeks").loc[52, "detrended_acf"]),
            "detrended_profile_comparisons": _within_period_profiles(orders),
            "frequency_full_2_to_52": _frequency_screen(orders, 52),
            "frequency_first_half_2_to_26": _frequency_screen(orders.iloc[:len(orders) // 2], 26),
            "frequency_second_half_2_to_26": _frequency_screen(orders.iloc[len(orders) // 2:], 26),
        },
        "relative_52_week": {
            "comparisons": int(len(comparative)),
            "median_all_change_percent": _number(comparative["all_pair_change_percent"].median()),
            "median_matched_change_percent": _number(comparative["matched_pair_change_percent"].median()),
            "median_matched_share_of_current_pairs": _number(comparative["matched_share_of_current_pairs"].median()),
        },
    }
    return metrics, {
        "weekly_temporal_diagnostics.csv": diagnostic.reset_index(),
        "temporal_autocorrelation.csv": acf,
        "relative_52_week_demand.csv": comparative.reset_index(),
        "temporal_segment_changes.csv": segments,
    }
