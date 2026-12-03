"""Deterministic demo dataset used for analytics, screenshots and grading.

The generator is seeded so the *shape* of the data (completion rate, overdue
tasks, estimation errors) is always the same; only the calendar dates shift to
stay relative to "today".  That keeps the charts meaningful whenever the project
is opened.
"""

from __future__ import annotations

import random
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path

from . import config
from .models import Task
from .storage import TaskRepository

# (title, category, priority, due offset in days, estimated hours, status,
#  completion delay in days, actual hours, tags)
_DEMO_SPECS: list[tuple[str, str, str, int, float, str, int | None, float | None, list[str]]] = [
    ("Revise linear algebra notes", "Study", "High", -45, 2.0, "Completed", 0, 2.5, ["math", "exam"]),
    ("Complete Python assignment 3", "Study", "High", -42, 3.0, "Completed", -1, 2.5, ["python"]),
    ("Read Chapter 6 - Data Structures", "Study", "Medium", -40, 1.5, "Completed", 1, 2.0, ["reading"]),
    ("Practice 20 SQL queries", "Study", "Medium", -38, 1.0, "Completed", 0, 1.0, ["sql", "practice"]),
    ("Watch statistics lecture recording", "Study", "Low", -35, 1.0, "Completed", 2, 1.25, ["lecture"]),
    ("Prepare for DBMS quiz", "Study", "High", -31, 2.5, "Completed", 0, 3.0, ["dbms", "quiz"]),
    ("Summarize ML research paper", "Study", "Medium", -28, 2.0, "Completed", 3, 2.75, ["ml", "reading"]),
    ("Build revision timetable", "Study", "Low", -24, 0.5, "Completed", 0, 0.5, ["planning"]),
    ("Solve 10 recursion problems", "Study", "High", -20, 2.0, "Completed", 0, 1.75, ["python"]),
    ("Revise operating systems notes", "Study", "Medium", -14, 2.0, "Completed", 2, 2.5, ["os", "exam"]),
    ("Finish data visualization tutorial", "Study", "Low", -9, 1.5, "Completed", 0, 1.5, ["pandas"]),
    ("Write project synopsis draft", "Study", "High", 3, 2.0, "In Progress", None, None, ["report"]),
    ("Practice aptitude questions", "Study", "Medium", 6, 1.0, "Pending", None, None, ["practice"]),
    ("Submit weekly project status report", "Work", "High", -44, 1.0, "Completed", 0, 1.0, ["report"]),
    ("Fix login page validation bug", "Work", "High", -41, 2.0, "Completed", 1, 2.5, ["bug", "frontend"]),
    ("Prepare client demo slides", "Work", "High", -36, 3.0, "Completed", -2, 2.5, ["client", "slides"]),
    ("Review pull request #42", "Work", "Medium", -33, 1.0, "Completed", 0, 0.75, ["review"]),
    ("Update API documentation", "Work", "Low", -29, 2.0, "Completed", 4, 3.0, ["docs"]),
    ("Refactor payment module", "Work", "High", -25, 4.0, "Completed", 0, 4.5, ["backend"]),
    ("Plan sprint 12 backlog", "Work", "Medium", -18, 1.5, "Completed", -1, 1.25, ["planning"]),
    ("Reply to internship emails", "Work", "Low", -12, 0.5, "Completed", 0, 0.5, ["email"]),
    ("Deploy staging build", "Work", "High", -5, 2.0, "Completed", 1, 2.0, ["devops"]),
    ("Fix invoice rounding issue", "Work", "High", -2, 3.0, "In Progress", None, None, ["bug", "finance"]),
    ("Write unit tests for auth module", "Work", "Medium", 5, 3.0, "Pending", None, None, ["testing"]),
    ("Renew library books", "Personal", "Low", -39, 0.5, "Completed", 0, 0.5, ["library"]),
    ("Plan weekend trip", "Personal", "Medium", -30, 1.0, "Completed", -2, 1.0, ["travel"]),
    ("Call insurance provider", "Personal", "High", -22, 0.5, "Completed", 5, 0.75, ["calls"]),
    ("Organize study desk", "Personal", "Low", -16, 1.0, "Completed", 0, 1.0, ["home"]),
    ("Buy groceries for the week", "Personal", "Medium", -7, 1.0, "Completed", 0, 1.25, ["shopping"]),
    ("Back up laptop photos", "Personal", "Low", -1, 1.0, "Pending", None, None, ["backup"]),
    ("Morning run - 5 km", "Health", "Medium", -43, 0.75, "Completed", 0, 0.75, ["fitness"]),
    ("Book dentist appointment", "Health", "High", -37, 0.25, "Completed", 1, 0.25, ["appointment"]),
    ("Meal prep for three days", "Health", "Medium", -27, 1.5, "Completed", 0, 2.0, ["food"]),
    ("Sleep before 11 pm for 5 days", "Health", "Low", -19, 5.0, "Completed", 2, 4.5, ["sleep"]),
    ("Yoga session", "Health", "Low", -11, 0.75, "Completed", 0, 0.75, ["fitness"]),
    ("Schedule eye check-up", "Health", "Medium", -3, 0.5, "Pending", None, None, ["appointment"]),
    ("Pay electricity bill", "Finance", "High", -34, 0.25, "Completed", 0, 0.25, ["bills"]),
    ("Review monthly budget", "Finance", "Medium", -23, 1.0, "Completed", -1, 0.75, ["budget"]),
    ("File tuition fee receipt", "Finance", "Medium", -15, 0.5, "Completed", 3, 0.5, ["documents"]),
    ("Compare broadband plans", "Finance", "Low", -4, 1.0, "Pending", None, None, ["research"]),
    ("Collect parcel from courier", "Errands", "Medium", -32, 0.5, "Completed", 1, 0.5, ["pickup"]),
    ("Print lab manual", "Errands", "Low", -21, 0.5, "Completed", 0, 0.5, ["printing"]),
    ("Get ID card renewed", "Errands", "High", -10, 1.5, "Completed", 2, 2.0, ["documents"]),
    ("Drop documents at office", "Errands", "Medium", -6, 0.5, "Pending", None, None, ["documents"]),
    ("Evening walk", "Health", "Low", -2, 0.5, "Completed", 1, 0.5, ["fitness"]),
    ("Revise class notes before quiz", "Study", "High", -1, 1.5, "Completed", 0, 1.25, ["revision"]),
    ("Send weekly status update", "Work", "Medium", 0, 0.5, "Completed", 0, 0.5, ["report"]),
    ("Pick up prescription", "Errands", "High", 1, 0.5, "Pending", None, None, ["health"]),
    ("Return borrowed projector", "Errands", "Medium", 8, 0.5, "Pending", None, None, ["return"]),
    ("Prepare monthly progress review", "Work", "High", 11, 2.5, "Pending", None, None, ["report"]),
]


def build_demo_tasks(today: date | None = None) -> list[Task]:
    """Create the demo task list with dates relative to ``today``."""
    today = today or date.today()
    rng = random.Random(2026)
    tasks: list[Task] = []

    for index, spec in enumerate(_DEMO_SPECS, start=1):
        (
            title,
            category,
            priority,
            due_offset,
            estimated,
            status,
            delay,
            actual,
            tags,
        ) = spec
        due_date = today + timedelta(days=due_offset)
        created = due_date - timedelta(days=rng.randint(3, 10))
        if created > today:
            created = today
        created_at = datetime(created.year, created.month, created.day, 9, 0)

        completed_at: datetime | None = None
        actual_hours: float | None = None
        if status == "Completed":
            completed_date = due_date + timedelta(days=delay or 0)
            if completed_date > today:
                completed_date = today
            completed_hour = 8 if completed_date == today else 18
            completed_at = datetime(
                completed_date.year,
                completed_date.month,
                completed_date.day,
                completed_hour,
                30,
            )
            actual_hours = float(actual or estimated)

        task = Task(
            id=f"TSK-{index:04d}",
            title=title,
            description="",
            category=category,
            priority=priority,
            status=status,
            due_date=due_date.isoformat(),
            created_at=created_at.isoformat(sep=" "),
            completed_at=completed_at.isoformat(sep=" ") if completed_at else None,
            estimated_hours=float(estimated),
            actual_hours=actual_hours,
            tags=list(tags),
        )
        task.description = _DESCRIPTIONS.get(title, "")
        tasks.append(task)
    return tasks


_DESCRIPTIONS: dict[str, str] = {
    "Complete Python assignment 3": "Functions, file handling and exception handling exercises.",
    "Prepare client demo slides": "Focus on the analytics dashboard and export workflow.",
    "Refactor payment module": "Split the gateway adapter and add retry handling.",
    "Prepare for DBMS quiz": "Normalisation, joins and transaction isolation levels.",
    "Write project synopsis draft": "Problem statement, scope and module breakdown for review.",
    "Fix invoice rounding issue": "Reproduce with the sample ledger, then patch the tax calculation.",
    "Plan weekend trip": "Compare two budget options and confirm transport.",
    "Schedule eye check-up": "Prefer a Saturday morning slot.",
    "Compare broadband plans": "Check speed, data cap and installation fees.",
    "Prepare monthly progress review": "Summarise completed tasks and blockers for the mentor.",
}


def seed_demo(
    repository: TaskRepository,
    *,
    force: bool = False,
    today: date | None = None,
) -> list[Task]:
    """Write the demo dataset to ``repository``.

    Raises ``FileExistsError`` when a store already exists and ``force`` is
    false, so the caller can ask for confirmation.
    """
    if repository.exists and not force:
        raise FileExistsError(
            f"{repository.path.name} already exists. Use force=True to overwrite."
        )
    tasks = build_demo_tasks(today)
    repository.save(tasks)
    # Keep a pristine copy for graders who want to inspect the raw sample.
    if repository.path.resolve() == config.TASKS_FILE.resolve():
        sample = config.SAMPLE_TASKS_FILE
        sample.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repository.path, sample)
    return tasks


def sample_path() -> Path:
    return config.SAMPLE_TASKS_FILE
