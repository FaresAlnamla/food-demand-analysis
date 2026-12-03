from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"
REPORTS_DIR = PROJECT_ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
TABLES_DIR = REPORTS_DIR / "tables"
METRICS_DIR = REPORTS_DIR / "metrics"
DOCS_DIR = PROJECT_ROOT / "docs"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

RANDOM_STATE = 42

EXPECTED_SOURCE_HASHES = {
    "train.csv": "4340f583f1ec96d823ab1309066cfd122c631332105532c5c6fa24a899777e3f",
    "test.csv": "20feddbd9c7821e5388270b600efc329035f2d63f6c2e03a52330d8d3f17f458",
    "meal_info.csv": "9d8045af391c492f531c928d7f3d58581c80d0594776d1f4e53c8b29bbff8f75",
    "fulfilment_center_info.csv": "c874f74fa392b2c4dd24a167f32a5bee68a444b8bf151acf295cd5d66aa0517f",
}

TRAIN_COLUMNS = {
    "id",
    "week",
    "week_start",
    "week_end",
    "center_id",
    "meal_id",
    "checkout_price",
    "base_price",
    "emailer_for_promotion",
    "homepage_featured",
    "num_orders",
}
TEST_COLUMNS = TRAIN_COLUMNS - {"num_orders"}
MEAL_COLUMNS = {"meal_id", "category", "cuisine"}
CENTER_COLUMNS = {"center_id", "city_code", "region_code", "center_type", "op_area"}


def ensure_output_directories() -> None:
    for directory in (
        REPORTS_DIR,
        FIGURES_DIR,
        TABLES_DIR,
        METRICS_DIR,
        DOCS_DIR,
        NOTEBOOKS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)

