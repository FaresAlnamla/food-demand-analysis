# KPI Dictionary

| KPI | Formula and aggregation | Interpretation | Limitation |
|---|---|---|---|
| Total orders | Sum of `num_orders` over historical rows | Network demand volume in the supplied history | Counts orders, not units, customers, or fulfilled inventory |
| Average weekly demand | Mean of weekly total `num_orders` over weeks 1–145 | Typical network demand per observed week | Week numbers are used because the rubric says real dates are unavailable |
| Total estimated revenue | Sum of `checkout_price * num_orders` | Gross sales-value estimate at listed checkout price | Currency, refunds, tax, fees, costs, and profit are unavailable |
| Average discount percentage | Observation-weighted mean of `(base_price - checkout_price) / base_price * 100` for positive base price | Typical relative price difference in an observed row | Negative values exist when checkout price exceeds base price; not order-weighted |
| Observations with promotion | Mean of the indicator that email or homepage promotion equals 1, multiplied by 100 | Share of center-meal-week rows carrying at least one promotion | Not the share of customers exposed or orders promoted |
| Meal demand variability | Sample standard deviation of network meal-week orders divided by mean network meal-week orders | Relative week-to-week variability for each meal | Missing meal-weeks are treated as unobserved rather than zero demand |
| Forecast MAE | Mean absolute difference between actual and predicted orders over validation weeks 136-145 | Typical absolute prediction error per center-meal-week | Primary model selection uses a recursive 10-week holdout; one-week-ahead results are secondary diagnostics |
