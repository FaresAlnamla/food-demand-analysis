---
name: demand-variability-inventory-analysis
description: Rank meals for inventory-planning attention using demand volume, weekly coverage, standard deviation, and coefficient of variation while avoiding unsupported stockout or waste claims. Use for meal volatility, consistency, safety-stock screening, or inventory-priority questions in this project.
---

# Demand Variability and Inventory Analysis

Use this skill for requests about volatile meals, consistent demand, safety-stock candidates, or inventory-planning priority. Do not invoke it for actual reorder quantities unless lead time, service level, and inventory records are supplied.

## Required inputs

- Historical `meal_id`, `week`, and `num_orders` observations.
- Meal metadata for category and cuisine when results need business labels.

## Method

1. Validate nonnegative demand and identify each meal’s available-week coverage. Treat absent rows as unobserved and check whether meal totals reflect changes in which centers offer the meal.
2. Aggregate to meal-week demand before calculating variability so the metric reflects network-level weekly movement rather than variation between centers.
3. For each meal, calculate total demand, mean weekly demand, sample standard deviation, coefficient of variation (`standard deviation / mean`), and number of available weeks.
4. Mark undefined CV when mean demand is zero; never replace it with an invented value.
5. Classify consistency using transparent thresholds. For this project, high-volume/high-variability candidates meet or exceed the median total demand and median CV across meals.
6. Rank candidates with both volume and CV visible. Do not rank by CV alone because low-volume meals can have unstable ratios.

## Validation checks

- Confirm one row per meal-week before variability calculations.
- Use sample standard deviation consistently and state `ddof=1`.
- Ensure all meal weeks fall within the observed historical range.
- Recalculate a sample meal directly from source rows and match the output.
- Do not infer waste, stockouts, lead time, fill rate, or actual safety-stock units from demand alone.

## Expected outputs

- A meal-level table with demand volume, weekly mean, standard deviation, CV, week count, and consistency segment.
- A volume-versus-CV scatter plot with high-priority candidates labeled.
- Inventory-planning implications framed as screening recommendations, plus the extra data needed for a reorder policy.

## Example invocation

“Use the demand variability skill to identify high-volume, high-CV meals and explain what the planning team should monitor.”

