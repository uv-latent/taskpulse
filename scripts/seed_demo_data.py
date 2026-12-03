"""Regenerate the demo dataset and the pristine sample file."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config  # noqa: E402
from src.demo_data import seed_demo  # noqa: E402
from src.storage import TaskRepository  # noqa: E402


def main() -> int:
    repository = TaskRepository(config.TASKS_FILE)
    tasks = seed_demo(repository, force=True)
    print(f"Wrote {len(tasks)} demo tasks to {repository.path}")
    print(f"Sample copy: {config.SAMPLE_TASKS_FILE}")
    print(f"CSV snapshot: {config.DATA_DIR / config.CSV_EXPORT_FILE.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
