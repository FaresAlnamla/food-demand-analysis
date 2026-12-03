import json
import zipfile
from xml.etree import ElementTree

import nbformat
import pandas as pd
import pytest

from src.config import DATA_DIR, FIGURES_DIR, METRICS_DIR, PROJECT_ROOT, REPORTS_DIR, TABLES_DIR


def test_required_generated_outputs_exist() -> None:
    required = [
        METRICS_DIR / "kpis.json",
        METRICS_DIR / "merge_audit.json",
        METRICS_DIR / "model_metrics.json",
        METRICS_DIR / "temporal_metrics.json",
        TABLES_DIR / "promotion_effectiveness.csv",
        TABLES_DIR / "meal_variability.csv",
        TABLES_DIR / "weekly_temporal_diagnostics.csv",
        TABLES_DIR / "relative_52_week_demand.csv",
        TABLES_DIR / "temporal_feature_backtests.csv",
        TABLES_DIR / "future_demand_by_week.csv",
        REPORTS_DIR / "client_report.md",
        REPORTS_DIR / "test_predictions.csv",
        PROJECT_ROOT / "notebooks" / "food_demand_analysis.ipynb",
        REPORTS_DIR / "presentation" / "food_demand_analysis_ar.pptx",
        REPORTS_DIR / "presentation" / "food_demand_analysis_ar.pdf",
    ]
    assert all(path.exists() and path.stat().st_size > 0 for path in required)
    assert len(list(FIGURES_DIR.glob("*.png"))) >= 4


def test_public_presentation_has_expected_slides_and_no_private_notes() -> None:
    presentation = REPORTS_DIR / "presentation" / "food_demand_analysis_ar.pptx"
    with zipfile.ZipFile(presentation) as archive:
        slides = [
            name
            for name in archive.namelist()
            if name.startswith("ppt/slides/slide") and name.endswith(".xml")
        ]
        assert not any(name.startswith(("ppt/notesSlides/", "ppt/notesMasters/")) for name in archive.namelist())
    assert len(slides) == 27


def test_presentation_forecast_chart_matches_canonical_metrics() -> None:
    metrics = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    presentation = REPORTS_DIR / "presentation" / "food_demand_analysis_ar.pptx"
    chart_ns = {"c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
    with zipfile.ZipFile(presentation) as archive:
        chart_files = [
            name for name in archive.namelist()
            if name.startswith("ppt/") and "/charts/chart" in name and name.endswith(".xml")
        ]
        assert len(chart_files) == 9
        chart_name = next(name for name in chart_files if name.endswith("/charts/chart9.xml"))
        chart = ElementTree.fromstring(archive.read(chart_name))
        values = [float(point.text) for point in chart.findall(".//c:val//c:pt/c:v", chart_ns)]
        assert any(name.startswith("ppt/embeddings/") for name in archive.namelist())
        assert metrics["selected_model"] in archive.read("ppt/slides/slide17.xml").decode()
    assert values == pytest.approx(
        [row["recursive_10_week_mae_all_rows"] for row in metrics["candidate_results"]]
        + [metrics["temporal_feature_study"]["holdout_extended_mae"]]
    )


def test_prediction_schema_and_count() -> None:
    predictions = pd.read_csv(REPORTS_DIR / "test_predictions.csv")
    keys = ["id", "week", "center_id", "meal_id"]
    expected = pd.read_csv(DATA_DIR / "test.csv", usecols=keys)
    first_history = pd.read_csv(
        DATA_DIR / "train.csv", usecols=["week", "center_id", "meal_id", "num_orders"]
    )
    metrics = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    pd.testing.assert_frame_equal(
        predictions[keys].sort_values("id").reset_index(drop=True),
        expected[keys].sort_values("id").reset_index(drop=True),
    )
    assert len(predictions) == 32_573
    assert predictions["id"].is_unique
    assert (predictions["predicted_num_orders"] >= 0).all()
    assert predictions["predicted_num_orders"].dtype.kind in "iu"
    assert set(predictions["prediction_method"]) == {metrics["selected_model"]}
    assert predictions["predicted_num_orders"].sum() == metrics["total_predicted_test_orders"]
    public_weekly = pd.read_csv(TABLES_DIR / "future_demand_by_week.csv").set_index("week")
    direct_weekly = predictions.groupby("week")["predicted_num_orders"].agg(
        predicted_orders="sum", forecast_rows="size"
    )
    pd.testing.assert_frame_equal(public_weekly, direct_weekly)

    series_keys = ["center_id", "meal_id", "week"]
    forecast_history = pd.concat(
        [
            first_history.loc[first_history["week"].eq(145), series_keys + ["num_orders"]],
            predictions[series_keys + ["predicted_num_orders"]].rename(
                columns={"predicted_num_orders": "num_orders"}
            ),
        ],
        ignore_index=True,
    )
    forecast_history["week"] += 1
    checked = predictions.merge(forecast_history, on=series_keys, how="left", validate="one_to_one")
    pd.testing.assert_series_equal(
        checked["lag_1_orders"], checked["num_orders"], check_names=False
    )
    full = pd.concat(
        [
            first_history.assign(is_test=False),
            predictions[series_keys + ["predicted_num_orders"]].rename(
                columns={"predicted_num_orders": "num_orders"}
            ).assign(is_test=True),
        ],
        ignore_index=True,
    ).sort_values(series_keys)
    previous = full.groupby(["center_id", "meal_id"])["num_orders"].shift()
    rolling = (
        previous.groupby([full["center_id"], full["meal_id"]])
        .rolling(4, min_periods=1).mean().droplevel([0, 1])
    )
    full["expected_mean"] = rolling
    checked = predictions.merge(
        full.loc[full["is_test"], series_keys + ["expected_mean"]],
        on=series_keys, how="left", validate="one_to_one",
    )
    pd.testing.assert_series_equal(checked["rolling_mean_4"], checked["expected_mean"], check_names=False)
    if metrics["test_inference_feature_set"] == "extended_temporal":
        orders = full.set_index(series_keys)["num_orders"]
        for lag in (2, 4, 13):
            lagged = predictions[series_keys].assign(week=predictions["week"] - lag)
            expected_lag = orders.reindex(pd.MultiIndex.from_frame(lagged)).reset_index(drop=True)
            pd.testing.assert_series_equal(predictions[f"lag_{lag}_orders"], expected_lag, check_names=False)
        for name, rolling_agg in (("rolling_mean_8", "mean"), ("rolling_std_8", "std")):
            periods = 1 if rolling_agg == "mean" else 2
            window = previous.groupby([full["center_id"], full["meal_id"]]).rolling(8, min_periods=periods)
            full["extended_expected"] = getattr(window, rolling_agg)().droplevel([0, 1])
            aligned = predictions.merge(
                full.loc[full["is_test"], series_keys + ["extended_expected"]],
                on=series_keys, how="left", validate="one_to_one",
            )
            pd.testing.assert_series_equal(aligned[name], aligned["extended_expected"], check_names=False)
        pd.testing.assert_series_equal(
            predictions["recent_growth_orders"],
            predictions["lag_1_orders"] - predictions["lag_2_orders"], check_names=False,
        )


def test_temporal_outputs_reconcile_against_source_and_final_validation() -> None:
    source = pd.read_csv(DATA_DIR / "train.csv", usecols=["week", "num_orders", "center_id", "meal_id"])
    weekly = pd.read_csv(TABLES_DIR / "weekly_temporal_diagnostics.csv").set_index("week")
    observed = source.groupby("week").agg(
        total_orders=("num_orders", "sum"), observed_pairs=("num_orders", "size"),
        active_centers=("center_id", "nunique"), observed_meals=("meal_id", "nunique"),
    )
    pd.testing.assert_frame_equal(weekly[observed.columns], observed)
    relative = pd.read_csv(TABLES_DIR / "relative_52_week_demand.csv")
    assert (relative["week"] - relative["earlier_week"]).eq(52).all()
    assert len(relative) == 93

    model = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    backtests = pd.read_csv(TABLES_DIR / "temporal_feature_backtests.csv")
    assert (backtests["first_forecast_week"] - backtests["training_through_week"]).eq(1).all()
    assert (backtests["last_forecast_week"] - backtests["first_forecast_week"]).eq(9).all()
    assert backtests.loc[backtests["split"].eq("development"), "last_forecast_week"].lt(
        model["validation_week_min"]
    ).all()
    validation = pd.read_csv(TABLES_DIR / "validation_predictions.csv")
    assert len(validation) == backtests.iloc[-1]["rows"]
    assert model["selected_model_recursive_mae"] == pytest.approx(
        (validation["num_orders"] - validation["selected_model_prediction"]).abs().mean()
    )
    assert model["temporal_feature_study"]["holdout_extended_mae"] == pytest.approx(
        (validation["num_orders"] - validation["extended_hist_gradient_boosting_prediction"]).abs().mean()
    )


def test_canonical_metrics_are_consistent() -> None:
    kpis = json.loads((METRICS_DIR / "kpis.json").read_text(encoding="utf-8"))
    report = (REPORTS_DIR / "client_report.md").read_text(encoding="utf-8")
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    total = f"{kpis['total_orders']:,}"
    assert total in report
    assert total in readme
    model = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    for row in model["candidate_results"]:
        assert f"{row['recursive_10_week_mae_all_rows']:.2f}" in report
    assert f"{model['selected_model_recursive_mae']:.2f}" in readme


def test_notebook_has_executed_outputs_and_current_forecast() -> None:
    notebook = nbformat.read(PROJECT_ROOT / "notebooks" / "food_demand_analysis.ipynb", as_version=4)
    model = json.loads((METRICS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    code = [cell for cell in notebook.cells if cell.cell_type == "code"]
    assert all(cell.execution_count for cell in code)
    results = [output for cell in code for output in cell.outputs]
    assert all(output.output_type != "error" for output in results)
    assert any(
        model["selected_model"] in output.get("data", {}).get("text/plain", "")
        for output in results
    )

