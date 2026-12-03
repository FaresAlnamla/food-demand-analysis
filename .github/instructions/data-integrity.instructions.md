---
applyTo: "**/*.py,**/*.ipynb"
---

# Data integrity and reproducibility

- Treat `data/raw/` as immutable and never write cleaned data over a source CSV.
- Validate required columns and key uniqueness before analysis.
- Join meal metadata with `validate="many_to_one"` on `meal_id` and center metadata with `validate="many_to_one"` on `center_id`.
- Report row count and total `num_orders` before and after each join or row removal. Record unmatched keys and duplicate dimension keys in the audit output.
- Use deterministic seeds for bootstrap sampling and machine learning.
- Build history features from prior observations only. Use actual past demand for the one-week diagnostic and prior predictions inside the fixed-origin ten-week holdout. Use the same recursive procedure on `test.csv`.
- Write canonical metrics to machine-readable JSON/CSV files and generate narrative claims from those results.

