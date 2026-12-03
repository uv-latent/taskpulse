"""TaskPulse — Task & Productivity Insights System.

Single entry point for the interactive console application and the
non-interactive reporting mode.

Examples
--------
    python main.py                  # interactive application
    python main.py --seed           # (re)load the demo dataset
    python main.py --report         # analyse, write charts + Markdown report
    python main.py --data-dir demo  # use an alternative data folder
"""

from __future__ import annotations

import argparse
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src import config, demo_data, ui
from src.analytics import ProductivityAnalyzer
from src.charts import generate_all
from src.cli import launch
from src.exceptions import TaskPulseError
from src.report import render_console_dashboard, write_markdown_report
from src.storage import TaskRepository
from src.task_manager import TaskManager

logger = logging.getLogger("taskpulse")


# ---------------------------------------------------------------------------
# Setup helpers
# ---------------------------------------------------------------------------
def setup_logging(verbose: bool = False) -> None:
    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        config.LOGS_DIR / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    )
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.addHandler(handler)
    if verbose:
        console = logging.StreamHandler(sys.stderr)
        console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        root.addHandler(console)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskpulse",
        description=f"{config.APP_NAME} v{config.VERSION} — {config.TAGLINE}",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="folder containing tasks.json (default: ./data)",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        help="folder for generated charts and report (default: ./reports)",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="load the demo dataset (prompts before overwriting)",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="delete all stored tasks (prompts before deleting)",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="non-interactive analysis: print dashboard, write charts and report",
    )
    parser.add_argument(
        "--yes", action="store_true", help="skip confirmation prompts for --seed/--reset"
    )
    parser.add_argument("--no-color", action="store_true", help="disable ANSI colours")
    parser.add_argument("--verbose", action="store_true", help="verbose logging")
    parser.add_argument("--version", action="version", version=f"%(prog)s {config.VERSION}")
    return parser


def confirm(question: str, *, assume_yes: bool) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        print(
            f"{question} No interactive terminal detected; "
            "re-run with --yes to confirm.",
            file=sys.stderr,
        )
        return False
    try:
        return input(f"{question} [y/N]: ").strip().lower() in {"y", "yes"}
    except EOFError:
        return False


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(config.BASE_DIR.resolve()))
    except ValueError:
        return str(path)


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging(args.verbose)
    ui.configure_stdout()

    global_reports = (
        Path(args.reports_dir) if args.reports_dir else config.REPORTS_DIR
    )

    if args.data_dir:
        data_path = Path(args.data_dir) / "tasks.json"
        repository = TaskRepository(data_path, today=None)
    else:
        repository = TaskRepository(today=None)

    manager = TaskManager(repository)

    try:
        if args.reset:
            if not confirm("Delete every stored task?", assume_yes=args.yes):
                print("Reset cancelled.")
                return 1
            repository.save([])
            print(f"All tasks removed from {relative(repository.path)}.")
            return 0

        if args.seed:
            if repository.exists and not confirm(
                f"Replace the current data file at {relative(repository.path)}?",
                assume_yes=args.yes,
            ):
                print("Seeding cancelled.")
                return 1
            tasks = demo_data.seed_demo(repository, force=True)
            print(f"Seeded {len(tasks)} demo tasks into {relative(repository.path)}.")
            return 0

        if args.report:
            return run_report(manager, global_reports)

        return run_interactive(manager, global_reports, args.no_color)
    except TaskPulseError as exc:
        logger.exception("TaskPulse error")
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\nInterrupted. Your tasks are saved.")
        return 130
    except Exception as exc:  # pragma: no cover - last-resort safety net
        logger.exception("Unexpected failure")
        print(f"Unexpected error: {exc}", file=sys.stderr)
        print("See logs/app.log for details.", file=sys.stderr)
        return 2


def run_interactive(manager: TaskManager, reports_dir: Path, no_color: bool) -> int:
    if not manager.repository.exists:
        print(
            f"No data file found at {relative(manager.repository.path)}. "
            "Loading the demo dataset so you can explore immediately."
        )
        demo_data.seed_demo(manager.repository, force=True)
    return launch(manager, reports_dir=reports_dir, color=not no_color)


def run_report(manager: TaskManager, reports_dir: Path) -> int:
    tasks = manager.load_tasks()
    if not tasks:
        print(
            "No tasks found. Run 'python main.py --seed' first, or add tasks "
            "interactively.",
            file=sys.stderr,
        )
        return 1
    analyzer = ProductivityAnalyzer(tasks, today=manager.today)
    print(render_console_dashboard(analyzer))
    print()

    charts = generate_all(analyzer, reports_dir)
    report = write_markdown_report(
        analyzer, charts, reports_dir / "productivity_report.md"
    )
    csv_path = manager.repository.export_csv(tasks)
    for key, path in charts.items():
        print(f"chart [{key:<9}] -> {relative(path)}")
    print(f"report           -> {relative(report)}")
    print(f"csv              -> {relative(csv_path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
