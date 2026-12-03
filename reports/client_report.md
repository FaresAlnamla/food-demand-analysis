# Food Demand Intelligence

Client report for a meal-delivery network

## Executive summary

1. 22 of 51 meals generated 81.2% of all historical orders, concentrating purchasing risk in a minority of the menu.
2. The network recorded 119,557,485 orders and averaged 824,534 orders per week across 145 weeks.
3. Combined email and homepage had 228.0% higher paired group-mean demand, but the observational data cannot establish causation.
4. Discount and demand had a Spearman rank correlation of 0.122; promotion overlap and campaign targeting remain important confounders.
5. HistGradientBoosting had the lowest recursive validation MAE at 68.1, compared with 110.0 for the previous-week baseline, evaluated on all 32,821 rows in a 10-week recursive holdout.

## Business problem

The client buys perishable ingredients each week before actual orders arrive. Food Demand Intelligence is a reproducible analytical prototype for that decision. Purchasing can review forecast errors and prioritize ingredients for high-volume meals. Inventory planners and operations managers can investigate unusual weeks by coverage and center type. Marketing can use the matched comparisons to choose a campaign to test. Analysts and management can trace each metric to a table and rerun the analysis. A live planning interface and operational integration would require a separate pilot.

## Data description and preparation

The historical dataset contains 456,548 unique center-meal-week observations for 77 centers, 51 meals, and weeks 1–145. Meal and center attributes were joined with many-to-one validation. Both row count and the 119,557,485-order total remained unchanged after each join.

The raw files contain no missing values, exact duplicate rows, or duplicate center-meal-week keys. Some checkout prices exceed the base price. Those rows appear in the negative discount band, where readers can see their results separately. Large order observations were retained because the data supports treating them as plausible business activity. A missing center-meal week means demand was unobserved. [Cleaning decisions](../docs/cleaning_decisions.md) · [Arabic technical guide](../docs/project_structure_ar.md)

## Key performance indicators

| KPI | Verified value |
|---|---:|
| Total orders | 119,557,485 |
| Average weekly demand | 824,534.4 |
| Total estimated revenue | 31,922,771,040.11 |
| Average discount | 5.72% |
| Observations with email or homepage promotion | 14.82% |

Revenue is an estimated gross sales value from checkout price multiplied by orders. Currency, costs, refunds, taxes and profit are unavailable. [KPI calculations](metrics/kpis.json) · [Join checks](metrics/merge_audit.json)

## 1. Weekly demand

Weekly demand averaged 824,534 orders. Week 48 was highest at 1,303,457 orders. Week 62 was lowest at 380,065. The largest increase occurred in week 63 (113.7%), and the largest decline occurred in week 62 (-55.8%). The [weekly demand table](tables/weekly_demand.csv) also shows how many observations each week contains.

![Weekly demand](figures/01_weekly_demand.png)

The sharp week-to-week movements matter for a company that buys perishable ingredients. Review the weekly outlook before placing orders and use the coverage column to check whether fewer combinations were observed. The data does not identify the cause of an individual spike.

### Demand movement and coverage

The 4-, 8- and 13-week averages use complete trailing spans of observed weekly totals, including the displayed week. The fitted line was slightly upward (+324 orders per week), but the last 13 weeks averaged 772,926 orders, 3.6% below the first 13. Relative weekly variability fell from 18.7% to 10.0% across those windows. The fitted direction is an overall summary of an uneven series.

Across the historical weeks, observed center–meal combinations ranged from 2,786 to 3,359, with 76–77 observed centers and 45–51 meals. Orders rose 113.7% in the week 63 rebound. They also rose 107.9% for the same center–meal pairs, while promotion exposure moved from 12.6% to 19.7% and median checkout price moved from 291.06 to 291.00. This offers leads for operational review. Availability, targeting and other coincident changes remain unmeasured or uncontrolled.

![Weekly demand with trailing averages and changes](figures/09_weekly_demand_rolling.png)

Across weeks, aggregate order changes moved with changes in observed combinations (Spearman 0.44) and promotion exposure (0.44). Coverage and demand are partly linked by construction. Read the [weekly diagnostics](tables/weekly_temporal_diagnostics.csv) before adjusting orders.

### Recurrence and comparisons over 52 weeks

Autocorrelation measures how similar a demand series is to earlier values of itself. After removing the linear trend, it was 0.26 at one week and 0.11 at 52 weeks. A frequency screen found a short exploratory peak near 3.8 weeks, while the strongest peak changed between halves of the series. With 2 complete 52-week blocks, the evidence is insufficient for a stable seasonal purchasing rule. The date-like fields follow the sequential numbering, and the assignment supplies no verified real calendar mapping.

![Autocorrelation with and without the fitted linear trend](figures/10_weekly_autocorrelation.png)

Across 93 relative comparisons, median demand change was +6.6% across all rows and +0.5% for pairs seen in both weeks. Use the matched series when checking whether a change is driven by the same items at the same centers. Promotions and mix can still differ within matched pairs.

![Relative demand growth for all and comparable center–meal pairs](figures/11_relative_52_week_demand.png)

Segment movement differed from the network average. For example, Beverages changed -12.6% in weekly observed volume between the first and last 13 weeks, while Type B centers changed +4.0%. [Segment changes](tables/temporal_segment_changes.csv) show total movement and orders per observation for categories, center types, promotion exposure and selected meals.

## 2. Meal, category, and cuisine performance

Meal 2290 leads with 9,770,303 orders, while meal 2104 has 159,957. Beverages is the largest category with 40,480,525 orders (33.9% of demand); Biryani is lowest at 631,848. Italian leads cuisines with 44,172,832 orders (36.9%). The Pareto crossing includes 22 meals with 81.2% of demand and 5 categories with 81.4%. Meal 2290 has the highest estimated revenue (2,445,550,434.87), and Beverages leads categories by estimated revenue (7,347,303,891.23).

![Category performance](figures/02_category_performance.png)

![Meal Pareto analysis](figures/03_meal_pareto.png)

[Meal results](tables/meal_performance.csv) · [Category results](tables/category_performance.csv) · [Cuisine results](tables/cuisine_performance.csv)

Prioritize the meals responsible for most orders when staff time for forecast review is limited. Use estimated sales value alongside order volume when discussing assortment, and collect costs before making margin decisions.

## 3. Fulfilment center performance

Center 13 has the highest total demand at 4,296,545 orders. After normalizing by observed weeks, center 13 leads at 29,631 orders per week. TYPE_A leads center types by total volume, while TYPE_B leads at 13,983 mean orders per center-week. Total performance and normalized performance answer different questions and should not be interchanged. Operational area and average weekly center demand have a Spearman correlation of 0.684 (p=7.25e-12, n=77); this is an association, not evidence that a larger area causes demand.

![Center performance](figures/04_center_performance.png)

![Center type normalized performance](figures/08_center_type_normalized.png)

The type comparison averages each center's own weekly average, giving each center equal weight. [Center results](tables/center_performance.csv) · [Center type results](tables/center_type_performance.csv)

Use total orders to allocate support where the network handles the most work. Use weekly orders per center to identify peers for operational benchmarking.

## 4. Promotional effectiveness

| Promotion | Matched pairs | Mean orders without / with | Difference in orders | Percent higher | 95% interval |
|---|---:|---:|---:|---:|---:|
| Email promotion | 2,830 | 237.5 / 629.3 | 391.9 | 165.0% | [158.0%, 172.6%] |
| Homepage featured | 2,928 | 233.6 / 590.0 | 356.4 | 152.5% | [146.2%, 159.4%] |
| Combined email and homepage | 2,489 | 234.7 / 769.8 | 535.1 | 228.0% | [218.8%, 237.4%] |

Each center-meal pair receives equal weight. Email and homepage comparisons can include the other channel. The combined comparison uses both channels versus neither. The [promotion results](tables/promotion_effectiveness.csv) include observation counts, medians, discount differences and effect sizes. For the combined comparison, the paired rank effect was 0.998 and the Wilcoxon p-value was below numerical precision. Shared centers, meals and campaign weeks limit how confidently these tests can generalize.

Resampling whole centers gave a sensitivity interval of 215.9% to 241.4% for the combined comparison. Pricing, campaign targeting and week-to-week changes may explain part of the observed differences. A controlled pilot is needed to estimate incremental orders.

![Email promotion demand comparison](figures/05_promotion_comparison.png)

## 5. Discount and demand

Discount and demand had a weak positive rank correlation (Spearman 0.122 across 456,548 rows). Pearson correlation was 0.205. These are descriptive measures because the same centers and meals recur across weeks. Discounts often coincide with promotion. The [discount results](metrics/discount_correlation.json) and [comparison by discount band](tables/discount_promotion_interaction.csv) show the pattern without isolating a price effect.

| Discount band | Mean orders without promotion | Mean orders with promotion |
|---|---:|---:|
| Below 0% | 206.4 | 504.3 |
| 0% | 205.7 | 286.2 |
| 0-5% | 205.4 | 449.5 |
| 5-10% | 168.1 | 460.9 |
| 10-20% | 263.5 | 533.0 |
| Above 20% | 211.0 | 625.9 |

The interaction table is descriptive. Within every discount band, promoted and non-promoted rows can still differ in meal, center, week, and campaign targeting.

![Discount versus demand](figures/06_discount_vs_demand.png)

If the company wants to set a discount policy, test different discount levels within comparable groups while holding promotion exposure steady.

## 6. Demand variability and inventory implications

14 meals are at or above the menu median for both total demand and relative variability. Meal 2290 ranks first on this combined screen. It had 9,770,303 orders, averaged 67,381.4 weekly and had a coefficient of variation of 0.900 across 145 observed weeks. The [meal variability table](tables/meal_variability.csv) shows coverage for every meal.

This screen can guide forecast monitoring and ingredient review. It does not measure actual safety stock, waste, shortages, lead times, or service levels, so it cannot determine a reorder quantity on its own.

![Demand variability](figures/07_demand_variability.png)

## Forecasting bonus

The final 10 historical weeks (136-145) form the validation period; weeks 1-135 form training. The primary evaluation recursively feeds each method's predictions into the next validation week, matching the 10-week `test.csv` inference process. Every method is scored on the same 32,821 rows; the previous-week baseline uses a four-observation rolling fallback when an exact prior week is absent. A separate one-week-ahead diagnostic uses observed prior validation demand and is not used for model selection.

| Method | One-week-ahead MAE | Recursive 10-week MAE |
|---|---:|---:|
| Previous-week baseline | 79.11 | 110.02 |
| Historical rolling-average baseline | 81.68 | 110.02 |
| Linear Regression | 84.12 | 116.23 |
| Random Forest | 65.26 | 83.32 |
| HistGradientBoosting | 61.32 | 70.38 |
| HistGradientBoosting with additional temporal features | Not evaluated | 68.08 |

The original HistGradientBoosting model already used the week number, a one-week lag and trailing four-observation mean and variability. One candidate added exact lags of 2, 4 and 13 weeks, trailing eight-observation mean and variability, and a recent change measure. It beat the original at 3 of 3 earlier ten-week origins. Pooled development MAE was 83.86, compared with 85.55 for the original. The fixed candidate scored 68.08 on the final holdout, compared with 70.38 for the original. The selected feature set is recorded in the metrics. [Backtests](tables/temporal_feature_backtests.csv)

HistGradientBoosting had the lowest recursive validation MAE at 68.1, compared with 110.0 for the previous-week baseline. MAE measures how many orders a prediction was off by on average, regardless of the direction of the error. The selected method generated 32,573 forecasts for weeks 146–155. Results assume the menu, prices and promotion plans in the supplied future inputs are available at forecast time. [Forecast comparison](metrics/model_metrics.json) · [Weekly forecast error](tables/forecast_mae_by_week.csv) · [Weekly forecast totals](tables/future_demand_by_week.csv)

Forecasts can support purchasing by providing a center-meal order estimate before weekly ingredient decisions. Planners should combine the forecast with recipes, lead time, service-level targets, current stock, waste, and supplier constraints before calculating purchase quantities.

## Recommendations

1. **Purchasing. Pilot a weekly forecast review for the priority menu.** Start with the 22 meals that generate 81.2% of orders. Use the forecast and recipes to review ingredient purchases. Expected benefit is earlier review of high-volume exceptions. Track MAE on these meals and the share of flagged exceptions investigated.
2. **Marketing. Run a controlled campaign pilot.** Combined promotion had a 228.0% higher paired mean. Randomize comparable groups to estimate the additional orders. Expected benefit is better evidence for campaign spending. Track incremental orders and confidence intervals, with gross margin when costs become available.
3. **Inventory planning. Review the volatility watchlist.** Start with the 14 flagged meals including meal 2290 (CV 0.900). Expected benefit is earlier investigation of demand swings. Track forecast MAE and begin collecting stockout and waste rates.
4. **Operations. Review week and center coverage alongside volumes.** The week 63 rebound persisted in comparable pairs. Benchmark center 13 and peers by observed center-week. Expected benefit is separating coverage changes from potential demand risks. Track matched-pair coverage and weekly orders per center.

## Limitations

- The rubric states that real calendar dates are unavailable, so week numbers are used even though date-like fields exist.
- City and region codes are anonymized; market names and local events cannot be interpreted.
- The dataset records orders, prices, and promotion flags but not inventory, waste, stockouts, customers, costs, margins, capacity, recipes, or service levels.
- Missing center-meal weeks are unobserved rather than confirmed zero-demand periods.
- Promotion and discount results are observational; correlation and statistical significance do not establish causation.
- Forecast feature selection used three historical origins followed by one ten-week holdout. The folds are from the same network and no future actuals were available. The MAE gain measures forecast error. Operational savings and service improvements require a pilot with inventory and cost records.

## AI-assisted development disclosure

Codex assisted with code, tests, statistical review and drafting. The figures come from executed code and generated outputs. The student’s VS Code Copilot checks are recorded separately in [the manual test log](../docs/copilot_manual_test.md).
