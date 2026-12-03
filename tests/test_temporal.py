import numpy as np
import pandas as pd
import pytest

from src.modeling import (
    EXPERIMENTAL_FEATURES,
    _current_experimental_features,
    _current_lag_features,
    _recursive_predictions,
    add_experimental_lag_features,
    add_historical_lag_features,
)
from src.temporal import lag_autocorrelations, matched_week_totals, rolling_diagnostics, verify_week_metadata


def test_rolling_statistics_sort_weeks_and_preserve_missing_weeks():
    orders = pd.Series(range(1, 18), index=range(1, 18), dtype=float).drop(index=5)
    result = rolling_diagnostics(orders.sort_index(ascending=False))

    assert result.index.tolist() == list(range(1, 18))
    assert result.loc[4, "rolling_mean_4w"] == 2.5
    assert pd.isna(result.loc[5, "rolling_mean_4w"])
    assert pd.isna(result.loc[6, "wow_change_orders"])
    assert result.loc[9, "rolling_mean_4w"] == 7.5
    assert result.loc[13, "rolling_mean_8w"] == 9.5
    assert pd.isna(result.loc[17, "rolling_cv_13w"])


def test_weekly_change_and_sample_variability_calculation():
    orders = pd.Series([0, *range(1, 14)], index=range(1, 15), dtype=float)
    result = rolling_diagnostics(orders)

    assert pd.isna(result.loc[2, "wow_change_percent"])
    assert result.loc[3, "wow_change_percent"] == 100
    assert result.loc[14, "rolling_mean_13w"] == 7
    assert result.loc[14, "rolling_cv_13w"] == pytest.approx(np.std(np.arange(1, 14), ddof=1) / 7)


def test_acf_uses_exact_week_distance_and_total_centered_variance():
    orders = pd.Series([10, 20, 10, 20], index=[1, 2, 4, 5])
    acf = lag_autocorrelations(orders, (1, 2, 3, 52)).set_index("lag_weeks")

    assert acf["paired_weeks"].tolist() == [2, 1, 2, 0]
    assert acf.loc[1, "raw_acf"] == -0.5
    assert acf.loc[2, "raw_acf"] == -0.25
    assert acf.loc[3, "raw_acf"] == 0.5
    assert pd.isna(acf.loc[52, "raw_acf"])


def test_detrending_leaves_no_acf_for_a_linear_sequence():
    orders = pd.Series([5, 10, 15, 20, 25], index=range(1, 6))
    acf = lag_autocorrelations(orders, (1,))
    assert not pd.isna(acf.at[0, "raw_acf"])
    assert pd.isna(acf.at[0, "detrended_acf"])


def test_relative_52_week_comparison_uses_only_common_center_meal_keys():
    facts = pd.DataFrame({
        "week": [1, 1, 53, 53, 53], "center_id": [1, 1, 1, 2, 1],
        "meal_id": [1, 2, 1, 1, 3], "num_orders": [12, 15, 24, 100, 100],
    })
    result = matched_week_totals(facts, 52)
    assert result.loc[53].tolist() == [1, 24, 12]


def test_date_like_labels_can_be_consistent_without_a_verified_calendar():
    weeks = pd.DataFrame({
        "week": [7, 8], "week_start": ["2024-01-01", "2024-01-08"],
        "week_end": ["2024-01-07 23:59:59", "2024-01-14 23:59:59"],
    })
    result = verify_week_metadata(weeks.iloc[:1], weeks.iloc[1:])
    assert result["date_like_labels_follow_week_index"]
    assert not result["calendar_mapping_verified"]


def test_extended_temporal_features_match_training_and_recursive_origins():
    history = pd.DataFrame({
        "week": [1, 10, 12, 13, 14, 15, 16, 17],
        "center_id": 1, "meal_id": 1, "num_orders": [10, 15, 20, 25, 30, 40, 55, 1000],
    })
    offline = add_experimental_lag_features(add_historical_lag_features(history))
    before = history.loc[history["week"] < 17]
    target = history.loc[history["week"] == 17].drop(columns="num_orders")
    online = _current_experimental_features(_current_lag_features(target, before), before)

    pd.testing.assert_series_equal(
        offline.iloc[-1][list(EXPERIMENTAL_FEATURES)], online.iloc[0][list(EXPERIMENTAL_FEATURES)],
        check_names=False,
    )
    assert offline.iloc[-1]["lag_2_orders"] == 40
    assert pd.isna(offline.iloc[-1]["lag_13_orders"])
    assert offline.iloc[-1]["recent_growth_orders"] == 15
    assert offline.iloc[-1]["rolling_mean_8"] == pytest.approx(before["num_orders"].mean())


def test_recursive_forecast_refuses_actuals_for_extended_candidate():
    history = pd.DataFrame({"week": [3], "num_orders": [15]})
    actual_future = pd.DataFrame({"week": [4], "num_orders": [18]})
    with pytest.raises(ValueError, match="exclude observed outcomes"):
        _recursive_predictions(history, actual_future, "hist_gradient_boosting", extended=True)
