"""Interactive console interface for TaskPulse.

The CLI is intentionally thin: it collects input, delegates to
:class:`~src.task_manager.TaskManager`, and formats the result.  Validation and
persistence live in their own modules so the interface can be tested indirectly
through those layers.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from . import config, demo_data, ui
from .analytics import ProductivityAnalyzer
from .charts import generate_all
from .exceptions import TaskPulseError, ValidationError
from .models import Task
from .report import render_console_dashboard, write_markdown_report
from .task_manager import TaskManager, summarize_counts
from .validation import (
    parse_choice_number,
    parse_yes_no,
    validate_actual_hours,
    validate_description,
    validate_due_date,
    validate_estimated_hours,
    validate_tags,
    validate_task_id,
    validate_title,
)

TABLE_WIDTHS = [8, 32, 9, 8, 11, 10, 5, 14]
TABLE_HEADERS = ["ID", "Title", "Category", "Priority", "Status", "Due", "Est", "Flags"]
TABLE_ALIGNS = ["l", "l", "l", "l", "l", "l", "r", "l"]

MENU = """
 TASKS                              ANALYSIS
  1  Add task                        7  Productivity dashboard
  2  View / search tasks             8  Generate charts & report
  3  Update task                     9  Export CSV
  4  Complete a task
  5  Reopen a task                   DATA
  6  Delete a task                   S  Seed demo data
                                     R  Reset all data
  0  Exit
"""


class TaskPulseCLI:
    """Menu-driven front end."""

    def __init__(
        self,
        manager: TaskManager,
        *,
        reports_dir: Path | str = config.REPORTS_DIR,
        color: bool = True,
    ) -> None:
        self.manager = manager
        self.reports_dir = Path(reports_dir)
        self.today = manager.today
        ui.enable_ansi(color)
        ui.configure_stdout()

    # -- entry point -------------------------------------------------------
    def run(self) -> int:
        try:
            self._show_banner()
            while True:
                print(MENU)
                choice = self._input("Select an option").upper()
                if choice in {"0", "Q", "QUIT", "EXIT"}:
                    break
                handlers = {
                    "1": self.add_task,
                    "2": self.view_tasks,
                    "3": self.update_task,
                    "4": self.complete_task,
                    "5": self.reopen_task,
                    "6": self.delete_task,
                    "7": self.show_analytics,
                    "8": self.generate_reports,
                    "9": self.export_csv,
                    "S": self.seed_demo,
                    "R": self.reset_data,
                }
                handler = handlers.get(choice)
                if handler is None:
                    self._error("Invalid option. Choose 0-9, S or R.")
                    continue
                try:
                    handler()
                except (TaskPulseError, ValueError) as exc:
                    self._error(str(exc))
                print()
        except (KeyboardInterrupt, EOFError):
            print()
            self._info("Session ended. Your tasks are saved.")
        return 0

    # -- actions -----------------------------------------------------------
    def add_task(self) -> None:
        self._section("ADD TASK")
        title = self._ask_valid("Title", validate_title)
        description = self._ask_valid(
            "Description (optional)", validate_description, default=""
        )
        category = self._choose("Category", config.CATEGORIES)
        priority = self._choose("Priority", config.PRIORITIES)
        default_due = (self.today + timedelta(days=7)).isoformat()
        due_date = self._ask_valid(
            f"Due date ({config.DATE_INPUT_HINT})",
            validate_due_date,
            default=default_due,
        )
        estimated_hours = self._ask_valid(
            "Estimated hours (0.25-24)", validate_estimated_hours, default="1.0"
        )
        tags = self._ask_valid(
            "Tags (comma separated, optional)", validate_tags, default=""
        )

        task = self.manager.add_task(
            title=title,
            description=description,
            category=category,
            priority=priority,
            due_date=due_date,
            estimated_hours=estimated_hours,
            tags=tags,
        )
        self._success(f"Task {task.id} added.")
        self._show_task(task)

    def view_tasks(self) -> None:
        self._section("VIEW / SEARCH TASKS")
        print("Press Enter to skip any filter.")
        keyword = self._input("Keyword (title, tag, description)", default="")
        category = self._choose(
            "Category", config.CATEGORIES, allow_blank=True, default=""
        )
        status = self._choose(
            "Status", config.STATUSES, allow_blank=True, default=""
        )
        priority = self._choose(
            "Priority", config.PRIORITIES, allow_blank=True, default=""
        )
        overdue_raw = self._input("Overdue only? (y/N)", default="n")
        overdue_only = parse_yes_no(overdue_raw, default=False)
        sort = self._choose(
            "Sort by", ("priority", "due", "created", "title", "status"), default="1"
        )

        tasks = self.manager.search(
            keyword=keyword,
            category=category,
            status=status,
            priority=priority,
            overdue_only=overdue_only,
            sort=sort or "priority",
        )
        if not tasks:
            self._info("No tasks match those filters.")
            return
        print()
        self._print_tasks(tasks)
        total = len(self.manager.load_tasks())
        print(f"\nShowing {len(tasks)} of {total} task(s).")

    def update_task(self) -> None:
        self._section("UPDATE TASK")
        task_id = self._ask_valid("Task ID (e.g. TSK-0001)", validate_task_id)
        task = self.manager.get_task(task_id)
        self._show_task(task)

        fields = {
            "1": ("title", "Title", validate_title),
            "2": ("description", "Description", validate_description),
            "3": ("category", None, None),
            "4": ("priority", None, None),
            "5": ("due_date", "Due date (YYYY-MM-DD)", validate_due_date),
            "6": ("estimated_hours", "Estimated hours", validate_estimated_hours),
            "7": ("tags", "Tags (comma separated)", validate_tags),
            "8": ("status", None, None),
        }
        print("\nWhich field do you want to change?")
        print("  1) Title        2) Description   3) Category   4) Priority")
        print("  5) Due date     6) Est. hours    7) Tags       8) Status   0) Cancel")
        choice = self._input("Field", default="0")
        if choice == "0":
            self._info("No changes made.")
            return
        if choice not in fields:
            self._error("Invalid field choice.")
            return

        field, label, validator = fields[choice]
        if field == "category":
            value = self._choose("Category", config.CATEGORIES, default=task.category)
        elif field == "priority":
            value = self._choose("Priority", config.PRIORITIES, default=task.priority)
        elif field == "status":
            value = self._choose("Status", config.STATUSES, default=task.status)
        else:
            default = getattr(task, field)
            if isinstance(default, list):
                default = ", ".join(default)
            if default is None:
                default = ""
            value = self._ask_valid(
                label or field.replace("_", " ").title(),
                validator,
                default=str(default),
            )
        updated = self.manager.update_task(task_id, **{field: value})
        self._success(f"Task {updated.id} updated.")
        self._show_task(updated)

    def complete_task(self) -> None:
        self._section("COMPLETE TASK")
        open_tasks = [
            task for task in self.manager.list_tasks() if not task.is_completed
        ]
        if not open_tasks:
            self._info("Every task is already completed. Add a new one first.")
            return
        self._print_tasks(open_tasks[:10])
        if len(open_tasks) > 10:
            print(f"... and {len(open_tasks) - 10} more open task(s).")

        task_id = self._ask_valid("Task ID to complete", validate_task_id)
        task = self.manager.get_task(task_id)
        default_hours = f"{task.estimated_hours:g}"
        actual = self._ask_valid(
            "Actual hours spent", validate_actual_hours, default=default_hours
        )
        completed = self.manager.complete_task(task_id, actual_hours=actual)
        self._success(f"Task {completed.id} completed.")
        delay = completed.delay_days() or 0
        if delay > 0:
            self._warn(f"Finished {delay} day(s) after the due date.")
        else:
            self._success("Finished on time — nice work.")
        self._show_task(completed)

    def reopen_task(self) -> None:
        self._section("REOPEN TASK")
        task_id = self._ask_valid("Task ID to reopen", validate_task_id)
        task = self.manager.reopen_task(task_id)
        self._success(f"Task {task.id} reopened as Pending.")
        self._show_task(task)

    def delete_task(self) -> None:
        self._section("DELETE TASK")
        task_id = self._ask_valid("Task ID to delete", validate_task_id)
        task = self.manager.get_task(task_id)
        self._show_task(task)
        answer = self._input(f"Delete '{task.title}' permanently? (y/N)", default="n")
        if not parse_yes_no(answer, default=False):
            self._info("Deletion cancelled.")
            return
        removed = self.manager.delete_task(task_id)
        self._success(f"Task {removed.id} deleted.")

    def show_analytics(self) -> None:
        self._section("PRODUCTIVITY DASHBOARD")
        tasks = self.manager.load_tasks()
        analyzer = ProductivityAnalyzer(tasks, today=self.today)
        print(render_console_dashboard(analyzer))
        upcoming = self.manager.upcoming()
        if upcoming:
            print()
            print(ui.paint(f"DUE IN THE NEXT {config.DUE_NEXT_DAYS} DAYS", "bold"))
            self._print_tasks(upcoming)

    def generate_reports(self) -> None:
        self._section("GENERATE CHARTS & REPORT")
        tasks = self.manager.load_tasks()
        if not tasks:
            self._warn("There are no tasks yet — charts will show empty states.")
        analyzer = ProductivityAnalyzer(tasks, today=self.today)
        charts = generate_all(analyzer, self.reports_dir)
        report = write_markdown_report(
            analyzer, charts, self.reports_dir / "productivity_report.md"
        )
        self._success(f"Generated {len(charts)} charts in {self._display(self.reports_dir)}.")
        for key, path in charts.items():
            print(f"   - {key:<10} {self._display(path)}")
        self._success(f"Markdown report: {self._display(report)}")

    def export_csv(self) -> None:
        self._section("EXPORT CSV")
        target = self.manager.repository.export_csv()
        self._success(f"CSV snapshot written to {self._display(target)}")

    def seed_demo(self) -> None:
        self._section("SEED DEMO DATA")
        tasks = self.manager.load_tasks()
        if tasks:
            answer = self._input(
                f"This replaces the current {len(tasks)} task(s). Continue? (y/N)",
                default="n",
            )
            if not parse_yes_no(answer, default=False):
                self._info("Seeding cancelled.")
                return
        seeded = demo_data.seed_demo(self.manager.repository, force=True, today=self.today)
        self._success(
            f"Loaded {len(seeded)} demo tasks covering roughly 12 weeks of activity."
        )
        self._show_banner()

    def reset_data(self) -> None:
        self._section("RESET ALL DATA")
        answer = self._input(
            "Delete every stored task? Backups are kept in data/backups. (y/N)",
            default="n",
        )
        if not parse_yes_no(answer, default=False):
            self._info("Reset cancelled.")
            return
        self.manager.repository.save([])
        self._success("All tasks removed. The store is now empty.")
        self._show_banner()

    # -- presentation ------------------------------------------------------
    def _show_banner(self) -> None:
        counts = self.manager.counts()
        print()
        print(ui.rule(74, "="))
        print(
            ui.paint(
                f"  {config.APP_NAME.upper()} v{config.VERSION}  -  {config.TAGLINE}",
                "bold",
            )
        )
        print(
            f"  Data: {self.manager.repository.path}    "
            f"{self.today.strftime('%a, %d %b %Y')}"
        )
        print(ui.rule(74, "="))
        print(f"  {summarize_counts(counts)}")
        print(ui.rule(74, "="))

    def _print_tasks(self, tasks: list[Task]) -> None:
        rows = []
        for task in tasks:
            rows.append(
                [
                    task.id,
                    task.title,
                    task.category,
                    task.priority,
                    task.status,
                    task.due_date,
                    f"{task.estimated_hours:g}",
                    " ".join(task.status_flags(self.today)),
                ]
            )
        print(
            ui.render_table(
                TABLE_HEADERS,
                rows,
                aligns=TABLE_ALIGNS,
                widths=TABLE_WIDTHS,
            )
        )

    def _show_task(self, task: Task) -> None:
        delay = task.delay_days()
        if task.is_completed:
            timing = (
                f"completed {task.completed_at} "
                f"({'+' if (delay or 0) > 0 else ''}{delay}d vs due)"
            )
        elif task.is_overdue(self.today):
            timing = f"OVERDUE by {task.days_overdue(self.today)} day(s)"
        else:
            days = task.days_until_due(self.today)
            timing = "due today" if days == 0 else f"due in {days} day(s)"

        print()
        print(ui.rule())
        print(f"  {task.id}  {task.title}")
        print(ui.rule())
        fields = [
            ("Category", task.category),
            ("Priority", f"{task.priority} (dynamic score {task.priority_score(self.today)})"),
            ("Status", task.status),
            ("Due date", f"{task.due_date}  ({timing})"),
            ("Estimated", f"{task.estimated_hours:g} h"),
            (
                "Actual",
                f"{task.actual_hours:g} h" if task.actual_hours is not None else "-",
            ),
            ("Tags", ", ".join(task.tags) if task.tags else "-"),
            ("Created", task.created_at),
            ("Description", task.description or "-"),
        ]
        for label, value in fields:
            print(f"  {label:<12} {value}")
        print(ui.rule())

    # -- input helpers -----------------------------------------------------
    def _input(self, prompt: str, default: str | None = None) -> str:
        suffix = f" [{default}]" if default not in (None, "") else ""
        try:
            raw = input(f"{prompt}{suffix}: ").strip()
        except EOFError:
            raise
        if not raw and default is not None:
            return str(default)
        return raw

    def _ask_valid(self, prompt: str, validator, *, default: str | None = None):
        while True:
            raw = self._input(prompt, default)
            try:
                return validator(raw)
            except ValidationError as exc:
                self._error(str(exc))

    def _choose(
        self,
        label: str,
        choices: tuple[str, ...],
        *,
        allow_blank: bool = False,
        default: str | None = None,
    ) -> str | None:
        options = "  ".join(f"{i}) {name}" for i, name in enumerate(choices, start=1))
        print(f"{label}: {options}")
        while True:
            if allow_blank:
                raw = self._input("Choice (number or name, blank = any)", default="")
            else:
                raw = self._input("Choice", default=default)
            try:
                return parse_choice_number(raw, choices, allow_blank=allow_blank)
            except ValidationError as exc:
                self._error(str(exc))

    # -- messages ----------------------------------------------------------
    def _display(self, path: Path) -> str:
        try:
            return str(Path(path).resolve().relative_to(config.BASE_DIR.resolve()))
        except ValueError:
            return str(path)

    def _section(self, title: str) -> None:
        print()
        print(ui.paint(f"-- {title} " + "-" * max(0, 66 - len(title)), "blue"))

    def _success(self, message: str) -> None:
        print(ui.paint(f"[OK] {message}", "green"))

    def _info(self, message: str) -> None:
        print(f"[i] {message}")

    def _warn(self, message: str) -> None:
        print(ui.paint(f"[!] {message}", "yellow"))

    def _error(self, message: str) -> None:
        print(ui.paint(f"[X] {message}", "red"))


def launch(
    manager: TaskManager,
    *,
    reports_dir: Path | str = config.REPORTS_DIR,
    color: bool = True,
) -> int:
    return TaskPulseCLI(manager, reports_dir=reports_dir, color=color).run()
