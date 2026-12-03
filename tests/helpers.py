"""Shared fixtures for the TaskPulse test suite."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

from src.models import Task
from src.storage import TaskRepository
from src.task_manager import TaskManager

TODAY = date(2026, 6, 15)
NOW = datetime(2026, 6, 15, 12, 0, 0)


def make_task(task_id: str = "TSK-0001", **overrides) -> Task:
    """Build a valid task with sensible defaults for the fixed test date."""
    data = {
        "id": task_id,
        "title": f"Task {task_id}",
        "description": "",
        "category": "Study",
        "priority": "Medium",
        "status": "Pending",
        "due_date": (TODAY + timedelta(days=2)).isoformat(),
        "created_at": (NOW - timedelta(days=5)).isoformat(sep=" "),
        "completed_at": None,
        "estimated_hours": 1.0,
        "actual_hours": None,
        "tags": [],
    }
    data.update(overrides)
    return Task(**data)


def completed_task(task_id: str = "TSK-0001", **overrides) -> Task:
    values = {
        "status": "Completed",
        "completed_at": NOW.isoformat(sep=" "),
        "actual_hours": 1.0,
    }
    values.update(overrides)
    return make_task(task_id, **values)


class TempAppTestCase(unittest.TestCase):
    """Give every test an isolated data directory and a fixed clock."""

    def setUp(self) -> None:
        self._tempdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tempdir.name)
        self.repo = TaskRepository(
            self.tmp_path / "tasks.json",
            backup_dir=self.tmp_path / "backups",
            today=TODAY,
        )
        self.manager = TaskManager(self.repo, today=TODAY, now=lambda: NOW)

    def tearDown(self) -> None:
        self._tempdir.cleanup()

    def add_task(self, **overrides) -> Task:
        defaults = {
            "title": "Write project report",
            "category": "Study",
            "priority": "High",
            "due_date": (TODAY + timedelta(days=3)).isoformat(),
            "estimated_hours": 2.0,
        }
        defaults.update(overrides)
        return self.manager.add_task(**defaults)
