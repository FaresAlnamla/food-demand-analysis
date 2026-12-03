from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from src.config import RANDOM_STATE


KEYS = ["center_id", "meal_id"]
CATEGORICAL_FEATURES = [
    "center_id",
    "meal_id",
    "category",
    "cuisine",
    "center_type",
    "city_code",
    "region_code",
]
NUMERIC_FEATURES = [
    "week",
    "checkout_price",
    "base_price",
    "discount_percent",
    "emailer_for_promotion",
    "homepage_featured",
    "op_area",
    "lag_1_orders",
    "rolling_mean_4",
    "rolling_std_4",
]
FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES
EXTRA_LAGS = (2, 4, 13)
EXPERIMENTAL_FEATURES = (
    *(f"lag_{lag}_orders" for lag in EXTRA_LAGS),
    "rolling_mean_8", "rolling_std_8", "recent_growth_orders",
)
MODEL_KEYS = ["linear_regression", "random_forest", "hist_gradient_boosting"]
STRATEGY_LABELS = {
    "previous_week": "Previous-week baseline",
    "rolling_average": "Historical rolling-average baseline",
    "linear_regression": "Linear Regression",
    "random_forest": "Random Forest",
    "hist_gradient_boosting": "HistGradientBoosting",
}


def add_historical_lag_features(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.sort_values(KEYS + ["week"]).copy()
    grouped = work.groupby(KEYS, sort=False)
    previous_week = grouped["week"].shift(1)
    previous_orders = grouped["num_orders"].shift(1)
    work["lag_1_orders"] = previous_orders.where(work["week"] - previous_week == 1)
    work["rolling_mean_4"] = grouped["num_orders"].transform(
        lambda series: series.shift(1).rolling(4, min_periods=1).mean()
    )
    work["rolling_std_4"] = grouped["num_orders"].transform(
        lambda series: series.shift(1).rolling(4, min_periods=2).std(ddof=1)
    )
    return work.sort_index()


def _linear_preprocessor() -> ColumnTransformer:
    categorical = OneHotEncoder(handle_unknown="ignore", dtype=np.float32)
    numeric = Pipeline(
        steps=[
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler(with_mean=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("categorical", categorical, CATEGORICAL_FEATURES),
            ("numeric", numeric, NUMERIC_FEATURES),
        ]
    )


def _tree_preprocessor(extra_features: tuple[str, ...] = ()) -> ColumnTransformer:
    categorical = OrdinalEncoder(
        handle_unknown="use_encoded_value",
        unknown_value=-1,
        encoded_missing_value=-1,
        dtype=np.float32,
    )
    numeric = Pipeline(steps=[("impute", SimpleImputer(strategy="median"))])
    return ColumnTransformer(
        transformers=[
            ("categorical", categorical, CATEGORICAL_FEATURES),
            ("numeric", numeric, [*NUMERIC_FEATURES, *extra_features]),
        ],
        sparse_threshold=0.0,
    )


def build_model(model_key: str = "linear_regression", *, extended: bool = False) -> Pipeline:
    if model_key == "linear_regression":
        return Pipeline(
            steps=[
                ("preprocessing", _linear_preprocessor()),
                ("regressor", LinearRegression(n_jobs=-1)),
            ]
        )
    if model_key == "random_forest":
        return Pipeline(
            steps=[
                ("preprocessing", _tree_preprocessor()),
                (
                    "regressor",
                    RandomForestRegressor(
                        n_estimators=60,
                        max_depth=18,
                        min_samples_leaf=5,
                        max_features=0.7,
                        max_samples=0.7,
                        n_jobs=-1,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        )
    if model_key == "hist_gradient_boosting":
        extra_features = EXPERIMENTAL_FEATURES if extended else ()
        categorical_mask = [True] * len(CATEGORICAL_FEATURES) + [False] * len(
            [*NUMERIC_FEATURES, *extra_features]
        )
        return Pipeline(
            steps=[
                ("preprocessing", _tree_preprocessor(extra_features)),
                (
                    "regressor",
                    HistGradientBoostingRegressor(
                        loss="absolute_error",
                        learning_rate=0.08,
                        max_iter=160,
                        max_leaf_nodes=31,
                        min_samples_leaf=30,
                        l2_regularization=1.0,
                        categorical_features=categorical_mask,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        )
    raise ValueError(f"Unknown model key: {model_key}")


def _prepare_features(frame: pd.DataFrame, *, extended: bool = False) -> pd.DataFrame:
    columns = [*FEATURES, *EXPERIMENTAL_FEATURES] if extended else FEATURES
    missing = sorted(set(columns) - set(frame.columns))
    if missing:
        raise ValueError(f"Forecast feature columns are missing: {missing}")
    result = frame[columns].copy()
    for column in CATEGORICAL_FEATURES:
        result[column] = result[column].astype(str)
    return result


def temporal_validation(
    historical: pd.DataFrame, validation_weeks: int = 10
) -> tuple[dict[str, Pipeline], dict[str, Any], pd.DataFrame, pd.DataFrame]:
    """Evaluate one-step and deployment-aligned recursive forecasts."""
    featured = add_historical_lag_features(historical)
    max_week = int(featured["week"].max())
    validation_start = max_week - validation_weeks + 1
    training = featured.loc[featured["week"] < validation_start].copy()
    validation = featured.loc[featured["week"] >= validation_start].copy()
    if training.empty or validation.empty:
        raise ValueError("The chronological split requires training and validation rows")
    if int(training["week"].max()) >= int(validation["week"].min()):
        raise AssertionError("Temporal training and validation periods overlap")

    fitted_models: dict[str, Pipeline] = {}
    for model_key in MODEL_KEYS:
        model = build_model(model_key)
        model.fit(_prepare_features(training), training["num_orders"])
        fitted_models[model_key] = model

    initial_history = historical.loc[
        historical["week"] < validation_start
    ].copy()
    validation_base = validation[
        ["id", "week", "center_id", "meal_id", "num_orders"]
    ].copy()
    validation_future = historical.loc[historical["week"] >= validation_start].drop(
        columns="num_orders"
    )
    exact_previous_mask = validation["lag_1_orders"].notna().to_numpy()
    if not exact_previous_mask.any():
        raise ValueError("The exact prior-week diagnostic requires at least one lag")
    candidate_results: list[dict[str, Any]] = []
    recursive_by_strategy: dict[str, pd.DataFrame] = {}
    validation_predictions = validation_base.copy()
    validation_predictions["exact_previous_week_available"] = exact_previous_mask

    for strategy_key in STRATEGY_LABELS:
        model = fitted_models.get(strategy_key)
        one_step = _one_step_predictions(
            validation, strategy_key, training["num_orders"], model
        )
        recursive = _recursive_predictions(
            initial_history, validation_future, strategy_key, model
        )
        recursive = validation_base[["id", "num_orders"]].merge(
            recursive, on="id", how="left", validate="one_to_one"
        )
        if recursive["prediction"].isna().any():
            raise AssertionError(f"Missing recursive predictions for {strategy_key}")
        recursive_by_strategy[strategy_key] = recursive
        recursive_values = recursive["prediction"].to_numpy()
        validation_predictions[f"{strategy_key}_one_step_prediction"] = one_step
        candidate_results.append(
            {
                "strategy_key": strategy_key,
                "model": STRATEGY_LABELS[strategy_key],
                "one_step_mae_all_rows": float(
                    mean_absolute_error(validation["num_orders"], one_step)
                ),
                "one_step_mae_exact_previous_week_rows": float(
                    mean_absolute_error(
                        validation.loc[exact_previous_mask, "num_orders"],
                        one_step[exact_previous_mask],
                    )
                ),
                "recursive_10_week_mae_all_rows": float(
                    mean_absolute_error(
                        recursive["num_orders"], recursive_values
                    )
                ),
                "recursive_10_week_mae_exact_previous_week_rows": float(
                    mean_absolute_error(
                        recursive.loc[exact_previous_mask, "num_orders"],
                        recursive_values[exact_previous_mask],
                    )
                ),
                "recursive_missing_exact_lag_rows": int(recursive["lag_1_orders"].isna().sum()),
                "recursive_missing_rolling_history_rows": int(recursive["rolling_mean_4"].isna().sum()),
            }
        )

    candidate_table = pd.DataFrame(candidate_results)
    selected_row = candidate_table.sort_values(
        ["recursive_10_week_mae_all_rows", "strategy_key"]
    ).iloc[0]
    selected_key = str(selected_row["strategy_key"])
    previous_row = candidate_table.loc[
        candidate_table["strategy_key"] == "previous_week"
    ].iloc[0]
    selected_mae = float(selected_row["recursive_10_week_mae_all_rows"])
    previous_mae = float(previous_row["recursive_10_week_mae_all_rows"])

    exact_validation = validation.loc[exact_previous_mask].copy()
    legacy_linear = fitted_models["linear_regression"].predict(
        _prepare_features(exact_validation)
    )
    legacy_linear = np.clip(legacy_linear, 0, None)
    legacy_baseline = exact_validation["lag_1_orders"].to_numpy()

    metrics: dict[str, Any] = {
        "primary_validation_method": (
            "Ten-week recursive holdout. Predictions for each validation week feed "
            "the next week's lag and rolling features, matching test inference."
        ),
        "secondary_validation_method": (
            "One-week-ahead diagnostic using observed prior validation demand."
        ),
        "training_week_min": int(training["week"].min()),
        "training_week_max": int(training["week"].max()),
        "validation_week_min": int(validation["week"].min()),
        "validation_week_max": int(validation["week"].max()),
        "validation_horizon_weeks": validation_weeks,
        "training_rows": int(len(training)),
        "validation_rows": int(len(validation)),
        "comparison_rows_all_models": int(len(validation)),
        "comparison_rows_with_previous_week": int(exact_previous_mask.sum()),
        "comparison_coverage_percent": float(exact_previous_mask.mean() * 100),
        "candidate_results": candidate_results,
        "selected_model_key": selected_key,
        "selected_model": STRATEGY_LABELS[selected_key],
        "selected_model_recursive_mae": selected_mae,
        "previous_week_baseline_mae": previous_mae,
        "historical_rolling_average_baseline_mae": float(
            candidate_table.loc[
                candidate_table["strategy_key"] == "rolling_average",
                "recursive_10_week_mae_all_rows",
            ].iloc[0]
        ),
        "linear_regression_mae": float(
            candidate_table.loc[
                candidate_table["strategy_key"] == "linear_regression",
                "recursive_10_week_mae_all_rows",
            ].iloc[0]
        ),
        "random_forest_mae": float(
            candidate_table.loc[
                candidate_table["strategy_key"] == "random_forest",
                "recursive_10_week_mae_all_rows",
            ].iloc[0]
        ),
        "hist_gradient_boosting_mae": float(
            candidate_table.loc[
                candidate_table["strategy_key"] == "hist_gradient_boosting",
                "recursive_10_week_mae_all_rows",
            ].iloc[0]
        ),
        "mae_difference_vs_baseline": selected_mae - previous_mae,
        "mae_improvement_percent": float(
            (previous_mae - selected_mae) / previous_mae * 100
        ),
        "model_beats_baseline": bool(selected_mae < previous_mae),
        "legacy_one_step_exact_lag_rows": int(len(exact_validation)),
        "legacy_one_step_previous_week_baseline_mae": float(
            mean_absolute_error(exact_validation["num_orders"], legacy_baseline)
        ),
        "legacy_one_step_linear_regression_mae": float(
            mean_absolute_error(exact_validation["num_orders"], legacy_linear)
        ),
        "leakage_control": (
            "Preprocessing fits only pre-holdout rows. Training features use prior "
            "observations only. Validation outcomes are used only for primary scoring."
        ),
        "baseline_fallback": (
            "The previous-week baseline uses the trailing four-observation mean when "
            "the exact prior week is absent; remaining cold starts use the training median."
        ),
        "selection_rule": "Lowest MAE across all rows in the recursive holdout.",
    }
    for strategy_key, recursive in recursive_by_strategy.items():
        mapping = recursive.set_index("id")["prediction"]
        validation_predictions[f"{strategy_key}_prediction"] = (
            validation_predictions["id"].map(mapping).astype(int)
        )
    validation_predictions["selected_model"] = STRATEGY_LABELS[selected_key]
    validation_predictions["selected_model_prediction"] = validation_predictions[
        f"{selected_key}_prediction"
    ]
    validation_predictions["baseline_prediction"] = validation_predictions[
        "previous_week_prediction"
    ]
    validation_predictions["model_prediction"] = validation_predictions[
        "selected_model_prediction"
    ]
    return fitted_models, metrics, validation_predictions, featured


def _current_lag_features(
    current: pd.DataFrame, history: pd.DataFrame
) -> pd.DataFrame:
    """Construct features from the history available before the current week."""
    result = current.drop(
        columns=["lag_1_orders", "rolling_mean_4", "rolling_std_4"],
        errors="ignore",
    ).copy()
    lag = history[["center_id", "meal_id", "week", "num_orders"]].copy()
    lag["week"] = lag["week"] + 1
    lag = lag.rename(columns={"num_orders": "lag_1_orders"})
    result = result.merge(lag, on=KEYS + ["week"], how="left", validate="one_to_one")

    last_four = (
        history.sort_values(KEYS + ["week"])
        .groupby(KEYS, sort=False)
        .tail(4)
        .groupby(KEYS, as_index=False)
        .agg(
            rolling_mean_4=("num_orders", "mean"),
            rolling_std_4=("num_orders", "std"),
        )
    )
    return result.merge(last_four, on=KEYS, how="left", validate="many_to_one")


def _extended_lags(targets: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    """Look up exact lags. A missing pair-week stays missing."""
    work = targets.copy()
    keys = [*KEYS, "week"]
    observed = history.set_index(keys)["num_orders"]
    for lag in EXTRA_LAGS:
        prior_keys = targets[keys].assign(week=targets["week"] - lag)
        work[f"lag_{lag}_orders"] = observed.reindex(pd.MultiIndex.from_frame(prior_keys)).to_numpy()
    work["recent_growth_orders"] = work["lag_1_orders"] - work["lag_2_orders"]
    return work


def add_experimental_lag_features(featured: pd.DataFrame) -> pd.DataFrame:
    """Create the prespecified candidate's extra training features using only earlier demand."""
    ordered = featured.sort_values(KEYS + ["week"])
    work = _extended_lags(ordered, ordered)
    grouped = work.groupby(KEYS, sort=False)["num_orders"]
    work["rolling_mean_8"] = grouped.transform(lambda series: series.shift().rolling(8, min_periods=1).mean())
    work["rolling_std_8"] = grouped.transform(
        lambda series: series.shift().rolling(8, min_periods=2).std(ddof=1)
    )
    return work.sort_index()


def _current_experimental_features(current: pd.DataFrame, history: pd.DataFrame) -> pd.DataFrame:
    work = _extended_lags(current, history)
    trailing = (
        history.sort_values(KEYS + ["week"])
        .groupby(KEYS, sort=False).tail(8)
        .groupby(KEYS, as_index=False)
        .agg(rolling_mean_8=("num_orders", "mean"), rolling_std_8=("num_orders", "std"))
    )
    return work.merge(trailing, on=KEYS, how="left", validate="many_to_one")


def _baseline_prediction(
    featured: pd.DataFrame, strategy_key: str, fallback_value: float
) -> np.ndarray:
    if strategy_key == "previous_week":
        values = featured["lag_1_orders"].fillna(featured["rolling_mean_4"])
    elif strategy_key == "rolling_average":
        values = featured["rolling_mean_4"]
    else:
        raise ValueError(f"Not a baseline strategy: {strategy_key}")
    return values.fillna(fallback_value).to_numpy(dtype=float)


def _rounded_nonnegative(values: np.ndarray) -> np.ndarray:
    return np.rint(np.clip(values, 0, None)).astype(int)


def _recursive_predictions(
    initial_history: pd.DataFrame,
    future: pd.DataFrame,
    strategy_key: str,
    model: Pipeline | None = None,
    *,
    extended: bool = False,
) -> pd.DataFrame:
    """Forecast a multi-week horizon using only prior actuals or predictions."""
    if "num_orders" in future:
        raise ValueError("Recursive forecast input must exclude observed outcomes")
    if future.empty or initial_history.empty or initial_history["week"].max() >= future["week"].min():
        raise ValueError("Recursive forecast history must end before the first future week")
    history = initial_history[KEYS + ["week", "num_orders"]].copy()
    fallback_value = float(history["num_orders"].median())
    prediction_frames: list[pd.DataFrame] = []
    for week in sorted(future["week"].unique()):
        current = future.loc[future["week"] == week].copy()
        current = _current_lag_features(current, history)
        if strategy_key in {"previous_week", "rolling_average"}:
            raw_prediction = _baseline_prediction(
                current, strategy_key, fallback_value
            )
        else:
            if model is None:
                raise ValueError(f"A fitted model is required for {strategy_key}")
            if extended:
                current = _current_experimental_features(current, history)
            raw_prediction = model.predict(_prepare_features(current, extended=extended))
        prediction = _rounded_nonnegative(np.asarray(raw_prediction))
        current["prediction"] = prediction
        prediction_frames.append(
            current[
                [
                    "id",
                    "week",
                    "center_id",
                    "meal_id",
                    "prediction",
                    "lag_1_orders",
                    "rolling_mean_4",
                    *(EXPERIMENTAL_FEATURES if extended else ()),
                ]
            ]
        )
        history = pd.concat(
            [
                history,
                current[["center_id", "meal_id", "week"]].assign(
                    num_orders=prediction
                ),
            ],
            ignore_index=True,
        )
    return pd.concat(prediction_frames, ignore_index=True)


def evaluate_temporal_features(
    historical: pd.DataFrame,
    featured: pd.DataFrame,
    holdout_predictions: pd.DataFrame,
    *,
    origins: tuple[int, ...] = (95, 115, 125),
    horizon: int = 10,
) -> tuple[dict[str, Any], pd.DataFrame, pd.Series]:
    """Compare one fixed feature set on earlier folds before scoring the final holdout once."""
    validation_start = int(holdout_predictions["week"].min())
    if not origins or any(origin + horizon >= validation_start for origin in origins):
        raise ValueError("Development folds must end before the final holdout")
    model_key = "hist_gradient_boosting"
    extended_training = add_experimental_lag_features(featured.loc[featured["week"] < validation_start])
    scored: list[dict[str, Any]] = []
    for origin, split in [*((week, "development") for week in origins), (validation_start - 1, "holdout")]:
        history = historical.loc[historical["week"] <= origin]
        target = historical.loc[historical["week"].between(origin + 1, origin + horizon)]
        future = target.drop(columns="num_orders")
        actuals = target.set_index("id")["num_orders"]
        training = extended_training.loc[extended_training["week"] <= origin]

        def predict(model: Pipeline | None, key: str, *, extended: bool = False) -> pd.Series:
            prediction = _recursive_predictions(history, future, key, model, extended=extended)
            return prediction.set_index("id")["prediction"].reindex(actuals.index)

        if split == "development":
            original = build_model(model_key)
            original.fit(_prepare_features(training), training["num_orders"])
            baseline_mae = float(mean_absolute_error(actuals, predict(None, "previous_week")))
            original_mae = float(mean_absolute_error(actuals, predict(original, model_key)))
        else:
            recorded = holdout_predictions.set_index("id").reindex(actuals.index)
            baseline_mae = float(mean_absolute_error(actuals, recorded["previous_week_prediction"]))
            original_mae = float(mean_absolute_error(actuals, recorded[f"{model_key}_prediction"]))
        candidate = build_model(model_key, extended=True)
        candidate.fit(_prepare_features(training, extended=True), training["num_orders"])
        candidate_predictions = predict(candidate, model_key, extended=True)
        candidate_mae = float(mean_absolute_error(actuals, candidate_predictions))
        scored.append({
            "split": split, "training_through_week": origin,
            "first_forecast_week": origin + 1, "last_forecast_week": origin + horizon,
            "rows": len(target), "previous_week_mae": baseline_mae,
            "existing_model_mae": original_mae, "extended_model_mae": candidate_mae,
            "extended_minus_existing_mae": candidate_mae - original_mae,
        })

    scores = pd.DataFrame(scored)
    development = scores.loc[scores["split"] == "development"]
    repeatable = bool(development["extended_minus_existing_mae"].lt(0).all())
    final_row = scores.iloc[-1]
    return {
        "features_evaluated": list(EXPERIMENTAL_FEATURES),
        "roll_definition": "Last eight prior observations within the same center and meal",
        "selection_rule": "Require improvement at every development origin and the final holdout",
        "development_origins": list(origins),
        "development_rows": int(development["rows"].sum()),
        "development_wins": int(development["extended_minus_existing_mae"].lt(0).sum()),
        "development_existing_mae": float(np.average(development["existing_model_mae"], weights=development["rows"])),
        "development_extended_mae": float(np.average(development["extended_model_mae"], weights=development["rows"])),
        "holdout_previous_week_mae": float(final_row["previous_week_mae"]),
        "holdout_existing_mae": float(final_row["existing_model_mae"]),
        "holdout_extended_mae": float(final_row["extended_model_mae"]),
        "passes_replacement_rule": bool(repeatable and final_row["extended_minus_existing_mae"] < 0),
    }, scores, candidate_predictions


def _one_step_predictions(
    featured_validation: pd.DataFrame,
    strategy_key: str,
    training_target: pd.Series,
    model: Pipeline | None = None,
) -> np.ndarray:
    fallback_value = float(training_target.median())
    if strategy_key in {"previous_week", "rolling_average"}:
        raw_prediction = _baseline_prediction(
            featured_validation, strategy_key, fallback_value
        )
    else:
        if model is None:
            raise ValueError(f"A fitted model is required for {strategy_key}")
        raw_prediction = model.predict(_prepare_features(featured_validation))
    return _rounded_nonnegative(np.asarray(raw_prediction))


def generate_test_predictions(
    historical: pd.DataFrame,
    featured_historical: pd.DataFrame,
    test: pd.DataFrame,
    selected_model_key: str,
    *,
    extended: bool = False,
) -> tuple[pd.DataFrame, Pipeline | None]:
    """Fit the selected strategy on all history and forecast test weeks recursively."""
    final_model: Pipeline | None = None
    training = add_experimental_lag_features(featured_historical) if extended else featured_historical
    if selected_model_key in MODEL_KEYS:
        final_model = build_model(selected_model_key, extended=extended)
        final_model.fit(
            _prepare_features(training, extended=extended),
            training["num_orders"],
        )
    predictions = _recursive_predictions(
        historical, test, selected_model_key, final_model, extended=extended
    ).rename(columns={"prediction": "predicted_num_orders"})
    predictions["prediction_method"] = STRATEGY_LABELS[selected_model_key]
    return predictions[
        [
            "id",
            "week",
            "center_id",
            "meal_id",
            "predicted_num_orders",
            "prediction_method",
            "lag_1_orders",
            "rolling_mean_4",
            *(EXPERIMENTAL_FEATURES if extended else ()),
        ]
    ], final_model

