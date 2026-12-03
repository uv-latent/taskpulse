"""Tests for CRUD, validation boundaries and search in TaskManager."""

from __future__ import annotations

import unittest
from datetime import timedelta

from src.exceptions import (
    DuplicateTaskError,
    TaskNotFoundError,
    ValidationError,
)
from src.task_manager import TaskManager, summarize_counts
from tests.helpers import NOW, TODAY, TempAppTestCase


class AddTaskTests(TempAppTestCase):
    def test_add_assigns_first_id(self) -> None:
        task = self.add_task()
        self.assertEqual(task.id, "TSK-0001")

    def test_ids_increment(self) -> None:
        first = self.add_task(title="First task")
        second = self.add_task(title="Second task")
        third = self.add_task(title="Third task")
        self.assertEqual([first.id, second.id, third.id], ["TSK-0001", "TSK-0002", "TSK-0003"])

    def test_add_persists_immediately(self) -> None:
        self.add_task(title="Persisted task")
        reloaded = TaskManager(self.repo, today=TODAY, now=lambda: NOW)
        self.assertEqual(len(reloaded.load_tasks()), 1)
        self.assertEqual(reloaded.load_tasks()[0].title, "Persisted task")

    def test_add_uses_injected_clock(self) -> None:
        task = self.add_task()
        self.assertEqual(task.created_at, NOW.isoformat(sep=" "))

    def test_add_normalises_and_stores_optional_fields(self) -> None:
        task = self.add_task(
            description="  Detailed notes  ",
            tags="Math, EXAM, math",
            estimated_hours="2.5",
            category="study",
            priority="high",
        )
        self.assertEqual(task.description, "Detailed notes")
        self.assertEqual(task.tags, ["math", "exam"])
        self.assertEqual(task.estimated_hours, 2.5)
        self.assertEqual(task.category, "Study")
        self.assertEqual(task.priority, "High")

    def test_duplicate_active_title_is_rejected(self) -> None:
        self.add_task(title="Plan the sprint")
        with self.assertRaises(DuplicateTaskError):
            self.add_task(title="plan the sprint")

    def test_duplicate_title_allowed_after_completion(self) -> None:
        first = self.add_task(title="Weekly review")
        self.manager.complete_task(first.id, actual_hours=1.0)
        second = self.add_task(title="Weekly review")
        self.assertNotEqual(first.id, second.id)

    def test_invalid_title_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.add_task(title="ab")

    def test_invalid_category_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.add_task(category="Hobbies")

    def test_invalid_due_date_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.add_task(due_date="31-12-2026")

    def test_invalid_hours_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.add_task(estimated_hours=0)


class UpdateTaskTests(TempAppTestCase):
    def test_update_single_field(self) -> None:
        task = self.add_task(title="Original title")
        updated = self.manager.update_task(task.id, title="Updated title")
        self.assertEqual(updated.title, "Updated title")
        self.assertEqual(self.manager.get_task(task.id).title, "Updated title")

    def test_update_multiple_fields(self) -> None:
        task = self.add_task()
        updated = self.manager.update_task(
            task.id,
            category="Work",
            priority="Low",
            due_date=(TODAY + timedelta(days=10)).isoformat(),
            estimated_hours=4.0,
            tags=["client"],
        )
        self.assertEqual(updated.category, "Work")
        self.assertEqual(updated.priority, "Low")
        self.assertEqual(updated.estimated_hours, 4.0)
        self.assertEqual(updated.tags, ["client"])

    def test_update_rejects_unknown_field(self) -> None:
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.manager.update_task(task.id, colour="red")

    def test_update_requires_a_change(self) -> None:
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.manager.update_task(task.id)

    def test_update_missing_task_raises(self) -> None:
        with self.assertRaises(TaskNotFoundError):
            self.manager.update_task("TSK-9999", title="Ghost task")

    def test_update_with_invalid_id_raises(self) -> None:
        with self.assertRaises(ValidationError):
            self.manager.update_task("bad-id", title="Ghost task")

    def test_update_title_to_existing_active_title_raises(self) -> None:
        self.add_task(title="First unique title")
        second = self.add_task(title="Second unique title")
        with self.assertRaises(DuplicateTaskError):
            self.manager.update_task(second.id, title="First unique title")

    def test_marking_status_completed_sets_timestamp(self) -> None:
        task = self.add_task()
        updated = self.manager.update_task(task.id, status="Completed")
        self.assertTrue(updated.is_completed)
        self.assertEqual(updated.completed_at, NOW.isoformat(sep=" "))

    def test_reopening_status_clears_timestamp(self) -> None:
        task = self.add_task()
        self.manager.update_task(task.id, status="Completed")
        updated = self.manager.update_task(task.id, status="Pending")
        self.assertFalse(updated.is_completed)
        self.assertIsNone(updated.completed_at)

    def test_update_actual_hours_can_be_cleared(self) -> None:
        task = self.add_task()
        self.manager.complete_task(task.id, actual_hours=3)
        cleared = self.manager.update_task(task.id, actual_hours=None)
        self.assertIsNone(cleared.actual_hours)


class CompletionAndDeleteTests(TempAppTestCase):
    def test_complete_sets_actual_hours(self) -> None:
        task = self.add_task()
        completed = self.manager.complete_task(task.id, actual_hours=2.5)
        self.assertEqual(completed.status, "Completed")
        self.assertEqual(completed.actual_hours, 2.5)
        self.assertEqual(completed.completed_at, NOW.isoformat(sep=" "))

    def test_complete_without_hours_keeps_actual_empty(self) -> None:
        task = self.add_task()
        completed = self.manager.complete_task(task.id)
        self.assertIsNone(completed.actual_hours)

    def test_complete_twice_raises(self) -> None:
        task = self.add_task()
        self.manager.complete_task(task.id, actual_hours=1)
        with self.assertRaises(ValidationError):
            self.manager.complete_task(task.id, actual_hours=1)

    def test_complete_with_invalid_hours_raises(self) -> None:
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.manager.complete_task(task.id, actual_hours=100)

    def test_complete_missing_task_raises(self) -> None:
        with self.assertRaises(TaskNotFoundError):
            self.manager.complete_task("TSK-0042", actual_hours=1)

    def test_reopen_completed_task(self) -> None:
        task = self.add_task()
        self.manager.complete_task(task.id, actual_hours=1)
        reopened = self.manager.reopen_task(task.id)
        self.assertEqual(reopened.status, "Pending")
        self.assertIsNone(reopened.completed_at)

    def test_reopen_open_task_raises(self) -> None:
        task = self.add_task()
        with self.assertRaises(ValidationError):
            self.manager.reopen_task(task.id)

    def test_delete_removes_task(self) -> None:
        task = self.add_task()
        removed = self.manager.delete_task(task.id)
        self.assertEqual(removed.id, task.id)
        self.assertEqual(self.manager.load_tasks(), [])

    def test_delete_missing_task_raises(self) -> None:
        with self.assertRaises(TaskNotFoundError):
            self.manager.delete_task("TSK-0050")

    def test_get_missing_task_raises(self) -> None:
        with self.assertRaises(TaskNotFoundError):
            self.manager.get_task("TSK-0050")


class SearchTests(TempAppTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.algebra = self.add_task(
            title="Revise algebra notes",
            category="Study",
            priority="High",
            due_date=(TODAY - timedelta(days=2)).isoformat(),
            description="Focus on eigenvalues",
            tags=["math"],
        )
        self.work = self.add_task(
            title="Send client invoice",
            category="Work",
            priority="Low",
            due_date=(TODAY + timedelta(days=4)).isoformat(),
            tags=["finance"],
        )
        self.done = self.add_task(
            title="Finish reading chapter",
            category="Study",
            priority="Medium",
            due_date=(TODAY - timedelta(days=1)).isoformat(),
        )
        self.manager.complete_task(self.done.id, actual_hours=1)

    def test_search_by_keyword_in_title(self) -> None:
        results = self.manager.search(keyword="algebra")
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_by_keyword_in_description(self) -> None:
        results = self.manager.search(keyword="eigenvalues")
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_by_tag(self) -> None:
        results = self.manager.search(tag="math")
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_by_category(self) -> None:
        results = self.manager.search(category="Study")
        self.assertEqual(len(results), 2)

    def test_search_by_status(self) -> None:
        results = self.manager.search(status="Completed")
        self.assertEqual([task.id for task in results], [self.done.id])

    def test_search_by_priority(self) -> None:
        results = self.manager.search(priority="High")
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_overdue_only(self) -> None:
        results = self.manager.search(overdue_only=True)
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_combined_filters(self) -> None:
        results = self.manager.search(keyword="notes", category="Study", overdue_only=True)
        self.assertEqual([task.id for task in results], [self.algebra.id])

    def test_search_no_match_returns_empty(self) -> None:
        self.assertEqual(self.manager.search(keyword="zzzz"), [])

    def test_search_sorted_by_due(self) -> None:
        results = self.manager.search(sort="due")
        due_dates = [task.due_date for task in results]
        self.assertEqual(due_dates, sorted(due_dates))

    def test_invalid_category_filter_raises(self) -> None:
        with self.assertRaises(ValidationError):
            self.manager.search(category="Nonsense")

    def test_invalid_sort_raises(self) -> None:
        with self.assertRaises(ValidationError):
            self.manager.search(sort="random")

    def test_counts(self) -> None:
        counts = self.manager.counts()
        self.assertEqual(counts["total"], 3)
        self.assertEqual(counts["completed"], 1)
        self.assertEqual(counts["overdue"], 1)

    def test_upcoming_window(self) -> None:
        upcoming = self.manager.upcoming(days=7)
        self.assertIn(self.work.id, [task.id for task in upcoming])
        self.assertNotIn(self.done.id, [task.id for task in upcoming])

    def test_summary_line(self) -> None:
        summary = summarize_counts(self.manager.counts())
        self.assertIn("3 tasks", summary)
        self.assertIn("1 overdue", summary)


if __name__ == "__main__":
    unittest.main()
