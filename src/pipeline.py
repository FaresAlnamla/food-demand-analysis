from __future__ import annotations

import platform
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn

from src.analysis import (
    compute_center_performance,
    compute_discount_analysis,
    compute_kpis,
    compute_product_performance,
    compute_promotion_analysis,
    compute_variability,
    compute_weekly,
    data_quality_summary,
    summary_metrics,
)
from src.config import METRICS_DIR, REPORTS_DIR, TABLES_DIR, ensure_output_directories
from src.data import load_raw_data, merge_historical, merge_test, source_manifest
from src.modeling import (
    STRATEGY_LABELS, evaluate_temporal_features, generate_test_predictions, temporal_validation,
)
from src.reporting import (
    create_notebook,
    write_cleaning_decisions,
    write_client_report,
    write_json,
    write_kpi_dictionary,
    write_readme,
    write_weekly_forecast,
)
from src.temporal import compute_temporal_analysis, verify_week_metadata
from src.visualization import create_figures, create_temporal_figures


PUBLIC_TABLE_REDACTIONS = {
    "center_performance.csv": ["city_code", "region_code"],
    "meal_performance.csv": ["cuisine"],
    "meal_variability.csv": ["cuisine"],
}


def _profile_frame(frame: pd.DataFrame) -> dict[str, Any]:
    numeric_summary: dict[str, dict[str, float]] = {}
    for column in frame.select_dtypes(include="number").columns:
        series = frame[column]
        numeric_summary[column] = {
            "min": float(series.min()),
            "q1": float(series.quantile(0.25)),
            "median": float(series.median()),
            "mean": float(series.mean()),
            "q3": float(series.quantile(0.75)),
            "max": float(series.max()),
        }
    return {
        "rows": int(len(frame)),
        "columns": int(len(frame.columns)),
        "column_names": list(frame.columns),
        "dtypes": {column: str(dtype) for column, dtype in frame.dtypes.items()},
        "missing_values": {
            column: int(value) for column, value in frame.isna().sum().items()
        },
        "duplicate_rows": int(frame.duplicated().sum()),
        "numeric_summary": numeric_summary,
    }


def run_pipeline() -> dict[str, Any]:
    ensure_output_directories()
    bundle = load_raw_data()
    manifest = source_manifest()
    if not all(item["matches_discovery_hash"] for item in manifest.values()):
        raise ValueError("At least one raw source hash differs from the discovery hash")

    merged, merge_audit = merge_historical(bundle)
    merged_test, test_merge_audit = merge_test(bundle)
    quality = data_quality_summary(bundle, merged)
    weekly = compute_weekly(merged)
    meals, categories, cuisines = compute_product_performance(merged)
    centers, center_types, op_area = compute_center_performance(merged)
    promotion, promotion_matched = compute_promotion_analysis(merged)
    discount, discount_bands, discount_interaction = compute_discount_analysis(merged)
    variability = compute_variability(merged)
    kpis = compute_kpis(merged, weekly)
    summary = summary_metrics(
        weekly, meals, categories, cuisines, centers, center_types, promotion, variability
    )
    temporal_metrics, temporal_tables = compute_temporal_analysis(merged, weekly, meals, variability)
    temporal_metrics["week_metadata"] = verify_week_metadata(bundle.train, bundle.test)

    _, model_metrics, validation_predictions, featured = temporal_validation(merged)
    study, backtests, extended_predictions = evaluate_temporal_features(
        merged, featured, validation_predictions
    )
    model_metrics["temporal_feature_study"] = study
    model_metrics["original_candidate_feature_set"] = "original"
    use_extended = study["passes_replacement_rule"] and (
        study["holdout_extended_mae"] < model_metrics["selected_model_recursive_mae"]
    )
    model_metrics["selected_feature_set"] = "extended_temporal" if use_extended else "original"
    model_metrics["selection_rule"] = (
        "Preserve the original comparison. Promote the extended HistGradientBoosting only "
        "if it wins every development fold and beats the selected original model on the final holdout."
    )
    validation_predictions["extended_hist_gradient_boosting_prediction"] = (
        validation_predictions["id"].map(extended_predictions).astype(int)
    )
    if use_extended:
        mae = study["holdout_extended_mae"]
        baseline_mae = model_metrics["previous_week_baseline_mae"]
        model_metrics.update({
            "selected_model_key": "hist_gradient_boosting",
            "selected_model": STRATEGY_LABELS["hist_gradient_boosting"],
            "selected_model_recursive_mae": mae,
            "mae_difference_vs_baseline": mae - baseline_mae,
            "mae_improvement_percent": 100 * (baseline_mae - mae) / baseline_mae,
            "model_beats_baseline": mae < baseline_mae,
        })
        validation_predictions["selected_model"] = model_metrics["selected_model"]
        validation_predictions["selected_model_prediction"] = validation_predictions["extended_hist_gradient_boosting_prediction"]
        validation_predictions["model_prediction"] = validation_predictions["selected_model_prediction"]
    test_predictions, _ = generate_test_predictions(
        historical=merged,
        featured_historical=featured,
        test=merged_test,
        selected_model_key=model_metrics["selected_model_key"],
        extended=use_extended,
    )
    model_metrics.update(
        {
            "test_prediction_rows": int(len(test_predictions)),
            "test_week_min": int(test_predictions["week"].min()),
            "test_week_max": int(test_predictions["week"].max()),
            "total_predicted_test_orders": int(
                test_predictions["predicted_num_orders"].sum()
            ),
            "test_inference_method": model_metrics["selected_model"],
            "test_inference_feature_set": model_metrics["selected_feature_set"],
            "test_inference_is_recursive": True,
            "test_rows_with_missing_rolling_history": int(
                test_predictions["rolling_mean_4"].isna().sum()
            ),
        }
    )

    profiles = {
        "train.csv": _profile_frame(bundle.train),
        "test.csv": _profile_frame(bundle.test),
        "meal_info.csv": _profile_frame(bundle.meals),
        "fulfilment_center_info.csv": _profile_frame(bundle.centers),
        "unique_train_ids": int(bundle.train["id"].nunique()),
        "unique_test_ids": int(bundle.test["id"].nunique()),
        "historical_week_min": int(bundle.train["week"].min()),
        "historical_week_max": int(bundle.train["week"].max()),
        "test_week_min": int(bundle.test["week"].min()),
        "test_week_max": int(bundle.test["week"].max()),
    }
    environment = {
        "python": platform.python_version(),
        "pandas": pd.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }

    write_json(METRICS_DIR / "source_manifest.json", manifest)
    write_json(METRICS_DIR / "data_profile.json", profiles)
    write_json(METRICS_DIR / "merge_audit.json", merge_audit)
    write_json(METRICS_DIR / "test_merge_audit.json", test_merge_audit)
    write_json(METRICS_DIR / "kpis.json", kpis)
    write_json(METRICS_DIR / "summary_metrics.json", summary)
    write_json(METRICS_DIR / "discount_correlation.json", discount)
    write_json(METRICS_DIR / "op_area_correlation.json", op_area)
    write_json(METRICS_DIR / "model_metrics.json", model_metrics)
    write_json(METRICS_DIR / "temporal_metrics.json", temporal_metrics)
    write_json(METRICS_DIR / "environment.json", environment)

    forecast_mae_by_week = pd.DataFrame(
        {
            key: (
                validation_predictions[f"{key}_prediction"]
                - validation_predictions["num_orders"]
            ).abs()
            for key in STRATEGY_LABELS
        }
    ).groupby(validation_predictions["week"]).mean().reset_index()
    validation_errors = (
        validation_predictions["extended_hist_gradient_boosting_prediction"] - validation_predictions["num_orders"]
    ).abs()
    forecast_mae_by_week["extended_hist_gradient_boosting"] = (
        forecast_mae_by_week["week"].map(validation_errors.groupby(validation_predictions["week"]).mean())
    )
    tables = {
        "data_quality_summary.csv": quality,
        "weekly_demand.csv": weekly,
        "meal_performance.csv": meals,
        "category_performance.csv": categories,
        "cuisine_performance.csv": cuisines,
        "center_performance.csv": centers,
        "center_type_performance.csv": center_types,
        "promotion_effectiveness.csv": promotion,
        "discount_bands.csv": discount_bands,
        "discount_promotion_interaction.csv": discount_interaction,
        "meal_variability.csv": variability,
        "validation_predictions.csv": validation_predictions,
        "forecast_mae_by_week.csv": forecast_mae_by_week,
        "temporal_feature_backtests.csv": backtests,
        **temporal_tables,
    }
    for filename, frame in tables.items():
        frame.drop(columns=PUBLIC_TABLE_REDACTIONS.get(filename, [])).to_csv(
            TABLES_DIR / filename, index=False
        )
    test_predictions.to_csv(REPORTS_DIR / "test_predictions.csv", index=False)
    write_weekly_forecast(test_predictions, TABLES_DIR / "future_demand_by_week.csv")

    figures = create_figures(
        merged=merged,
        weekly=weekly,
        meals=meals,
        categories=categories,
        centers=centers,
        center_types=center_types,
        promotion=promotion,
        promotion_matched=promotion_matched,
        discount_correlation=discount,
        variability=variability,
    )
    figures += create_temporal_figures(
        temporal_tables["weekly_temporal_diagnostics.csv"],
        temporal_tables["temporal_autocorrelation.csv"],
        temporal_tables["relative_52_week_demand.csv"],
    )
    write_cleaning_decisions(quality)
    write_kpi_dictionary()
    write_client_report(
        kpis=kpis,
        summary=summary,
        promotion=promotion,
        discount=discount,
        discount_interaction=discount_interaction,
        op_area=op_area,
        variability=variability,
        model_metrics=model_metrics,
        temporal_metrics=temporal_metrics,
        segments=temporal_tables["temporal_segment_changes.csv"],
    )
    write_readme(kpis, summary, model_metrics, temporal_metrics)
    create_notebook()

    run_summary = {
        "total_orders": kpis["total_orders"],
        "average_weekly_demand": kpis["average_weekly_demand"],
        "meal_pareto_count": summary["meal_pareto_count"],
        "baseline_mae": model_metrics["previous_week_baseline_mae"],
        "selected_model": model_metrics["selected_model"],
        "selected_model_mae": model_metrics["selected_model_recursive_mae"],
        "figures_created": figures,
        "test_prediction_rows": len(test_predictions),
    }
    write_json(METRICS_DIR / "run_summary.json", run_summary)
    return run_summary

