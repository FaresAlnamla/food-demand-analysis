# CSV Playbook

The upstream playbook demonstrates inspecting a CSV and computing counts and totals.
This adaptation targets the public weekly-demand table in the repository.

From the repository root, run this Python example in the existing environment.

```python
import csv
from pathlib import Path
from statistics import mean

path = Path("reports/tables/weekly_demand.csv")
with path.open(encoding="utf-8", newline="") as file:
    reader = csv.DictReader(file)
    if not {"week", "total_orders"}.issubset(reader.fieldnames or ()):
        raise ValueError("The weekly table must contain week and total_orders.")
    records = list(reader)

required = ("week", "total_orders")
missing_cells = sum(not (row[column] or "").strip() for row in records for column in required)
if not records or missing_cells:
    raise ValueError(f"Expected both fields in every row. Missing required cells: {missing_cells}.")

rows = [(int(row["week"]), int(row["total_orders"])) for row in records]
duplicate_weeks = len(rows) - len({week for week, _ in rows})
if duplicate_weeks or any(week < 1 or orders < 0 for week, orders in rows):
    raise ValueError("Expected one row per positive week and nonnegative whole order totals.")

orders = [count for _, count in rows]
peak, low = max(orders), min(orders)
print(f"Required cells missing: {missing_cells}; duplicate weeks: {duplicate_weeks}")
print(f"Weeks: {len(rows)}")
print(f"Total orders: {sum(orders):,}")
print(f"Average weekly orders: {mean(orders):,.2f}")
print(f"Peak: {[week for week, count in rows if count == peak]}, {peak:,} orders")
print(f"Low: {[week for week, count in rows if count == low]}, {low:,} orders")
```

The same table supplies the weekly chart. Use week numbers in the answer.
