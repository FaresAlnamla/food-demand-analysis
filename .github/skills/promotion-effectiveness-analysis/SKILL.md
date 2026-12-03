---
name: promotion-effectiveness-analysis
description: Evaluate email and homepage meal promotions in observational weekly demand data using within-center-meal comparisons, uncertainty, and non-causal reporting. Use for promotion uplift, campaign comparison, or promotion significance questions in this project.
---

# Promotion Effectiveness Analysis

Use this skill when a request asks whether `emailer_for_promotion` or `homepage_featured` is associated with `num_orders`, how large the difference is, or whether the difference is statistically significant. Do not invoke it for generic plotting, forecasting, or unrelated marketing copy.

## Required inputs

- Historical rows containing `week`, `center_id`, `meal_id`, `num_orders`, both promotion indicators, `base_price`, and `checkout_price`.
- A clear definition of the comparison: email, homepage, both promotions together, or any promotion.

## Method

1. Validate binary promotion values, finite nonnegative whole order counts, and the center-meal-week key.
2. Calculate discount percentage only when `base_price > 0`.
3. Retain center-meal groups that contain observations in both comparison conditions.
4. Aggregate to one promoted and one comparison mean per center-meal pair. Weight pairs equally for the headline means, differences and percentage uplift. Label row-weighted diagnostics separately.
5. Report observation and pair counts, central tendency and absolute and relative differences. Compare both channels together against neither. For single-channel comparisons, state that the other channel can still be active.
6. Inspect paired differences. Report the Wilcoxon signed-rank statistic and matched rank-biserial effect size for this project, with limitations for asymmetric differences and groups that share centers, meals or weeks.
7. Jointly resample matched pairs for intervals on the mean difference and uplift. For the whole-center sensitivity check, resample centers uniformly with replacement, retain every matched pair in a sampled center, and divide pooled condition sums by the pooled pair count.
8. Compare discount levels and observed week coverage. Treat both discounts and week coverage as potential confounders and explain the limits of the comparison.

## Validation checks

- The join and filtering steps must not silently duplicate observations.
- Every analyzed group must contain both conditions.
- Sample sizes in tables must match the filtered data.
- Confidence intervals must resample groups, not individual repeated rows.
- A small p-value must not be reported without effect size and practical magnitude.
- Use “associated with” or “observed alongside”; do not claim the promotion caused demand.

## Expected outputs

- One row per promotion comparison with sample sizes, mean/median demand, absolute difference, percentage uplift, test, p-value, effect size, and confidence interval.
- Diagnostics for condition-specific discount and week coverage.
- A box plot or equivalent distribution view using the verified comparison sample.
- A short limitation statement covering targeting, pricing, time, and unobserved confounding.

## Example invocation

“Use the promotion effectiveness skill to compare email, homepage, and combined promotions within the same center-meal groups and report uncertainty.”

