# Arabic Presentation Verification

The [editable Arabic PowerPoint](../reports/presentation/food_demand_analysis_ar.pptx) and [PDF](../reports/presentation/food_demand_analysis_ar.pdf) contain 23 main slides and four appendix slides. The redesign opens with the purchasing decision, presents the verified executive figures, and shows how a purchasing team could use the week 146 prediction of 634,145 orders across 3,240 records.

- The original design was visually reviewed on all 27 slides. For submission, only slide 20 was updated to document CSV Workbench. The updated slide was rendered and inspected. All slide text outside slide 20 and all nine chart datasets match the previous public deck.
- The deck uses Dubai typography. The previous design and the revised Skills slide were checked for Arabic shaping, reading direction, chart labels and layout. The PDF retains the native export's page content and holds only its title as descriptive metadata.
- PowerPoint 16.0 opened and exported the redesigned deck. An edit check on a disposable copy changed slide text, a chart object and a native series label. All changes survived save and reopen. The public deck contains no speaker notes.
- The nine native chart datasets match the prior verified charts, including the temporal series and six final-holdout model results. The source data, analytical methods and verified outputs are unchanged.
- The three photographs are AI-generated project illustrations of meal preparation, ingredients and dispatch. The Copilot evidence comes from the existing public screenshots. The notebook examples are excerpts from executed cells.
- The final automated suite passed all 46 tests. The classroom presentation remains pending.

| Artifact | SHA-256 |
|---|---|
| Arabic PowerPoint | `7dec1d5add27dc5f6285f73b59b1ff68b28ecb8d4d8bb0ba01d683a68a125771` |
| Arabic PDF | `751927840ce208449284b6e68719ebd21a4fdb02e3a302b036988b3ecab7379e` |

For a future rebuild, save a fresh successful pytest run to .pptx-build/final_pytest.txt and set the runtime paths required by the presentation builder. The builder reads the existing aggregate results and executed notebook.
