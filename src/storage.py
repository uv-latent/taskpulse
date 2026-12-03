"""JSON persistence layer with safety nets.

Design decisions (see ``docs/phase1_design.md``):

* JSON is the canonical store because tasks are nested (tags, timestamps) and
  JSON round-trips types cleanly.
* Writes are atomic: data is written to a temporary file in the same directory
  and then moved over the original with :func:`os.replace`.
* Before every successful write the previous file is copied to ``data/backups``
  (last N kept), and a damaged file is quarantined and restored from backup.
* A flat CSV copy is refreshed on every save for spreadsheet users.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import shutil
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Iterable

from . import config
from .exceptions import StorageError
from .models import Task
from .validation import iso_now

logger = logging.getLogger(__name__)

CSV_COLUMNS = [
    "id",
    "title",
    "category",
    "priority",
    "status",
    "due_date",
    "created_at",
    "completed_at",
    "estimated_hours",
    "actual_hours",
    "overdue",
    "delay_days",
    "tags",
]


class TaskRepository:
    """Read and write the task list as JSON (plus a CSV snapshot)."""

    def __init__(
        self,
        path: Path | str | None = None,
        *,
        backup_dir: Path | str | None = None,
        max_backups: int = config.MAX_BACKUPS,
        today: date | None = None,
    ) -> None:
        self.path = Path(path) if path else config.TASKS_FILE
        self.backup_dir = (
            Path(backup_dir) if backup_dir else self.path.parent / "backups"
        )
        self.max_backups = max_backups
        self.today = today or date.today()

    # -- public API --------------------------------------------------------
    @property
    def exists(self) -> bool:
        return self.path.exists()

    def load(self) -> list[Task]:
        """Return all tasks, recovering from a corrupt file when possible."""
        if not self.path.exists():
            return []

        try:
            raw = self.path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Could not read {self.path.name}: {exc}") from exc

        if not raw.strip():
            logger.warning("%s is empty; treating as an empty task list.", self.path.name)
            return []

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.error("Corrupt JSON in %s: %s", self.path.name, exc)
            return self._recover_corrupt_file()

        if isinstance(payload, list):  # tolerate a legacy bare list
            records = payload
        elif isinstance(payload, dict):
            records = payload.get("tasks", [])
            if not isinstance(records, list):
                logger.error("'tasks' must be a list; attempting recovery.")
                return self._recover_corrupt_file()
        else:
            logger.error("Unexpected JSON root type; attempting recovery.")
            return self._recover_corrupt_file()

        tasks: list[Task] = []
        for index, record in enumerate(records, start=1):
            try:
                tasks.append(Task.from_dict(record))
            except (StorageError, KeyError, TypeError) as exc:
                # Skip a single bad record instead of losing the whole file.
                logger.warning("Skipping invalid task #%s: %s", index, exc)
        return tasks

    def save(self, tasks: Iterable[Task]) -> None:
        """Atomically persist ``tasks`` and refresh the CSV snapshot."""
        task_list = list(tasks)
        payload = {
            "meta": {
                "version": 1,
                "application": config.APP_NAME,
                "last_saved": iso_now(),
                "task_count": len(task_list),
                "next_id": self.next_id(task_list),
            },
            "tasks": [task.to_dict() for task in task_list],
        }

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._backup_existing()

        temp_name = ""
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=".tasks-",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temp_name = handle.name
                json.dump(payload, handle, indent=2, ensure_ascii=False)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
        except OSError as exc:
            if temp_name and os.path.exists(temp_name):
                try:
                    os.unlink(temp_name)
                except OSError:  # pragma: no cover - best effort cleanup
                    pass
            raise StorageError(f"Could not save tasks: {exc}") from exc

        logger.info("Saved %s tasks to %s", len(task_list), self.path)
        self._export_csv_safe(task_list)

    def export_csv(
        self,
        tasks: Iterable[Task] | None = None,
        path: Path | str | None = None,
    ) -> Path:
        """Write a spreadsheet-friendly CSV snapshot (UTF-8 with BOM)."""
        task_list = list(tasks) if tasks is not None else self.load()
        target = Path(path) if path else self.path.parent / config.CSV_EXPORT_FILE.name
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with target.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                for task in task_list:
                    delay = task.delay_days()
                    writer.writerow(
                        {
                            "id": task.id,
                            "title": task.title,
                            "category": task.category,
                            "priority": task.priority,
                            "status": task.status,
                            "due_date": task.due_date,
                            "created_at": task.created_at,
                            "completed_at": task.completed_at or "",
                            "estimated_hours": f"{task.estimated_hours:g}",
                            "actual_hours": (
                                f"{task.actual_hours:g}"
                                if task.actual_hours is not None
                                else ""
                            ),
                            "overdue": "yes" if task.is_overdue(self.today) else "no",
                            "delay_days": "" if delay is None else delay,
                            "tags": "; ".join(task.tags),
                        }
                    )
        except OSError as exc:
            raise StorageError(f"Could not export CSV: {exc}") from exc
        logger.info("Exported %s rows to %s", len(task_list), target)
        return target

    @staticmethod
    def next_id(tasks: Iterable[Task]) -> str:
        highest = 0
        for task in tasks:
            try:
                highest = max(highest, int(task.id.split("-")[1]))
            except (IndexError, ValueError):  # pragma: no cover - ids are validated
                continue
        return f"TSK-{highest + 1:04d}"

    # -- internals ---------------------------------------------------------
    def _backup_existing(self) -> None:
        if not self.path.exists() or self.path.stat().st_size == 0:
            return
        try:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            backup = self.backup_dir / f"{self.path.stem}_{stamp}.json"
            shutil.copy2(self.path, backup)
            self._prune_backups()
        except OSError as exc:
            # A failed backup must not destroy the user's ability to save.
            logger.warning("Could not create backup: %s", exc)

    def _prune_backups(self) -> None:
        backups = sorted(self.backup_dir.glob(f"{self.path.stem}_*.json"))
        for stale in backups[: max(0, len(backups) - self.max_backups)]:
            try:
                stale.unlink()
            except OSError:  # pragma: no cover
                logger.warning("Could not remove old backup %s", stale)

    def _recover_corrupt_file(self) -> list[Task]:
        """Quarantine the damaged file and restore the newest valid backup."""
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        corrupt = self.path.with_name(f"{self.path.stem}.corrupt-{stamp}.json")
        try:
            os.replace(self.path, corrupt)
            logger.warning("Moved corrupt file to %s", corrupt.name)
        except OSError as exc:
            logger.error("Could not quarantine corrupt file: %s", exc)

        backups = sorted(self.backup_dir.glob(f"{self.path.stem}_*.json"), reverse=True)
        for backup in backups:
            try:
                payload = json.loads(backup.read_text(encoding="utf-8"))
                records = payload if isinstance(payload, list) else payload.get("tasks", [])
                tasks = [Task.from_dict(record) for record in records]
            except (OSError, json.JSONDecodeError, StorageError, TypeError, KeyError):
                logger.warning("Backup %s is unusable; trying an older one.", backup.name)
                continue
            try:
                shutil.copy2(backup, self.path)
            except OSError as exc:  # pragma: no cover
                logger.warning("Could not restore backup: %s", exc)
            logger.warning(
                "Recovered %s tasks from backup %s", len(tasks), backup.name
            )
            return tasks

        logger.error("No usable backup found; starting with an empty task list.")
        return []

    def _export_csv_safe(self, tasks: list[Task]) -> None:
        try:
            self.export_csv(tasks)
        except StorageError as exc:
            logger.warning("CSV export failed (JSON was still saved): %s", exc)


def load_tasks(path: Path | str | None = None) -> list[Task]:
    """Convenience helper used by scripts and analytics."""
    return TaskRepository(path).load()
