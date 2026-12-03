# Relevant Skill Research

Research reviewed: 2026-12-03.

## Discovery methods

- Inspected the skills available in the current Codex environment.
- Attempted the official curated OpenAI skill-list helper. The request reached GitHub but failed certificate verification in the local Python trust store, so no curated-list result is claimed.
- Searched public GitHub results and retained only primary OpenAI repositories for selection decisions.
- Repeated the search using Copilot-oriented terms, including “Copilot skill data analysis pandas CSV” and “awesome-copilot skills data analysis”. Inspected the public [Awesome Copilot skill catalog](https://github.com/github/awesome-copilot/blob/main/docs/README.skills.md) and candidate skill definitions. The local VS Code marketplace was outside this search.

## Skills found

| Skill | Source | Relevance | Decision |
|---|---|---|---|
| Spreadsheets | Installed OpenAI primary runtime | Supports CSV/table analysis and spreadsheet outputs, but this project’s required deliverables are Python, Markdown, PNG, notebook, and presentation files. | Reference only; direct pandas workflow is more appropriate. |
| Presentations | Installed OpenAI primary runtime | Provides editable-deck authoring and render-based validation. | Selected for the final presentation. |
| PDF | Installed OpenAI primary runtime | Provides complete PDF reading through text extraction plus visual rendering. | Selected for rubric verification. |
| Skill Creator | Installed Codex system skill | Defines concise metadata, invocation boundaries, and validation for new skills. | Selected to design the two project skills. |
| Data Analytics index | OpenAI plugins repository: https://github.com/openai/plugins/blob/main/plugins/data-analytics/skills/index/SKILL.md | Broad routing for KPI, notebook, visualization, data validation, and report workflows. | Relevant reference, but broader than the project-specific needs. |
| Validate Data Analysis | OpenAI plugins repository: https://github.com/openai/plugins/blob/main/plugins/data-analytics/skills/validate-data/SKILL.md | Emphasizes reproducible QA evidence for analytical claims. | Used as design inspiration for validation sections, not installed. |
| CSV Workbench | OpenAI Agents Python repository: https://github.com/openai/openai-agents-python/blob/main/examples/tools/skills/csv-workbench/SKILL.md | Provides a compact pattern for reproducible CSV aggregation. | Relevant reference, but too generic to replace original project skills. |
| Data Analysis | [JPeetz agent-skills](https://github.com/JPeetz/agent-skills/blob/main/skills/data/data-analysis/SKILL.md) | Broad CSV exploration, visualization and testing. | Reviewed as a ready-made alternative. The project needs explicit matched comparisons and time ordering, so the custom skills stay narrower. |
| Convert Excel to Markdown | [Awesome Copilot skill catalog](https://github.com/github/awesome-copilot/blob/main/docs/README.skills.md) | Converts workbook content for review. | Rejected because the source files are CSV and the required outputs rely on reproducible calculations. |

## Selected original skills

1. `promotion-effectiveness-analysis`: selected because question 4 requires nontrivial within-group comparisons, uncertainty, and careful causal language.
2. `demand-variability-inventory-analysis`: selected because question 6 requires a joint volume-variability interpretation while the dataset lacks direct inventory outcomes.

The custom files encode this project’s methods. The [VS Code skill reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) and [instructions reference](https://code.visualstudio.com/docs/agents/reference/custom-instructions-reference) were used to check directory layout, metadata and path rules. The operator reported that the in-app search returned Marketing Intelligence & Optimization (MCP server) and Credit Risk Data Analysis Pipeline (Skill). Neither matched the project closely enough to install. See the [manual verification log](copilot_manual_test.md) for the screenshot limitation and actual session results.

## Ready-made skill adopted for weekly demand

[CSV Workbench](../.github/skills/csv-workbench/SKILL.md) was imported from [OpenAI Agents SDK examples](https://github.com/openai/openai-agents-python/tree/0793a8ce916377ad80f47f9819ee99bc86676aaa/examples/tools/skills/csv-workbench) under the [upstream MIT license](../.github/skills/csv-workbench/LICENSE). The adaptation keeps the schema-first aggregation workflow, replaces the sandbox path and examples with the published weekly demand table, and limits this skill to that aggregate.

The playbook found zero missing required cells and zero duplicate week keys. It reproduced 119,557,485 orders across 145 weeks, a mean of 824,534.38 orders per week, a peak of 1,303,457 in week 48 and a low of 380,065 in week 62. The external skill supplements the two original project skills. It was adopted after the original raw-data cleaning and validation. The Python pipeline already uses schema checks, missingness checks and unique keys. This example independently checks the published table and its headline totals. VS Code discovery and invocation evidence is pending. [Verification record](copilot_manual_test.md#ready-made-csv-workbench)

