"""Task management business logic (create, read, update, delete, search).

The manager is deliberately independent of the console so it can be tested (and
reused) without any user interaction.  Every mutation validates its input and
persists immediately.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Callable, Iterable, Sequence

from . import config
from .exceptions import DuplicateTaskError, TaskNotFoundError, ValidationError
from .models import Task
from .storage import TaskRepository
from .validation import (
    validate_actual_hours,
    validate_category,
    validate_description,
    validate_due_date,
    validate_estimated_hours,
    validate_priority,
    validate_status,
    validate_tags,
    validate_task_id,
    validate_title,
)

SORT_OPTIONS = ("priority", "due", "created", "title", "status")


class TaskManager:
    """High-level task operations backed by a :class:`TaskRepository`."""

    def __init__(
        self,
        repository: TaskRepository | None = None,
        *,
        today: date | None = None,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository or TaskRepository()
        self.today = today or date.today()
        self._now = now or datetime.now

    # -- queries -----------------------------------------------------------
    def load_tasks(self) -> list[Task]:
        return self.repository.load()

    def get_task(self, task_id: str) -> Task:
        wanted = validate_task_id(task_id)
        for task in self.load_tasks():
            if task.id == wanted:
                return task
        raise TaskNotFoundError(wanted)

    def list_tasks(self, sort: str = "priority") -> list[Task]:
        return self.sort_tasks(self.load_tasks(), sort)

    def sort_tasks(self, tasks: Sequence[Task], sort: str = "priority") -> list[Task]:
        if sort not in SORT_OPTIONS:
            raise ValidationError(
                f"Sort must be one of: {', '.join(SORT_OPTIONS)}."
            )
        if sort == "priority":
            return sorted(tasks, key=lambda task: task.sort_key(self.today))
        if sort == "due":
            return sorted(tasks, key=lambda task: (task.due_date, task.title.casefold()))
        if sort == "created":
            return sorted(
                tasks, key=lambda task: (task.created_at, task.id), reverse=True
            )
        if sort == "title":
            return sorted(tasks, key=lambda task: task.title.casefold())
        order = {status: index for index, status in enumerate(config.STATUSES)}
        return sorted(
            tasks,
            key=lambda task: (order.get(task.status, 99), task.sort_key(self.today)),
        )

    def search(
        self,
        *,
        keyword: str | None = None,
        category: str | None = None,
        status: str | Sequence[str] | None = None,
        priority: str | None = None,
        overdue_only: bool = False,
        tag: str | None = None,
        sort: str = "priority",
    ) -> list[Task]:
        """Filter tasks.  Blank/None filters are ignored."""
        tasks = self.load_tasks()
        if keyword:
            needle = keyword.strip().casefold()
            if needle:
                tasks = [
                    task
                    for task in tasks
                    if needle
                    in " ".join(
                        [
                            task.id,
                            task.title,
                            task.description,
                            task.category,
                            task.priority,
                            task.status,
                            " ".join(task.tags),
                        ]
                    ).casefold()
                ]
        if category:
            wanted_category = validate_category(category)
            tasks = [task for task in tasks if task.category == wanted_category]
        if status:
            wanted_statuses = (
                [validate_status(status)]
                if isinstance(status, str)
                else [validate_status(item) for item in status]
            )
            tasks = [task for task in tasks if task.status in wanted_statuses]
        if priority:
            wanted_priority = validate_priority(priority)
            tasks = [task for task in tasks if task.priority == wanted_priority]
        if overdue_only:
            tasks = [task for task in tasks if task.is_overdue(self.today)]
        if tag:
            wanted_tag = tag.strip().lower()
            tasks = [task for task in tasks if wanted_tag in task.tags]
        return self.sort_tasks(tasks, sort)

    def counts(self) -> dict[str, int]:
        tasks = self.load_tasks()
        return {
            "total": len(tasks),
            "completed": sum(task.is_completed for task in tasks),
            "pending": sum(task.status == "Pending" for task in tasks),
            "in_progress": sum(task.status == "In Progress" for task in tasks),
            "overdue": sum(task.is_overdue(self.today) for task in tasks),
        }

    def upcoming(self, days: int = config.DUE_NEXT_DAYS) -> list[Task]:
        """Open tasks due within the next ``days`` days (today included)."""
        horizon = self.today.toordinal() + days
        return sorted(
            [
                task
                for task in self.load_tasks()
                if not task.is_completed
                and self.today.toordinal() <= task.due.toordinal() <= horizon
            ],
            key=lambda task: (task.due_date, task.sort_key(self.today)),
        )

    # -- mutations ---------------------------------------------------------
    def add_task(
        self,
        *,
        title: str,
        category: str,
        priority: str,
        due_date: str,
        description: str = "",
        estimated_hours: float = 1.0,
        tags: str | Sequence[str] | None = None,
        status: str = "Pending",
    ) -> Task:
        title = validate_title(title)
        category = validate_category(category)
        priority = validate_priority(priority)
        due_date = validate_due_date(due_date)
        description = validate_description(description)
        estimated_hours = validate_estimated_hours(estimated_hours)
        tags = validate_tags(tags)
        status = validate_status(status)

        tasks = self.load_tasks()
        self._assert_unique_title(title, tasks)

        task = Task(
            id=self.repository.next_id(tasks),
            title=title,
            description=description,
            category=category,
            priority=priority,
            status=status,
            due_date=due_date,
            created_at=self._now().replace(microsecond=0).isoformat(sep=" "),
            estimated_hours=estimated_hours,
            tags=tags,
        )
        if status == "Completed":
            task.mark_completed(actual_hours=estimated_hours, when=self._now())
        tasks.append(task)
        self.repository.save(tasks)
        return task

    def update_task(self, task_id: str, **changes: object) -> Task:
        """Update one or more fields.  Unknown fields are rejected."""
        allowed = {
            "title",
            "description",
            "category",
            "priority",
            "status",
            "due_date",
            "estimated_hours",
            "actual_hours",
            "tags",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise ValidationError(f"Unknown field(s): {', '.join(sorted(unknown))}.")
        if not changes:
            raise ValidationError("No changes were supplied.")

        tasks = self.load_tasks()
        wanted = validate_task_id(task_id)
        task = next((item for item in tasks if item.id == wanted), None)
        if task is None:
            raise TaskNotFoundError(wanted)

        if "title" in changes:
            new_title = validate_title(changes["title"])
            if new_title.casefold() != task.title.casefold():
                self._assert_unique_title(new_title, tasks, ignore_id=task.id)
            task.title = new_title
        if "description" in changes:
            task.description = validate_description(changes["description"])
        if "category" in changes:
            task.category = validate_category(changes["category"])
        if "priority" in changes:
            task.priority = validate_priority(changes["priority"])
        if "due_date" in changes:
            task.due_date = validate_due_date(changes["due_date"])
        if "estimated_hours" in changes:
            task.estimated_hours = validate_estimated_hours(changes["estimated_hours"])
        if "actual_hours" in changes:
            raw_hours = changes["actual_hours"]
            task.actual_hours = (
                None if raw_hours in (None, "") else validate_actual_hours(raw_hours)
            )
        if "tags" in changes:
            task.tags = validate_tags(changes["tags"])
        if "status" in changes:
            self._set_status(task, validate_status(changes["status"]))

        self.repository.save(tasks)
        return task

    def complete_task(self, task_id: str, actual_hours: float | None = None) -> Task:
        tasks = self.load_tasks()
        wanted = validate_task_id(task_id)
        task = next((item for item in tasks if item.id == wanted), None)
        if task is None:
            raise TaskNotFoundError(wanted)
        if task.is_completed:
            raise ValidationError(f"Task {task.id} is already completed.")
        task.mark_completed(actual_hours=actual_hours, when=self._now())
        self.repository.save(tasks)
        return task

    def reopen_task(self, task_id: str) -> Task:
        tasks = self.load_tasks()
        wanted = validate_task_id(task_id)
        task = next((item for item in tasks if item.id == wanted), None)
        if task is None:
            raise TaskNotFoundError(wanted)
        if not task.is_completed:
            raise ValidationError(f"Task {task.id} is not completed yet.")
        task.reopen()
        self.repository.save(tasks)
        return task

    def delete_task(self, task_id: str) -> Task:
        tasks = self.load_tasks()
        wanted = validate_task_id(task_id)
        removed = None
        remaining: list[Task] = []
        for task in tasks:
            if task.id == wanted and removed is None:
                removed = task
            else:
                remaining.append(task)
        if removed is None:
            raise TaskNotFoundError(wanted)
        self.repository.save(remaining)
        return removed

    # -- helpers -----------------------------------------------------------
    def _assert_unique_title(
        self,
        title: str,
        tasks: Iterable[Task],
        *,
        ignore_id: str | None = None,
    ) -> None:
        needle = title.casefold()
        for task in tasks:
            if task.id == ignore_id or task.is_completed:
                continue
            if task.title.casefold() == needle:
                raise DuplicateTaskError(title)

    def _set_status(self, task: Task, status: str) -> None:
        if status == task.status:
            return
        if status == "Completed":
            task.mark_completed(actual_hours=task.actual_hours, when=self._now())
        elif task.is_completed:
            task.reopen()
            task.status = status
        else:
            task.status = status
        if status != "Completed" and task.completed_at is not None:
            task.completed_at = None


def summarize_counts(counts: dict[str, int]) -> str:
    """One-line summary used by the CLI header and reports."""
    return (
        f"{counts['total']} tasks | {counts['completed']} completed | "
        f"{counts['pending']} pending | {counts['in_progress']} in progress | "
        f"{counts['overdue']} overdue"
    )
