"""Tests for JSON persistence, backups, recovery and CSV export."""

from __future__ import annotations

import csv
import json
import unittest
from datetime import timedelta

from src.storage import TaskRepository
from tests.helpers import TODAY, TempAppTestCase, make_task


class SaveAndLoadTests(TempAppTestCase):
    def test_missing_file_returns_empty_list(self) -> None:
        missing = TaskRepository(self.tmp_path / "nothing.json")
        self.assertEqual(missing.load(), [])

    def test_save_creates_file_and_round_trips(self) -> None:
        tasks = [make_task("TSK-0001"), make_task("TSK-0002", title="Second task")]
        self.repo.save(tasks)
        self.assertTrue(self.repo.path.exists())
        loaded = self.repo.load()
        self.assertEqual([task.id for task in loaded], ["TSK-0001", "TSK-0002"])
        self.assertEqual(loaded, tasks)

    def test_metadata_tracks_next_id(self) -> None:
        self.repo.save([make_task("TSK-0007")])
        payload = json.loads(self.repo.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["meta"]["next_id"], "TSK-0008")
        self.assertEqual(payload["meta"]["task_count"], 1)

    def test_empty_file_is_treated_as_empty(self) -> None:
        self.repo.path.write_text("   ", encoding="utf-8")
        self.assertEqual(self.repo.load(), [])

    def test_no_temp_files_left_behind(self) -> None:
        self.repo.save([make_task()])
        leftovers = list(self.tmp_path.glob(".tasks-*.tmp"))
        self.assertEqual(leftovers, [])

    def test_saved_json_is_human_readable(self) -> None:
        self.repo.save([make_task(title="Readable record")])
        text = self.repo.path.read_text(encoding="utf-8")
        self.assertIn('\n  "tasks": [', text)
        self.assertIn("Readable record", text)

    def test_creates_nested_directories(self) -> None:
        nested = TaskRepository(self.tmp_path / "deep" / "folder" / "tasks.json")
        nested.save([make_task()])
        self.assertTrue(nested.path.exists())


class BackupTests(TempAppTestCase):
    def test_second_save_creates_backup(self) -> None:
        self.repo.save([make_task()])
        self.repo.save([make_task(), make_task("TSK-0002", title="Another task")])
        backups = list(self.repo.backup_dir.glob("tasks_*.json"))
        self.assertEqual(len(backups), 1)
        payload = json.loads(backups[0].read_text(encoding="utf-8"))
        self.assertEqual(len(payload["tasks"]), 1)

    def test_backups_are_pruned(self) -> None:
        repo = TaskRepository(
            self.tmp_path / "tasks.json",
            backup_dir=self.tmp_path / "backups",
            max_backups=2,
        )
        repo.save([make_task()])
        for index in range(2, 5):
            repo.save([make_task(f"TSK-{number:04d}") for number in range(1, index + 1)])
        backups = list(repo.backup_dir.glob("tasks_*.json"))
        self.assertEqual(len(backups), 2)

    def test_missing_backup_directory_is_ignored(self) -> None:
        repo = TaskRepository(
            self.tmp_path / "tasks.json", backup_dir=self.tmp_path / "no-backups"
        )
        repo.save([make_task()])
        self.assertTrue(repo.path.exists())


class CorruptionRecoveryTests(TempAppTestCase):
    def test_corrupt_file_recovers_from_backup(self) -> None:
        self.repo.save([make_task("TSK-0001", title="Keep me")])
        self.repo.save(
            [
                make_task("TSK-0001", title="Keep me"),
                make_task("TSK-0002", title="Second record"),
            ]
        )
        self.repo.path.write_text("{ this is not json", encoding="utf-8")

        recovered = self.repo.load()

        self.assertEqual([task.id for task in recovered], ["TSK-0001"])
        quarantined = list(self.tmp_path.glob("tasks.corrupt-*.json"))
        self.assertEqual(len(quarantined), 1)
        self.assertTrue(json.loads(self.repo.path.read_text(encoding="utf-8")))

    def test_corrupt_file_without_backup_returns_empty(self) -> None:
        self.repo.path.write_text("broken", encoding="utf-8")
        self.assertEqual(self.repo.load(), [])
        self.assertEqual(len(list(self.tmp_path.glob("tasks.corrupt-*.json"))), 1)

    def test_unexpected_root_type_triggers_recovery(self) -> None:
        self.repo.path.write_text('"just a string"', encoding="utf-8")
        self.assertEqual(self.repo.load(), [])
        self.assertEqual(len(list(self.tmp_path.glob("tasks.corrupt-*.json"))), 1)

    def test_invalid_task_record_is_skipped(self) -> None:
        payload = {
            "meta": {"version": 1},
            "tasks": [
                make_task("TSK-0001").to_dict(),
                {"id": "not-a-real-id", "title": "x"},
            ],
        }
        self.repo.path.write_text(json.dumps(payload), encoding="utf-8")
        loaded = self.repo.load()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].id, "TSK-0001")

    def test_legacy_bare_list_is_supported(self) -> None:
        self.repo.path.write_text(
            json.dumps([make_task("TSK-0001").to_dict()]), encoding="utf-8"
        )
        self.assertEqual(len(self.repo.load()), 1)


class CsvExportTests(TempAppTestCase):
    def test_export_writes_expected_columns(self) -> None:
        overdue = make_task(
            "TSK-0001",
            title="Late essay",
            due_date=(TODAY - timedelta(days=2)).isoformat(),
        )
        done = make_task(
            "TSK-0002",
            title="Done task",
            status="Completed",
            completed_at="2026-06-14 10:00:00",
            actual_hours=1.5,
        )
        target = self.repo.export_csv([overdue, done], self.tmp_path / "out.csv")
        with target.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["title"], "Late essay")
        self.assertEqual(rows[0]["overdue"], "yes")
        self.assertEqual(rows[1]["actual_hours"], "1.5")
        self.assertIn("delay_days", rows[0])

    def test_save_refreshes_csv_snapshot(self) -> None:
        self.repo.save([make_task(title="CSV snapshot")])
        csv_path = self.tmp_path / "tasks_export.csv"
        self.assertTrue(csv_path.exists())
        self.assertIn("CSV snapshot", csv_path.read_text(encoding="utf-8-sig"))

    def test_exports_empty_dataset_with_header_only(self) -> None:
        target = self.repo.export_csv([], self.tmp_path / "empty.csv")
        lines = target.read_text(encoding="utf-8-sig").strip().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("id,title"))


class IdGenerationTests(unittest.TestCase):
    def test_empty_list_starts_at_one(self) -> None:
        self.assertEqual(TaskRepository.next_id([]), "TSK-0001")

    def test_uses_highest_existing_id(self) -> None:
        tasks = [make_task("TSK-0003"), make_task("TSK-0011"), make_task("TSK-0007")]
        self.assertEqual(TaskRepository.next_id(tasks), "TSK-0012")


if __name__ == "__main__":
    unittest.main()
