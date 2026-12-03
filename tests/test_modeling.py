import json

import numpy as np
import pandas as pd
import pytest

from src.config import METRICS_DIR, TABLES_DIR
from src.modeling import (
    STRATEGY_LABELS,
    _recursive_predictions,
    add_historical_lag_features,
)


def test_lag_features_use_prior_values_only() -> None:
    toy = pd.DataFrame(
        {
            "center_id": [1, 1, 1, 1],
            "meal_id": [10, 10, 10, 10],
            "week": [1, 2, 4, 5],
            "num_orders": [100, 120, 999, 160],
        }
    )
    featured = add_historical_lag_features(toy)
    assert np.isnan(featured.loc[0, "lag_1_orders"])
    assert featured.loc[1, "lag_1_orders"] == 100
    assert np.isnan(featured.loc[2, "lag_1_orders"])
    assert featured.loc[3, "lag_1_orders"] == 999
    assert featured.loc[2, "rolling_mean_4"] == 110


def test_temporal_split_metrics_do_not_overlap() -> None:
    metrics = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    assert metrics["training_week_max"] < metrics["validation_week_min"]
    assert metrics["validation_week_min"] == 136
    assert metrics["validation_week_max"] == 145


def test_recursive_history_uses_forecasts_and_handles_gaps() -> None:
    history = pd.DataFrame(
        {"center_id": [1, 1], "meal_id": [10, 10], "week": [1, 2], "num_orders": [10, 20]}
    )
    future = pd.DataFrame(
        {"id": [1, 2, 3, 4], "center_id": [1, 1, 1, 2],
         "meal_id": [10, 10, 10, 10], "week": [3, 4, 6, 6]}
    )
    forecast = _recursive_predictions(history, future, "rolling_average")
    assert forecast["prediction"].tolist() == [15, 15, 15, 15]
    assert forecast["lag_1_orders"].iloc[:2].tolist() == [20, 15]
    assert forecast["lag_1_orders"].iloc[2:].isna().all()
    assert np.isnan(forecast["rolling_mean_4"].iloc[-1])
    with pytest.raises(ValueError, match="exclude observed outcomes"):
        _recursive_predictions(history, future.assign(num_orders=999), "rolling_average")
    with pytest.raises(ValueError, match="history must end"):
        _recursive_predictions(history, future.assign(week=2), "rolling_average")


def test_all_forecasts_use_same_rows_and_selection_matches_mae() -> None:
    metrics = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    predictions = pd.read_csv(TABLES_DIR / "validation_predictions.csv")
    assert len(predictions) == metrics["comparison_rows_all_models"] == 32_821
    assert predictions["id"].is_unique
    assert int(predictions["exact_previous_week_available"].sum()) == 31_245
    assert set(predictions["week"]) == set(range(136, 146))
    assert {row["strategy_key"] for row in metrics["candidate_results"]} == set(STRATEGY_LABELS)
    for row in metrics["candidate_results"]:
        key = row["strategy_key"]
        for suffix, metric in [
            ("prediction", "recursive_10_week_mae_all_rows"),
            ("one_step_prediction", "one_step_mae_all_rows"),
        ]:
            forecast = predictions[f"{key}_{suffix}"]
            assert forecast.notna().all() and forecast.ge(0).all()
            assert (forecast - predictions["num_orders"]).abs().mean() == pytest.approx(row[metric])
    winner = min(
        metrics["candidate_results"],
        key=lambda row: (row["recursive_10_week_mae_all_rows"], row["strategy_key"]),
    )
    study = metrics["temporal_feature_study"]
    if metrics["selected_feature_set"] == "extended_temporal":
        assert metrics["selected_model_key"] == "hist_gradient_boosting"
        assert study["passes_replacement_rule"]
        assert study["development_wins"] == len(study["development_origins"])
        assert study["holdout_extended_mae"] < winner["recursive_10_week_mae_all_rows"]
        chosen = predictions["extended_hist_gradient_boosting_prediction"]
    else:
        assert metrics["selected_model_key"] == winner["strategy_key"]
        chosen = predictions[f"{winner['strategy_key']}_prediction"]
    assert predictions["selected_model_prediction"].equals(chosen)

