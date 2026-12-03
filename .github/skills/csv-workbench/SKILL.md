---
name: csv-workbench
description: Summarize weekly historical food demand from the project’s aggregate reports/tables/weekly_demand.csv. Use when asked for total orders, average weekly orders, weeks covered, or peak and lowest weeks from this CSV.
license: MIT
---

# CSV Workbench

Use this skill for read-only summaries of the published weekly demand table. See the [local CSV playbook](playbook.md) for a standard-library example.

## Workflow

1. Inspect the header of reports/tables/weekly_demand.csv. The required columns are week and total_orders. Check these columns for missing values, verify that weeks are unique and positive and check that order totals are nonnegative whole numbers.
2. Compute the requested aggregates with a short Python script. Treat each row as one historical week. Sum total_orders to get the total and divide by the number of represented weeks for the weekly average. Use numeric week order and keep all tied weeks for extrema.
3. Return concise results with concrete numbers and units when available.

## Constraints

- Prefer Python stdlib for portability.
- Read only the published weekly aggregate for this skill. Do not read raw input files, row-level predictions, or private preparation files. Keep repository files unchanged and do not rerun forecasting.
- Refer to week numbers. Calendar dates, costs, waste and stockouts are unavailable for this summary.
- If data is missing or malformed, state assumptions clearly.
- Keep the final answer short and actionable.

## Source

Adapted from [OpenAI CSV Workbench](https://github.com/openai/openai-agents-python/tree/0793a8ce916377ad80f47f9819ee99bc86676aaa/examples/tools/skills/csv-workbench). Kept the schema-first numeric summary workflow and scoped it to the repository’s public weekly aggregate. The [upstream MIT license](LICENSE) is included.
