"""Tests for the Task model: scoring, dates, state changes and serialisation."""

from __future__ import annotations

import unittest
from datetime import timedelta

from src.exceptions import StorageError, ValidationError
from src.models import Task
from tests.helpers import NOW, TODAY, completed_task, make_task


class PriorityScoreTests(unittest.TestCase):
    def test_base_weights(self) -> None:
        far = (TODAY + timedelta(days=10)).isoformat()
        self.assertEqual(make_task(priority="High", due_date=far).priority_score(TODAY), 3)
        self.assertEqual(make_task(priority="Medium", due_date=far).priority_score(TODAY), 2)
        self.assertEqual(make_task(priority="Low", due_date=far).priority_score(TODAY), 1)

    def test_overdue_bonus(self) -> None:
        task = make_task(priority="High", due_date=(TODAY - timedelta(days=3)).isoformat())
        self.assertEqual(task.priority_score(TODAY), 5)
        self.assertEqual(task.days_overdue(TODAY), 3)

    def test_due_today_gets_soon_bonus(self) -> None:
        task = make_task(priority="Medium", due_date=TODAY.isoformat())
        self.assertEqual(task.priority_score(TODAY), 3)

    def test_due_within_soon_window_gets_bonus(self) -> None:
        task = make_task(
            priority="Low", due_date=(TODAY + timedelta(days=2)).isoformat()
        )
        self.assertEqual(task.priority_score(TODAY), 2)

    def test_due_beyond_window_has_no_bonus(self) -> None:
        task = make_task(
            priority="Low", due_date=(TODAY + timedelta(days=3)).isoformat()
        )
        self.assertEqual(task.priority_score(TODAY), 1)

    def test_completed_tasks_keep_base_score(self) -> None:
        task = completed_task(
            priority="High", due_date=(TODAY - timedelta(days=10)).isoformat()
        )
        self.assertEqual(task.priority_score(TODAY), 3)

    def test_sort_key_orders_overdue_first(self) -> None:
        overdue = make_task("TSK-0001", priority="Medium", due_date="2026-06-01")
        future = make_task("TSK-0002", priority="Medium", due_date="2026-06-30")
        self.assertLess(overdue.sort_key(TODAY), future.sort_key(TODAY))


class DateStateTests(unittest.TestCase):
    def test_due_today_is_not_overdue(self) -> None:
        task = make_task(due_date=TODAY.isoformat())
        self.assertFalse(task.is_overdue(TODAY))
        self.assertEqual(task.days_overdue(TODAY), 0)

    def test_due_yesterday_is_overdue(self) -> None:
        task = make_task(due_date=(TODAY - timedelta(days=1)).isoformat())
        self.assertTrue(task.is_overdue(TODAY))
        self.assertEqual(task.days_overdue(TODAY), 1)

    def test_completed_task_is_never_overdue(self) -> None:
        task = completed_task(due_date=(TODAY - timedelta(days=5)).isoformat())
        self.assertFalse(task.is_overdue(TODAY))

    def test_delay_days_positive_when_late(self) -> None:
        task = completed_task(
            due_date="2026-06-10", completed_at="2026-06-12 18:00:00"
        )
        self.assertEqual(task.delay_days(), 2)

    def test_delay_days_negative_when_early(self) -> None:
        task = completed_task(
            due_date="2026-06-12", completed_at="2026-06-10 18:00:00"
        )
        self.assertEqual(task.delay_days(), -2)

    def test_delay_days_none_when_open(self) -> None:
        self.assertIsNone(make_task().delay_days())

    def test_days_until_due(self) -> None:
        task = make_task(due_date=(TODAY + timedelta(days=4)).isoformat())
        self.assertEqual(task.days_until_due(TODAY), 4)


class CompletionTests(unittest.TestCase):
    def test_mark_completed_sets_state(self) -> None:
        task = make_task()
        task.mark_completed(actual_hours=2.5, when=NOW)
        self.assertTrue(task.is_completed)
        self.assertEqual(task.status, "Completed")
        self.assertEqual(task.actual_hours, 2.5)
        self.assertEqual(task.completed_at, "2026-06-15 12:00:00")

    def test_mark_completed_twice_raises(self) -> None:
        task = completed_task()
        with self.assertRaises(ValidationError):
            task.mark_completed(actual_hours=1.0)

    def test_mark_completed_rejects_invalid_hours(self) -> None:
        task = make_task()
        with self.assertRaises(ValidationError):
            task.mark_completed(actual_hours=99)

    def test_reopen_clears_completion(self) -> None:
        task = completed_task()
        task.reopen()
        self.assertFalse(task.is_completed)
        self.assertIsNone(task.completed_at)
        self.assertEqual(task.status, "Pending")


class SerialisationTests(unittest.TestCase):
    def test_round_trip(self) -> None:
        task = completed_task(tags=["math", "exam"], description="Revise chapters 1-4")
        restored = Task.from_dict(task.to_dict())
        self.assertEqual(restored, task)

    def test_to_dict_contains_all_fields(self) -> None:
        payload = make_task().to_dict()
        for key in ("id", "title", "category", "priority", "status", "due_date", "tags"):
            self.assertIn(key, payload)

    def test_rounds_hours(self) -> None:
        task = make_task(estimated_hours=2.499)
        self.assertEqual(task.to_dict()["estimated_hours"], 2.5)

    def test_missing_required_field_raises(self) -> None:
        payload = make_task().to_dict()
        del payload["title"]
        with self.assertRaises(StorageError):
            Task.from_dict(payload)

    def test_invalid_category_in_file_raises(self) -> None:
        payload = make_task().to_dict()
        payload["category"] = "Hobbies"
        with self.assertRaises(StorageError):
            Task.from_dict(payload)

    def test_completed_without_timestamp_raises(self) -> None:
        payload = make_task(status="Completed").to_dict()
        payload["completed_at"] = None
        with self.assertRaises(StorageError):
            Task.from_dict(payload)

    def test_invalid_timestamp_raises(self) -> None:
        payload = make_task().to_dict()
        payload["created_at"] = "not-a-date"
        with self.assertRaises(StorageError):
            Task.from_dict(payload)

    def test_non_dict_payload_raises(self) -> None:
        with self.assertRaises(StorageError):
            Task.from_dict(["nope"])  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
