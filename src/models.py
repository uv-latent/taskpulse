"""Task domain model.

A single :class:`Task` dataclass is the source of truth for one record.  All
business calculations that only need one task (overdue status, dynamic priority
score, delay) live here so they can be reused by the CLI, analytics and charts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from . import config
from .exceptions import StorageError, ValidationError
from .validation import (
    iso_now,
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


def _parse_date(value: str) -> date:
    return datetime.strptime(value, config.DATE_FORMAT).date()


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value))
    except ValueError as exc:
        raise StorageError(f"Invalid timestamp in data file: '{value}'.") from exc


@dataclass
class Task:
    """One productivity task.

    Dates are stored as ISO strings so that the JSON file stays human readable;
    helper properties expose them as :class:`datetime.date` objects.
    """

    id: str
    title: str
    category: str
    priority: str
    status: str
    due_date: str
    created_at: str
    estimated_hours: float = 1.0
    description: str = ""
    completed_at: str | None = None
    actual_hours: float | None = None
    tags: list[str] = field(default_factory=list)

    # -- dates -------------------------------------------------------------
    @property
    def due(self) -> date:
        return _parse_date(self.due_date)

    @property
    def created(self) -> datetime:
        parsed = _parse_timestamp(self.created_at)
        return parsed or datetime.now()

    @property
    def completed(self) -> datetime | None:
        return _parse_timestamp(self.completed_at)

    # -- state -------------------------------------------------------------
    @property
    def is_completed(self) -> bool:
        return self.status == "Completed"

    def is_overdue(self, today: date | None = None) -> bool:
        today = today or date.today()
        return not self.is_completed and self.due < today

    def days_overdue(self, today: date | None = None) -> int:
        today = today or date.today()
        return max(0, (today - self.due).days) if self.is_overdue(today) else 0

    def days_until_due(self, today: date | None = None) -> int:
        today = today or date.today()
        return (self.due - today).days

    def delay_days(self) -> int | None:
        """Signed days between due date and completion (positive = late)."""
        completed = self.completed
        if completed is None:
            return None
        return (completed.date() - self.due).days

    # -- prioritisation ----------------------------------------------------
    def priority_score(self, today: date | None = None) -> int:
        """Dynamic score: base priority plus urgency boosts.

        Overdue tasks get ``OVERDUE_BONUS``; tasks due within
        ``DUE_SOON_DAYS`` get ``DUE_SOON_BONUS``.  The formula is documented in
        ``docs/phase1_design.md``.
        """
        today = today or date.today()
        score = config.PRIORITY_WEIGHTS.get(self.priority, 0)
        if self.is_completed:
            return score
        if self.is_overdue(today):
            score += config.OVERDUE_BONUS
        elif 0 <= self.days_until_due(today) <= config.DUE_SOON_DAYS:
            score += config.DUE_SOON_BONUS
        return score

    def sort_key(self, today: date | None = None) -> tuple[int, str, str]:
        """Highest score first, then earliest due date, then title."""
        return (-self.priority_score(today), self.due_date, self.title.casefold())

    def status_flags(self, today: date | None = None) -> list[str]:
        flags: list[str] = []
        if self.is_completed:
            delay = self.delay_days()
            if delay is not None and delay > 0:
                flags.append(f"LATE +{delay}d")
            else:
                flags.append("ON TIME")
        elif self.is_overdue(today):
            flags.append(f"OVERDUE {self.days_overdue(today)}d")
        else:
            days = self.days_until_due(today)
            if days == 0:
                flags.append("DUE TODAY")
            elif days <= config.DUE_SOON_DAYS:
                flags.append(f"DUE IN {days}d")
        return flags

    # -- mutations ---------------------------------------------------------
    def mark_completed(
        self,
        *,
        actual_hours: float | None = None,
        when: datetime | None = None,
    ) -> None:
        if self.is_completed:
            raise ValidationError("Task is already completed.")
        self.status = "Completed"
        self.completed_at = (when or datetime.now()).replace(microsecond=0).isoformat(
            sep=" "
        )
        if actual_hours is not None:
            self.actual_hours = validate_actual_hours(actual_hours)

    def reopen(self) -> None:
        self.status = "Pending"
        self.completed_at = None

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "priority": self.priority,
            "status": self.status,
            "due_date": self.due_date,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "estimated_hours": round(float(self.estimated_hours), 2),
            "actual_hours": (
                round(float(self.actual_hours), 2)
                if self.actual_hours is not None
                else None
            ),
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "Task":
        """Rebuild a task from stored JSON, validating every field."""
        if not isinstance(payload, dict):
            raise StorageError("Each task record must be a JSON object.")
        required = ("id", "title", "category", "priority", "status", "due_date")
        missing = [key for key in required if key not in payload]
        if missing:
            raise StorageError(f"Task record is missing fields: {', '.join(missing)}.")

        try:
            task = cls(
                id=validate_task_id(payload["id"]),
                title=validate_title(payload["title"]),
                category=validate_category(payload["category"]),
                priority=validate_priority(payload["priority"]),
                status=validate_status(payload["status"]),
                due_date=validate_due_date(payload["due_date"]),
                created_at=payload.get("created_at") or iso_now(),
                estimated_hours=validate_estimated_hours(
                    payload.get("estimated_hours", 1.0)
                ),
                description=validate_description(payload.get("description", "")),
                completed_at=payload.get("completed_at") or None,
                actual_hours=(
                    validate_actual_hours(payload["actual_hours"])
                    if payload.get("actual_hours") is not None
                    else None
                ),
                tags=validate_tags(payload.get("tags", [])),
            )
        except ValidationError as exc:
            raise StorageError(
                f"Task '{payload.get('id', '?')}' in the data file is invalid: {exc}"
            ) from exc

        _parse_timestamp(task.created_at)
        _parse_timestamp(task.completed_at)
        if task.status == "Completed" and not task.completed_at:
            raise StorageError(
                f"Task '{task.id}' is completed but has no completed_at timestamp."
            )
        return task
