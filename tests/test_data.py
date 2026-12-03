from dataclasses import replace
import json

import numpy as np
import pandas as pd
import pytest

from src.config import EXPECTED_SOURCE_HASHES, METRICS_DIR
from src.data import (
    DataBundle, _require_target, _validate_dimensions, load_raw_data,
    merge_historical, merge_test, source_manifest,
)


def test_source_hashes_match_discovery() -> None:
    manifest = source_manifest()
    assert set(manifest) == set(EXPECTED_SOURCE_HASHES)
    assert all(item["matches_discovery_hash"] for item in manifest.values())


def test_source_schemas_and_keys() -> None:
    bundle = load_raw_data()
    assert len(bundle.train) == 456_548
    assert len(bundle.test) == 32_573
    assert bundle.train["id"].is_unique
    assert bundle.test["id"].is_unique
    assert not bundle.train.duplicated(["week", "center_id", "meal_id"]).any()
    assert bundle.meals["meal_id"].is_unique
    assert bundle.centers["center_id"].is_unique
    assert not bundle.train.isna().any().any()


def test_merge_preserves_rows_and_orders() -> None:
    bundle = load_raw_data()
    merged, audit = merge_historical(bundle)
    assert len(merged) == len(bundle.train)
    assert merged["num_orders"].sum() == bundle.train["num_orders"].sum()
    assert audit["preserved_row_count"]
    assert audit["preserved_total_orders"]
    assert audit["unmatched_meal_rows"] == 0
    assert audit["unmatched_center_rows"] == 0


@pytest.mark.parametrize("bad_count", [-1, 1.5, np.inf, np.nan, "2", True])
def test_order_target_rejects_invalid_counts(bad_count: object) -> None:
    with pytest.raises(ValueError, match="num_orders"):
        _require_target(pd.DataFrame({"num_orders": [bad_count]}), "train.csv")


def test_order_target_accepts_an_explicit_zero() -> None:
    _require_target(pd.DataFrame({"num_orders": [0, 2, 5]}), "train.csv")


@pytest.fixture(scope="module")
def sample_bundle() -> DataBundle:
    return load_raw_data()


@pytest.mark.parametrize(
    ("table", "column", "value"),
    [
        ("meals", "meal_id", 1.5),
        ("centers", "center_id", np.inf),
        ("centers", "city_code", 1.5),
        ("centers", "region_code", "xyz"),
        ("centers", "op_area", 0),
        ("centers", "op_area", np.inf),
    ],
)
def test_dimension_numeric_contract(
    sample_bundle: DataBundle, table: str, column: str, value: object
) -> None:
    frame = getattr(sample_bundle, table)
    changed = replace(sample_bundle, **{table: frame.assign(**{column: value})})
    with pytest.raises(ValueError, match=column):
        _validate_dimensions(changed.meals, changed.centers)


def test_test_merge_audits_and_preserves_every_key(sample_bundle: DataBundle) -> None:
    merged, audit = merge_test(sample_bundle)
    keys = ["id", "week", "center_id", "meal_id"]
    pd.testing.assert_frame_equal(merged[keys], sample_bundle.test[keys])
    assert audit["cardinality"] == "many_to_one"
    assert audit["preserved_source_ids_and_observation_keys"]
    for stage in ("before", "after_meal_merge", "after_center_merge"):
        assert audit[stage] == {
            "rows": 32573, "unique_ids": 32573, "duplicate_rows": 0,
            "duplicate_ids": 0, "duplicate_observation_keys": 0,
        }
    assert audit["unmatched_meal_rows"] == audit["unmatched_center_rows"] == 0
    assert audit["meal_dimension_duplicate_keys"] == audit["center_dimension_duplicate_keys"] == 0
    assert audit == json.loads((METRICS_DIR / "test_merge_audit.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("key", "name"), [("meal_id", "meal"), ("center_id", "center")])
def test_test_merge_rejects_unknown_keys(sample_bundle: DataBundle, key: str, name: str) -> None:
    changed = replace(sample_bundle, test=sample_bundle.test.iloc[:1].assign(**{key: -1}))
    with pytest.raises(ValueError, match=f"{name} join: 1 unmatched rows"):
        merge_test(changed)


def test_test_merge_rejects_duplicates(sample_bundle: DataBundle) -> None:
    test = sample_bundle.test.iloc[:1]
    with pytest.raises(ValueError, match="duplicate rows"):
        merge_test(replace(sample_bundle, test=pd.concat([test, test.assign(id=-1)])))
    meals = pd.concat([sample_bundle.meals, sample_bundle.meals.iloc[:1]])
    with pytest.raises(ValueError, match="1 duplicate dimension keys"):
        merge_test(replace(sample_bundle, test=test, meals=meals))

