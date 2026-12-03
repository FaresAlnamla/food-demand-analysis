from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from src.config import FIGURES_DIR, RANDOM_STATE


COLORS = {
    "navy": "#17324D",
    "blue": "#2F6B8A",
    "teal": "#2A9D8F",
    "gold": "#E9C46A",
    "orange": "#F4A261",
    "red": "#E76F51",
    "gray": "#69747C",
}


def _setup_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "figure.dpi": 120,
            "savefig.dpi": 180,
            "axes.titleweight": "bold",
            "axes.titlesize": 14,
            "axes.labelsize": 11,
            "font.family": "DejaVu Sans",
        }
    )


def _save(fig: plt.Figure, filename: str, output_dir: Path) -> None:
    fig.tight_layout()
    fig.savefig(output_dir / filename, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def create_figures(
    merged: pd.DataFrame,
    weekly: pd.DataFrame,
    meals: pd.DataFrame,
    categories: pd.DataFrame,
    centers: pd.DataFrame,
    center_types: pd.DataFrame,
    promotion: pd.DataFrame,
    promotion_matched: pd.DataFrame,
    discount_correlation: dict[str, float],
    variability: pd.DataFrame,
    output_dir: Path = FIGURES_DIR,
) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    _setup_style()
    generated: list[str] = []

    highest = weekly.loc[weekly["total_orders"].idxmax()]
    lowest = weekly.loc[weekly["total_orders"].idxmin()]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    ax.plot(weekly["week"], weekly["total_orders"], color=COLORS["blue"], linewidth=2)
    ax.scatter([highest["week"]], [highest["total_orders"]], color=COLORS["teal"], s=55, zorder=3)
    ax.scatter([lowest["week"]], [lowest["total_orders"]], color=COLORS["red"], s=55, zorder=3)
    ax.set_title(
        f"Weekly demand ranged from {int(lowest['total_orders']):,} to {int(highest['total_orders']):,} orders"
    )
    ax.set_xlabel("Week number")
    ax.set_ylabel("Total orders")
    ax.ticklabel_format(style="plain", axis="y")
    _save(fig, "01_weekly_demand.png", output_dir)
    generated.append("01_weekly_demand.png")

    category_plot = categories.sort_values("total_orders", ascending=True)
    top = categories.sort_values("total_orders", ascending=False).iloc[0]
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(category_plot["category"], category_plot["total_orders"], color=COLORS["teal"])
    ax.set_title(
        f"{top['category']} leads categories with {top['demand_share'] * 100:.1f}% of demand"
    )
    ax.set_xlabel("Total orders")
    ax.set_ylabel("")
    ax.ticklabel_format(style="plain", axis="x")
    _save(fig, "02_category_performance.png", output_dir)
    generated.append("02_category_performance.png")

    pareto_count = int(meals["in_pareto_80"].sum())
    achieved = meals.loc[meals["in_pareto_80"], "total_orders"].sum() / meals["total_orders"].sum() * 100
    fig, ax1 = plt.subplots(figsize=(11, 6))
    ranks = np.arange(1, len(meals) + 1)
    ax1.bar(ranks, meals["total_orders"], color=COLORS["blue"], alpha=0.8)
    ax1.set_xlabel("Meals ranked by total orders")
    ax1.set_ylabel("Total orders", color=COLORS["blue"])
    ax1.ticklabel_format(style="plain", axis="y")
    ax2 = ax1.twinx()
    ax2.plot(ranks, meals["cumulative_demand_share"] * 100, color=COLORS["orange"], linewidth=2.5)
    ax2.axhline(80, color=COLORS["gray"], linestyle="--", linewidth=1.4)
    ax2.axvline(pareto_count, color=COLORS["gray"], linestyle=":", linewidth=1.4)
    ax2.set_ylabel("Cumulative demand share (%)", color=COLORS["orange"])
    ax2.set_ylim(0, 105)
    ax1.set_title(f"{pareto_count} meals account for {achieved:.1f}% of demand")
    _save(fig, "03_meal_pareto.png", output_dir)
    generated.append("03_meal_pareto.png")

    center_plot = centers.sort_values("average_weekly_orders", ascending=False).head(15).sort_values("average_weekly_orders")
    leader = center_plot.iloc[-1]
    fig, ax = plt.subplots(figsize=(10, 7))
    ax.barh(center_plot["center_id"].astype(str), center_plot["average_weekly_orders"], color=COLORS["gold"])
    ax.set_title(
        f"Center {int(leader['center_id'])} has the highest normalized weekly demand"
    )
    ax.set_xlabel("Average orders per observed week")
    ax.set_ylabel("Center ID")
    ax.ticklabel_format(style="plain", axis="x")
    _save(fig, "04_center_performance.png", output_dir)
    generated.append("04_center_performance.png")

    email_result = promotion.loc[promotion["comparison"] == "Email promotion"].iloc[0]
    email_rows = promotion_matched.loc[
        promotion_matched["comparison"] == "Email promotion"
    ].groupby(["center_id", "meal_id", "comparison_flag"], as_index=False)[
        "num_orders"
    ].mean()
    email_rows["Promotion status"] = email_rows["comparison_flag"].map(
        {0: "No email", 1: "Email promotion"}
    )
    fig, ax = plt.subplots(figsize=(8.5, 6))
    sns.boxplot(
        data=email_rows,
        x="Promotion status",
        y="num_orders",
        order=["No email", "Email promotion"],
        showfliers=False,
        color=COLORS["teal"],
        ax=ax,
    )
    ax.set_title(
        "Matched center-meal means are "
        f"{email_result['matched_group_mean_uplift_percent']:.1f}% higher with email"
    )
    ax.set_xlabel("")
    ax.set_ylabel("Mean weekly orders within each center-meal pair")
    _save(fig, "05_promotion_comparison.png", output_dir)
    generated.append("05_promotion_comparison.png")

    scatter = merged.dropna(subset=["discount_percent", "num_orders"]).sample(
        n=min(30000, len(merged)), random_state=RANDOM_STATE
    )
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(
        scatter["discount_percent"],
        scatter["num_orders"],
        s=9,
        alpha=0.18,
        color=COLORS["blue"],
        edgecolors="none",
    )
    ax.set_title(
        f"Discount and demand have a positive but non-causal rank association (ρ={discount_correlation['spearman_rho']:.2f})"
    )
    ax.set_xlabel("Discount (%)")
    ax.set_ylabel("Orders")
    _save(fig, "06_discount_vs_demand.png", output_dir)
    generated.append("06_discount_vs_demand.png")

    fig, ax = plt.subplots(figsize=(10, 7))
    palette = {
        "High volume / high variability": COLORS["red"],
        "High volume / lower variability": COLORS["teal"],
        "Lower volume / high variability": COLORS["orange"],
        "Lower volume / lower variability": COLORS["gray"],
    }
    for segment, group in variability.groupby("planning_segment"):
        ax.scatter(
            group["total_demand"],
            group["coefficient_of_variation"],
            label=segment,
            color=palette[segment],
            s=48,
            alpha=0.85,
        )
    candidates = variability.loc[
        variability["planning_segment"] == "High volume / high variability"
    ].nlargest(5, "planning_priority_score")
    for row in candidates.itertuples():
        ax.annotate(
            str(row.meal_id),
            (row.total_demand, row.coefficient_of_variation),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=8,
        )
    ax.set_title(
        f"{len(variability.loc[variability['planning_segment'] == 'High volume / high variability'])} meals combine above-median demand and variability"
    )
    ax.set_xlabel("Total historical demand")
    ax.set_ylabel("Coefficient of variation")
    ax.ticklabel_format(style="plain", axis="x")
    ax.legend(frameon=False, fontsize=8)
    _save(fig, "07_demand_variability.png", output_dir)
    generated.append("07_demand_variability.png")

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    type_plot = center_types.sort_values("mean_center_weekly_orders", ascending=False)
    ax.bar(type_plot["center_type"], type_plot["mean_center_weekly_orders"], color=COLORS["orange"])
    ax.set_title(
        f"{type_plot.iloc[0]['center_type']} leads normalized demand per center-week"
    )
    ax.set_xlabel("Center type")
    ax.set_ylabel("Mean center weekly orders")
    _save(fig, "08_center_type_normalized.png", output_dir)
    generated.append("08_center_type_normalized.png")

    return generated


def create_temporal_figures(
    weekly: pd.DataFrame,
    acf: pd.DataFrame,
    relative: pd.DataFrame,
    output_dir: Path = FIGURES_DIR,
) -> list[str]:
    """Plot the weekly trajectory, repeat-pattern diagnostic and comparable growth."""
    output_dir.mkdir(parents=True, exist_ok=True)
    _setup_style()
    names = [
        "09_weekly_demand_rolling.png",
        "10_weekly_autocorrelation.png",
        "11_relative_52_week_demand.png",
    ]
    fig, (ax, change) = plt.subplots(
        2, 1, figsize=(11, 7), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    ax.plot(weekly["week"], weekly["total_orders"] / 1e6, color="#B6C3CA", label="Observed")
    ax.plot(weekly["week"], weekly["rolling_mean_4w"] / 1e6, color=COLORS["blue"], label="4-week mean")
    ax.plot(weekly["week"], weekly["rolling_mean_13w"] / 1e6, color=COLORS["teal"], label="13-week mean")
    ax.set(title="Weekly demand and trailing averages", ylabel="Orders (millions)")
    ax.legend(frameon=False, ncol=3)
    change.bar(weekly["week"], weekly["wow_change_orders"] / 1e3, color="#B6C3CA", width=0.8)
    flagged = weekly.loc[weekly["unusual_wow_change"]]
    change.bar(flagged["week"], flagged["wow_change_orders"] / 1e3, color=COLORS["blue"], width=0.8)
    change.axhline(0, color=COLORS["gray"], lw=0.8)
    change.set(xlabel="Week number", ylabel="Weekly change (thousands)")
    _save(fig, names[0], output_dir)

    fig, ax = plt.subplots(figsize=(9, 4.8))
    x = np.arange(len(acf))
    ax.bar(x - 0.18, acf["raw_acf"], 0.36, label="Observed totals", color="#B6C3CA")
    ax.bar(x + 0.18, acf["detrended_acf"], 0.36, label="After removing linear trend", color=COLORS["teal"])
    ax.axhline(0, color=COLORS["navy"], linewidth=0.8)
    ax.set(xticks=x, xticklabels=acf["lag_weeks"], xlabel="Lag (weeks)",
           ylabel="Autocorrelation", title="Dependence at selected weekly lags")
    ax.set_ylim(-0.5, 0.5)
    ax.legend(frameon=False)
    _save(fig, names[1], output_dir)

    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.plot(relative["week"], relative["all_pair_change_percent"], label="All observed rows",
            color="#8A9BA8", alpha=0.8)
    ax.plot(relative["week"], relative["matched_pair_change_percent"], label="Same center–meal pairs",
            color=COLORS["teal"])
    ax.axhline(0, color=COLORS["gray"], linewidth=0.8)
    ax.set(title="Change in observed demand over a 52-week gap",
           xlabel="Later week number", ylabel="Change from 52 weeks earlier (%)")
    ax.legend(frameon=False)
    _save(fig, names[2], output_dir)
    return names

