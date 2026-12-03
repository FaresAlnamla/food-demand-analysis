from __future__ import annotations

import json
import sys

from src.pipeline import run_pipeline


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    summary = run_pipeline()
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
