"""CLI wiring tests: menu loop, add-task flow and table formatting."""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from src import ui
from src.cli import TaskPulseCLI
from src.exceptions import ValidationError
from tests.helpers import TempAppTestCase


class TableFormattingTests(unittest.TestCase):
    def test_render_table_contains_headers_and_values(self) -> None:
        table = ui.render_table(["ID", "Title"], [["TSK-0001", "Read notes"]])
        self.assertIn("ID", table)
        self.assertIn("TSK-0001", table)
        self.assertIn("Read notes", table)
        self.assertIn("---", table)

    def test_render_table_truncates_long_values(self) -> None:
        table = ui.render_table(
            ["Title"], [["x" * 50]], widths=[10]
        )
        self.assertIn("...", table)
        self.assertTrue(all(len(line) <= 10 for line in table.splitlines()[2:]))

    def test_truncate_short_text_unchanged(self) -> None:
        self.assertEqual(ui.truncate("abc", 10), "abc")

    def test_truncate_very_narrow_width(self) -> None:
        self.assertEqual(ui.truncate("abcdef", 2), "ab")

    def test_wrap_respects_width(self) -> None:
        lines = ui.wrap("one two three four five six", width=10)
        self.assertTrue(all(len(line) <= 10 for line in lines))
        self.assertGreater(len(lines), 1)

    def test_right_alignment(self) -> None:
        table = ui.render_table(["N"], [["7"]], aligns=["r"])
        value_line = table.splitlines()[2]
        self.assertTrue(value_line.endswith("7"))


class CliFlowTests(TempAppTestCase):
    def run_cli(self, inputs: list[str]) -> tuple[int, str]:
        cli = TaskPulseCLI(self.manager, reports_dir=self.tmp_path / "reports", color=False)
        buffer = io.StringIO()
        with patch("builtins.input", side_effect=inputs), redirect_stdout(buffer):
            code = cli.run()
        return code, buffer.getvalue()

    def test_exit_immediately(self) -> None:
        code, output = self.run_cli(["0"])
        self.assertEqual(code, 0)
        self.assertIn("TASKPULSE", output)

    def test_invalid_menu_option_then_exit(self) -> None:
        code, output = self.run_cli(["Z", "0"])
        self.assertEqual(code, 0)
        self.assertIn("Invalid option", output)

    def test_add_task_flow_persists_record(self) -> None:
        code, output = self.run_cli(
            ["1", "Prepare test plan", "", "1", "1", "", "2", "qa, test", "0"]
        )
        self.assertEqual(code, 0)
        self.assertIn("TSK-0001 added", output)
        tasks = self.manager.load_tasks()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].title, "Prepare test plan")
        self.assertEqual(tasks[0].category, "Study")
        self.assertEqual(tasks[0].priority, "High")
        self.assertEqual(tasks[0].estimated_hours, 2.0)
        self.assertEqual(tasks[0].tags, ["qa", "test"])

    def test_invalid_add_input_reprompts(self) -> None:
        code, output = self.run_cli(
            ["1", "ab", "Valid title", "", "1", "1", "", "", "", "0"]
        )
        self.assertEqual(code, 0)
        self.assertIn("at least 3 characters", output)
        self.assertEqual(len(self.manager.load_tasks()), 1)

    def test_complete_task_flow(self) -> None:
        task = self.add_task(title="Finish the essay")
        code, output = self.run_cli(["4", task.id, "2.5", "0"])
        self.assertEqual(code, 0)
        self.assertIn("completed", output.lower())
        self.assertTrue(self.manager.get_task(task.id).is_completed)
        self.assertEqual(self.manager.get_task(task.id).actual_hours, 2.5)

    def test_delete_requires_confirmation(self) -> None:
        task = self.add_task(title="Temporary task")
        code, output = self.run_cli(["6", task.id, "n", "0"])
        self.assertEqual(code, 0)
        self.assertIn("cancelled", output.lower())
        self.assertEqual(len(self.manager.load_tasks()), 1)

    def test_analytics_menu_renders_dashboard(self) -> None:
        self.add_task(title="Analyse me")
        code, output = self.run_cli(["7", "0"])
        self.assertEqual(code, 0)
        self.assertIn("PRODUCTIVITY OVERVIEW", output)
        self.assertIn("INSIGHTS", output)

    def test_export_csv_menu(self) -> None:
        self.add_task(title="Export me")
        code, output = self.run_cli(["9", "0"])
        self.assertEqual(code, 0)
        self.assertIn("CSV snapshot", output)
        self.assertTrue((self.tmp_path / "tasks_export.csv").exists())

    def test_unknown_task_id_shows_error_without_crashing(self) -> None:
        self.add_task(title="Existing task")
        code, output = self.run_cli(["4", "TSK-0099", "0"])
        self.assertEqual(code, 0)
        self.assertIn("No task found", output)


class ValidationLoopTests(TempAppTestCase):
    def test_choose_rejects_out_of_range_number(self) -> None:
        cli = TaskPulseCLI(self.manager, color=False)
        buffer = io.StringIO()
        with patch("builtins.input", side_effect=["9", "1"]), redirect_stdout(buffer):
            value = cli._choose("Category", ("Study", "Work"))
        self.assertEqual(value, "Study")
        self.assertIn("between 1 and 2", buffer.getvalue())

    def test_ask_valid_returns_parsed_value(self) -> None:
        cli = TaskPulseCLI(self.manager, color=False)
        with patch("builtins.input", side_effect=["2.5"]):
            self.assertEqual(cli._ask_valid("Hours", lambda value: float(value)), 2.5)

    def test_ask_valid_recovers_from_validation_error(self) -> None:
        cli = TaskPulseCLI(self.manager, color=False)
        calls = {"count": 0}

        def validator(value: str) -> str:
            calls["count"] += 1
            if calls["count"] == 1:
                raise ValidationError("try again")
            return value

        with patch("builtins.input", side_effect=["bad", "good"]):
            self.assertEqual(cli._ask_valid("Value", validator), "good")


if __name__ == "__main__":
    unittest.main()
