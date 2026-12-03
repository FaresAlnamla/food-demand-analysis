import numpy as np
import pandas as pd
import pytest
from scipy.stats import rankdata, wilcoxon

from src.analysis import _bootstrap_paired_means, compute_kpis, compute_promotion_analysis, compute_weekly
from src.config import DATA_DIR, RANDOM_STATE, TABLES_DIR
from src.data import load_raw_data, merge_historical


def test_discount_and_revenue_formulas() -> None:
    merged, _ = merge_historical(load_raw_data())
    sample = merged.iloc[0]
    expected_discount = (
        (sample["base_price"] - sample["checkout_price"])
        / sample["base_price"]
        * 100
    )
    assert np.isclose(sample["discount_percent"], expected_discount)
    assert np.isclose(
        sample["estimated_revenue"],
        sample["checkout_price"] * sample["num_orders"],
    )


def test_kpis_reconcile_to_source() -> None:
    bundle = load_raw_data()
    merged, _ = merge_historical(bundle)
    weekly = compute_weekly(merged)
    kpis = compute_kpis(merged, weekly)
    assert kpis["total_orders"] == int(bundle.train["num_orders"].sum())
    assert np.isclose(
        kpis["average_weekly_demand"],
        bundle.train.groupby("week")["num_orders"].sum().mean(),
    )
    assert np.isclose(
        kpis["total_estimated_revenue"],
        (bundle.train["checkout_price"] * bundle.train["num_orders"]).sum(),
    )


@pytest.fixture(scope="module")
def promotion_results() -> tuple[pd.DataFrame, pd.DataFrame]:
    merged, _ = merge_historical(load_raw_data())
    actual, _ = compute_promotion_analysis(merged)
    columns = [
        "center_id", "meal_id", "num_orders", "emailer_for_promotion", "homepage_featured"
    ]
    source = pd.read_csv(DATA_DIR / "train.csv", usecols=columns)
    return source, actual.set_index("comparison")


@pytest.mark.parametrize(
    ("comparison", "flag", "combined", "sample_sizes"),
    [
        ("Email promotion", "emailer_for_promotion", False, (2830, 338694, 37050)),
        ("Homepage featured", "homepage_featured", False, (2928, 338548, 49855)),
        ("Combined email and homepage", "emailer_for_promotion", True, (2489, 275612, 19231)),
    ],
)
def test_promotion_pair_weighting_and_inference(
    promotion_results: tuple[pd.DataFrame, pd.DataFrame],
    comparison: str, flag: str, combined: bool, sample_sizes: tuple[int, int, int],
) -> None:
    source, actual = promotion_results
    comparable = (
        source.loc[source["emailer_for_promotion"].eq(source["homepage_featured"])]
        if combined
        else source
    )
    paired = comparable.pivot_table(
        index=["center_id", "meal_id"],
        columns=flag,
        values="num_orders",
        aggfunc="mean",
    ).dropna()
    matched_rows = comparable.loc[
        pd.MultiIndex.from_frame(comparable[["center_id", "meal_id"]]).isin(paired.index)
    ]
    row = actual.loc[comparison]
    output = pd.read_csv(TABLES_DIR / "promotion_effectiveness.csv").set_index("comparison")
    pd.testing.assert_series_equal(row, output.loc[comparison], check_exact=False)
    counts = matched_rows[flag].value_counts()
    assert (len(paired), counts[0], counts[1]) == sample_sizes
    assert len(paired) == row["matched_center_meal_groups"]
    assert counts[0] == row["control_observations"]
    assert counts[1] == row["promoted_observations"]
    assert row["control_mean_orders"] == pytest.approx(paired[0].mean())
    assert row["promoted_mean_orders"] == pytest.approx(paired[1].mean())
    assert row["matched_group_mean_difference_orders"] == pytest.approx(
        (paired[1] - paired[0]).mean()
    )
    uplift = (paired[1].mean() / paired[0].mean() - 1) * 100
    assert row["matched_group_mean_uplift_percent"] == pytest.approx(uplift)
    differences = paired[1] - paired[0]
    nonzero = differences[differences.ne(0)]
    signed_ranks = np.sign(nonzero) * rankdata(nonzero.abs())
    assert row["effect_size"] == pytest.approx(signed_ranks.sum() / np.abs(signed_ranks).sum())
    assert row["test_statistic"] == pytest.approx(wilcoxon(differences).statistic)
    assert row["bootstrap_95_ci_low_uplift_percent"] < uplift < row["bootstrap_95_ci_high_uplift_percent"]
    assert row["center_bootstrap_95_ci_low_uplift_percent"] < uplift < row["center_bootstrap_95_ci_high_uplift_percent"]


def test_paired_bootstrap_resamples_conditions_together() -> None:
    control = np.array([10, 20, 30])
    _, _, low, high = _bootstrap_paired_means(control, control * 2)
    assert low == pytest.approx(100)
    assert high == pytest.approx(100)


def test_center_bootstrap_reconstructs_unequal_pair_counts() -> None:
    centers = [
        np.array([[10, 20], [10, 21], [20, 25]], dtype=float),
        np.array([[40, 48]], dtype=float),
        np.array([[20, 70], [50, 72]], dtype=float),
    ]
    iterations = 500
    sums = np.array([center.sum(axis=0) for center in centers])
    sizes = np.array([len(center) for center in centers])
    observed = _bootstrap_paired_means(sums[:, 0], sums[:, 1], sizes, iterations)
    rng = np.random.default_rng(RANDOM_STATE)
    selections = rng.integers(0, len(centers), (iterations, len(centers)))
    draws = np.array([
        np.concatenate([centers[index] for index in sample]).mean(axis=0)
        for sample in selections
    ])
    np.testing.assert_allclose(
        observed,
        [
            *np.quantile(draws[:, 1] - draws[:, 0], [0.025, 0.975]),
            *np.quantile((draws[:, 1] / draws[:, 0] - 1) * 100, [0.025, 0.975]),
        ],
    )

