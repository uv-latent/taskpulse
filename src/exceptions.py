"""Custom exception hierarchy for TaskPulse.

Using dedicated exception types lets the CLI show friendly messages while the
tests assert on precise failure modes.
"""

from __future__ import annotations


class TaskPulseError(Exception):
    """Base class for every error raised deliberately by TaskPulse."""


class ValidationError(TaskPulseError):
    """Raised when user input fails a business rule."""


class TaskNotFoundError(TaskPulseError):
    """Raised when a task id does not exist in the store."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        super().__init__(f"No task found with id '{task_id}'.")


class DuplicateTaskError(TaskPulseError):
    """Raised when an active task with the same title already exists."""

    def __init__(self, title: str) -> None:
        self.title = title
        super().__init__(f"An active task titled '{title}' already exists.")


class StorageError(TaskPulseError):
    """Raised when the data file cannot be read or written."""


class EmptyDatasetError(TaskPulseError):
    """Raised when an analysis or chart needs data but none is available."""
