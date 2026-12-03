"""Tests for the pandas analytics layer and generated insights."""

from __future__ import annotations

import unittest
from datetime import timedelta

from src.analytics import ProductivityAnalyzer
from src.config import SCORE_WINDOW_DAYS
from tests.helpers import TODAY, make_task


def build_dataset() -> list:
    created = "2026-06-01 09:00:00"
    return [
        make_task(
            "TSK-0001",
            title="Revise algebra",
            category="Study",
            priority="High",
            due_date="2026-06-10",
            status="Completed",
            completed_at="2026-06-10 17:00:00",
            estimated_hours=2.0,
            actual_hours=2.0,
            created_at=created,
        ),
        make_task(
            "TSK-0002",
            title="Send client report",
            category="Work",
            priority="Medium",
            due_date="2026-06-05",
            status="Completed",
            completed_at="2026-06-08 17:00:00",
            estimated_hours=1.0,
            actual_hours=3.0,
            created_at=created,
        ),
        make_task(
            "TSK-0003",
            title="Book dentist",
            category="Health",
            priority="High",
            due_date="2026-06-01",
            estimated_hours=1.0,
            created_at=created,
        ),
        make_task(
            "TSK-0004",
            title="Plan the week",
            category="Personal",
            priority="Low",
            due_date="2026-06-15",
            estimated_hours=0.5,
            created_at=created,
        ),
        make_task(
            "TSK-0005",
            title="Compare broadband",
            category="Finance",
            priority="Low",
            due_date="2026-06-20",
            estimated_hours=0.5,
            created_at=created,
        ),
        make_task(
            "TSK-0006",
            title="Review pull request",
            category="Errands",
            priority="Medium",
            status="In Progress",
            due_date="2026-06-25",
            estimated_hours=1.5,
            created_at=created,
        ),
        make_task(
            "TSK-0007",
            title="Finish chapter",
            category="Study",
            priority="Medium",
            due_date="2026-06-12",
            status="Completed",
            completed_at="2026-06-15 09:00:00",
            estimated_hours=2.0,
            actual_hours=1.0,
            created_at=created,
        ),
    ]


class MetricsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = ProductivityAnalyzer(build_dataset(), today=TODAY)

    def test_totals_and_status_counts(self) -> None:
        m = self.analyzer.metrics
        self.assertEqual(m["total"], 7)
        self.assertEqual(m["completed"], 3)
        self.assertEqual(m["pending"], 3)
        self.assertEqual(m["in_progress"], 1)
        self.assertEqual(m["open"], 4)

    def test_completion_rate(self) -> None:
        self.assertAlmostEqual(self.analyzer.metrics["completion_rate"], 3 / 7)

    def test_overdue_excludes_completed(self) -> None:
        self.assertEqual(self.analyzer.metrics["overdue"], 1)

    def test_on_time_rate(self) -> None:
        self.assertAlmostEqual(self.analyzer.metrics["on_time_rate"], 1 / 3)

    def test_average_delay(self) -> None:
        self.assertAlmostEqual(self.analyzer.metrics["avg_delay_days"], 2.0)

    def test_effort_totals_and_variance(self) -> None:
        m = self.analyzer.metrics
        self.assertAlmostEqual(m["estimated_hours"], 8.5)
        self.assertAlmostEqual(m["actual_hours"], 6.0)
        self.assertAlmostEqual(m["hours_variance"], 1.0)

    def test_busiest_weekday(self) -> None:
        # Mon 8 Jun, Wed 10 Jun and Mon 15 Jun each have one completion.
        self.assertIn(self.analyzer.metrics["busiest_weekday"], {"Monday", "Wednesday"})

    def test_streaks(self) -> None:
        m = self.analyzer.metrics
        self.assertEqual(m["current_streak"], 1)
        self.assertEqual(m["best_streak"], 1)


class SummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = ProductivityAnalyzer(build_dataset(), today=TODAY)

    def test_category_summary(self) -> None:
        summary = self.analyzer.category_summary.set_index("category")
        self.assertEqual(int(summary.loc["Study", "total"]), 2)
        self.assertEqual(int(summary.loc["Study", "completed"]), 2)
        self.assertAlmostEqual(float(summary.loc["Study", "completion_rate"]), 1.0)
        self.assertEqual(int(summary.loc["Health", "overdue"]), 1)

    def test_category_summary_skips_categories_without_tasks(self) -> None:
        analyzer = ProductivityAnalyzer(
            [make_task("TSK-0001", category="Study", due_date="2026-06-20")],
            today=TODAY,
        )
        self.assertEqual(list(analyzer.category_summary["category"]), ["Study"])

    def test_priority_summary(self) -> None:
        summary = self.analyzer.priority_summary.set_index("priority")
        self.assertEqual(int(summary.loc["High", "total"]), 2)
        self.assertEqual(int(summary.loc["High", "completed"]), 1)
        self.assertEqual(int(summary.loc["Low", "total"]), 2)

    def test_status_summary(self) -> None:
        summary = self.analyzer.status_summary.set_index("status")["count"]
        self.assertEqual(int(summary["Completed"]), 3)
        self.assertEqual(int(summary["Pending"]), 3)
        self.assertEqual(int(summary["In Progress"]), 1)

    def test_weekly_series_has_full_window(self) -> None:
        weekly = self.analyzer.weekly_series(weeks=8)
        self.assertEqual(len(weekly), 8)
        self.assertEqual(int(weekly["completed"].sum()), 3)

    def test_current_week_counts_completions(self) -> None:
        weekly = self.analyzer.weekly_series(weeks=2)
        self.assertEqual(int(weekly.iloc[-1]["completed"]), 1)
        self.assertEqual(int(weekly.iloc[-2]["completed"]), 2)

    def test_daily_series_is_zero_filled(self) -> None:
        daily = self.analyzer.daily_series(days=10)
        self.assertEqual(len(daily), 10)
        self.assertEqual(int(daily.iloc[-1]["date"].day), 15)
        self.assertEqual(int(daily["completed"].sum()), 3)

    def test_due_load(self) -> None:
        load = self.analyzer.due_load()
        self.assertEqual(int(load["due"].sum()), 2)

    def test_weekday_summary_covers_every_day(self) -> None:
        self.assertEqual(len(self.analyzer.weekday_summary()), 7)


class ScoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = ProductivityAnalyzer(build_dataset(), today=TODAY)

    def test_score_matches_documented_formula(self) -> None:
        components = self.analyzer.score
        expected = round(
            100
            * (
                0.5 * components["completion"]
                + 0.3 * components["punctuality"]
                + 0.2 * components["consistency"]
            ),
            1,
        )
        self.assertEqual(components["score"], expected)

    def test_score_is_within_bounds(self) -> None:
        self.assertGreaterEqual(self.analyzer.score["score"], 0)
        self.assertLessEqual(self.analyzer.score["score"], 100)

    def test_score_window_is_configured(self) -> None:
        self.assertEqual(self.analyzer.score["window_days"], SCORE_WINDOW_DAYS)

    def test_relevant_counts_window_tasks(self) -> None:
        components = self.analyzer.score
        # Tasks due after "today" are outside the completed-performance window.
        self.assertEqual(components["relevant"], 5)
        self.assertEqual(components["completed"], 3)


class EmptyDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analyzer = ProductivityAnalyzer([], today=TODAY)

    def test_metrics_are_zero(self) -> None:
        m = self.analyzer.metrics
        for key in ("total", "completed", "pending", "overdue", "active_days"):
            self.assertEqual(m[key], 0)
        self.assertEqual(m["completion_rate"], 0.0)
        self.assertEqual(m["busiest_weekday"], "n/a")

    def test_score_is_zero(self) -> None:
        self.assertEqual(self.analyzer.score["score"], 0.0)

    def test_summaries_are_empty(self) -> None:
        self.assertTrue(self.analyzer.category_summary.empty)
        self.assertTrue(self.analyzer.priority_summary.empty)

    def test_insight_explains_empty_state(self) -> None:
        self.assertEqual(len(self.analyzer.insights), 1)
        self.assertIn("No tasks", self.analyzer.insights[0])

    def test_weekly_series_is_zero_filled(self) -> None:
        weekly = self.analyzer.weekly_series(weeks=4)
        self.assertEqual(len(weekly), 4)
        self.assertEqual(int(weekly["completed"].sum()), 0)

    def test_daily_series_is_zero_filled(self) -> None:
        self.assertEqual(int(self.analyzer.daily_series(days=7)["completed"].sum()), 0)


class InsightTests(unittest.TestCase):
    def test_overdue_insight_is_generated(self) -> None:
        analyzer = ProductivityAnalyzer(build_dataset(), today=TODAY)
        joined = " ".join(analyzer.insights)
        self.assertIn("overdue", joined)

    def test_insights_mention_score(self) -> None:
        analyzer = ProductivityAnalyzer(build_dataset(), today=TODAY)
        self.assertTrue(any("/100" in line for line in analyzer.insights))

    def test_clean_dataset_reports_no_overdue(self) -> None:
        tasks = [
            make_task(
                "TSK-0001",
                due_date=(TODAY + timedelta(days=2)).isoformat(),
            )
        ]
        analyzer = ProductivityAnalyzer(tasks, today=TODAY)
        self.assertTrue(any("No overdue" in line for line in analyzer.insights))


if __name__ == "__main__":
    unittest.main()
