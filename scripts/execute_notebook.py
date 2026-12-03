from pathlib import Path

import nbformat
from nbclient import NotebookClient


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    notebook_path = project_root / "notebooks" / "food_demand_analysis.ipynb"
    notebook = nbformat.read(notebook_path, as_version=4)
    client = NotebookClient(
        notebook,
        timeout=600,
        kernel_name="python3",
        resources={"metadata": {"path": str(project_root)}},
    )
    executed = client.execute()
    nbformat.write(executed, notebook_path)
    print(f"Executed {len(executed.cells)} notebook cells: {notebook_path}")


if __name__ == "__main__":
    main()

