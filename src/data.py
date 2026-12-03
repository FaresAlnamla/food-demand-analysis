from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.config import (
    CENTER_COLUMNS,
    DATA_DIR,
    EXPECTED_SOURCE_HASHES,
    MEAL_COLUMNS,
    TEST_COLUMNS,
    TRAIN_COLUMNS,
)


@dataclass(frozen=True)
class DataBundle:
    train: pd.DataFrame
    test: pd.DataFrame
    meals: pd.DataFrame
    centers: pd.DataFrame


def file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def source_manifest(data_dir: Path = DATA_DIR) -> dict[str, dict[str, Any]]:
    manifest: dict[str, dict[str, Any]] = {}
    for filename, expected_hash in EXPECTED_SOURCE_HASHES.items():
        path = data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"Required source file is missing: {path}")
        actual_hash = file_sha256(path)
        manifest[filename] = {
            "path": str(path.relative_to(data_dir.parent.parent)).replace("\\", "/"),
            "bytes": path.stat().st_size,
            "sha256": actual_hash,
            "matches_discovery_hash": actual_hash == expected_hash,
        }
    return manifest


def _require_columns(frame: pd.DataFrame, required: set[str], name: str) -> None:
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{name} is missing required columns: {sorted(missing)}")
    required_frame = frame[sorted(required)]
    null_columns = required_frame.columns[required_frame.isna().any()]
    if len(null_columns):
        raise ValueError(f"{name} contains missing required values in {list(null_columns)}")


OBSERVATION_KEYS = ["week", "center_id", "meal_id"]


def _require_numeric(
    frame: pd.DataFrame, column: str, name: str, *, integral: bool = False
) -> None:
    values = frame[column]
    if (not pd.api.types.is_numeric_dtype(values)
            or pd.api.types.is_bool_dtype(values)
            or not np.isfinite(values).all()):
        raise ValueError(f"{name}: {column} must contain finite numbers")
    if integral and not values.mod(1).eq(0).all():
        raise ValueError(f"{name}: {column} must contain whole numbers")


def _require_target(frame: pd.DataFrame, name: str) -> None:
    """Accept an observed zero; an absent row still denotes unknown coverage."""
    _require_numeric(frame, "num_orders", name, integral=True)
    if frame["num_orders"].lt(0).any():
        raise ValueError(f"{name}: num_orders must be nonnegative")


def _validate_dimensions(meals: pd.DataFrame, centers: pd.DataFrame) -> None:
    for frame, name, key, codes in [
        (meals, "meal_info.csv", "meal_id", []),
        (centers, "fulfilment_center_info.csv", "center_id", ["city_code", "region_code"]),
    ]:
        for column in [key, *codes]:
            _require_numeric(frame, column, name, integral=True)
        if not frame[key].is_unique:
            raise ValueError(f"{name}: {key} must be unique")
    _require_numeric(centers, "op_area", "fulfilment_center_info.csv")
    if centers["op_area"].le(0).any():
        raise ValueError("fulfilment_center_info.csv: op_area must be positive")


def _validate_observations(frame: pd.DataFrame, name: str) -> None:
    if "num_orders" in frame and name == "test.csv":
        raise ValueError("test.csv must not include observed orders")
    if not frame["id"].is_unique or frame.duplicated(OBSERVATION_KEYS).any():
        raise ValueError(f"{name} must have unique IDs and center-meal-week keys")
    for column in ("emailer_for_promotion", "homepage_featured"):
        if not frame[column].isin([0, 1]).all():
            raise ValueError(f"{name}: {column} must contain only 0 or 1")
    for column in ("id", *OBSERVATION_KEYS):
        _require_numeric(frame, column, name, integral=True)
    for column in ("checkout_price", "base_price"):
        _require_numeric(frame, column, name)
    if frame["week"].le(0).any():
        raise ValueError(f"{name}: week must contain positive integers")


def load_raw_data(data_dir: Path = DATA_DIR) -> DataBundle:
    train = pd.read_csv(data_dir / "train.csv")
    test = pd.read_csv(data_dir / "test.csv")
    meals = pd.read_csv(data_dir / "meal_info.csv")
    centers = pd.read_csv(data_dir / "fulfilment_center_info.csv")

    _require_columns(train, TRAIN_COLUMNS, "train.csv")
    _require_columns(test, TEST_COLUMNS, "test.csv")
    _require_columns(meals, MEAL_COLUMNS, "meal_info.csv")
    _require_columns(centers, CENTER_COLUMNS, "fulfilment_center_info.csv")
    _validate_dimensions(meals, centers)
    for name, frame in [("train.csv", train), ("test.csv", test)]:
        _validate_observations(frame, name)
    _require_target(train, "train.csv")
    if int(train["week"].max()) >= int(test["week"].min()):
        raise ValueError("test.csv must begin after the final historical week")
    return DataBundle(train=train, test=test, meals=meals, centers=centers)


def add_derived_columns(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    valid_base = result["base_price"] > 0
    result["discount_percent"] = np.where(
        valid_base,
        (result["base_price"] - result["checkout_price"])
        / result["base_price"]
        * 100.0,
        np.nan,
    )
    result["any_promotion"] = (
        (result["emailer_for_promotion"] == 1)
        | (result["homepage_featured"] == 1)
    ).astype(int)
    result["combined_promotion"] = (
        (result["emailer_for_promotion"] == 1)
        & (result["homepage_featured"] == 1)
    ).astype(int)
    if "num_orders" in result.columns:
        result["estimated_revenue"] = (
            result["checkout_price"] * result["num_orders"]
        )
    return result


def merge_historical(bundle: DataBundle) -> tuple[pd.DataFrame, dict[str, Any]]:
    train = bundle.train
    meals = bundle.meals
    centers = bundle.centers
    before_rows = len(train)
    before_orders = int(train["num_orders"].sum())

    audit: dict[str, Any] = {
        "before": {"rows": before_rows, "total_orders": before_orders},
        "meal_dimension_duplicate_keys": int(meals.duplicated("meal_id").sum()),
        "center_dimension_duplicate_keys": int(centers.duplicated("center_id").sum()),
        "unmatched_meal_rows": int((~train["meal_id"].isin(meals["meal_id"])).sum()),
        "unmatched_center_rows": int(
            (~train["center_id"].isin(centers["center_id"])).sum()
        ),
    }
    if audit["meal_dimension_duplicate_keys"]:
        raise ValueError("meal_info.csv contains duplicate meal_id values")
    if audit["center_dimension_duplicate_keys"]:
        raise ValueError("fulfilment_center_info.csv contains duplicate center_id values")
    if audit["unmatched_meal_rows"] or audit["unmatched_center_rows"]:
        raise ValueError("train.csv contains unmatched dimension keys")

    merged = train.merge(meals, on="meal_id", how="left", validate="many_to_one")
    audit["after_meal_merge"] = {
        "rows": len(merged),
        "total_orders": int(merged["num_orders"].sum()),
    }
    merged = merged.merge(
        centers, on="center_id", how="left", validate="many_to_one"
    )
    audit["after_center_merge"] = {
        "rows": len(merged),
        "total_orders": int(merged["num_orders"].sum()),
    }
    if len(merged) != before_rows or int(merged["num_orders"].sum()) != before_orders:
        raise AssertionError("Historical merge changed row count or total orders")

    merged = add_derived_columns(merged)
    audit["preserved_row_count"] = len(merged) == before_rows
    audit["preserved_total_orders"] = (
        int(merged["num_orders"].sum()) == before_orders
    )
    return merged, audit


def _key_profile(frame: pd.DataFrame) -> dict[str, int]:
    return {
        "rows": len(frame),
        "unique_ids": int(frame["id"].nunique()),
        "duplicate_rows": int(frame.duplicated().sum()),
        "duplicate_ids": int(frame.duplicated("id").sum()),
        "duplicate_observation_keys": int(frame.duplicated(OBSERVATION_KEYS).sum()),
    }


def merge_test(bundle: DataBundle) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Join future predictors and audit every source key through both joins."""
    source = bundle.test
    identity_columns = ["id", *OBSERVATION_KEYS]
    before = _key_profile(source)
    if any(before[key] for key in (
        "duplicate_rows", "duplicate_ids", "duplicate_observation_keys"
    )):
        raise ValueError("test.csv contains duplicate rows, IDs or observation keys")

    audit: dict[str, Any] = {"before": before, "cardinality": "many_to_one"}
    merged = source
    for name, key, dimension in [
        ("meal", "meal_id", bundle.meals),
        ("center", "center_id", bundle.centers),
    ]:
        duplicate_keys = int(dimension.duplicated(key).sum())
        unmatched = int((~source[key].isin(dimension[key])).sum())
        audit[f"{name}_dimension_duplicate_keys"] = duplicate_keys
        audit[f"unmatched_{name}_rows"] = unmatched
        if duplicate_keys or unmatched:
            raise ValueError(
                f"test.csv {name} join: {unmatched} unmatched rows and "
                f"{duplicate_keys} duplicate dimension keys"
            )
        merged = merged.merge(dimension, on=key, how="left", validate="many_to_one")
        if not merged[identity_columns].reset_index(drop=True).equals(
            source[identity_columns].reset_index(drop=True)
        ):
            raise AssertionError(f"Test {name} merge changed source row identities or order")
        audit[f"after_{name}_merge"] = _key_profile(merged)
    audit["preserved_row_count"] = True
    audit["preserved_source_ids_and_observation_keys"] = True
    return add_derived_columns(merged), audit

