"""Productivity analytics powered by pandas.

The analyzer converts the task list into a tidy DataFrame with derived columns
(overdue, on-time, delay) and exposes the metrics used by the console dashboard,
the charts and the generated report.

All definitions are documented in ``docs/phase1_design.md`` so the numbers can
be defended in the viva.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import cached_property
from typing import Iterable

import pandas as pd

from . import config
from .models import Task

WEEKDAY_ORDER = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def _pct(value: float) -> str:
    return f"{value * 100:.0f}%"


class ProductivityAnalyzer:
    """Read-only analytical view over a collection of tasks."""

    def __init__(self, tasks: Iterable[Task], *, today: date | None = None) -> None:
        self.tasks = list(tasks)
        self.today = today or date.today()

    # -- dataframe ---------------------------------------------------------
    @cached_property
    def frame(self) -> pd.DataFrame:
        records = [
            {
                "id": task.id,
                "title": task.title,
                "category": task.category,
                "priority": task.priority,
                "priority_rank": config.PRIORITY_WEIGHTS.get(task.priority, 0),
                "status": task.status,
                "due_date": task.due_date,
                "created_at": task.created_at,
                "completed_at": task.completed_at,
                "estimated_hours": float(task.estimated_hours),
                "actual_hours": (
                    float(task.actual_hours) if task.actual_hours is not None else None
                ),
                "tags": ", ".join(task.tags),
            }
            for task in self.tasks
        ]
        columns = [
            "id",
            "title",
            "category",
            "priority",
            "priority_rank",
            "status",
            "due_date",
            "created_at",
            "completed_at",
            "estimated_hours",
            "actual_hours",
            "tags",
            "due_dt",
            "created_dt",
            "completed_dt",
            "is_completed",
            "is_open",
            "is_overdue",
            "delay_days",
            "on_time",
        ]
        if not records:
            return pd.DataFrame(columns=columns)

        df = pd.DataFrame(records)
        df["due_dt"] = pd.to_datetime(df["due_date"], errors="coerce").dt.normalize()
        df["created_dt"] = pd.to_datetime(df["created_at"], errors="coerce")
        df["completed_dt"] = pd.to_datetime(df["completed_at"], errors="coerce")
        df["is_completed"] = df["status"].eq("Completed")
        df["is_open"] = ~df["is_completed"]
        today_ts = pd.Timestamp(self.today)
        df["is_overdue"] = (
            df["is_open"] & df["due_dt"].notna() & (df["due_dt"] < today_ts)
        )
        df["delay_days"] = (
            df["completed_dt"].dt.normalize() - df["due_dt"]
        ).dt.days
        df["on_time"] = df["is_completed"] & (df["delay_days"] <= 0)
        df["delay_days"] = df["delay_days"].astype("Int64")
        return df

    @property
    def is_empty(self) -> bool:
        return not self.tasks

    # -- headline metrics --------------------------------------------------
    @cached_property
    def metrics(self) -> dict[str, object]:
        df = self.frame
        total = len(df)
        if total == 0:
            return {
                "total": 0,
                "completed": 0,
                "pending": 0,
                "in_progress": 0,
                "open": 0,
                "overdue": 0,
                "completion_rate": 0.0,
                "on_time_rate": 0.0,
                "avg_delay_days": 0.0,
                "avg_turnaround_days": 0.0,
                "estimated_hours": 0.0,
                "actual_hours": 0.0,
                "hours_variance": 0.0,
                "productivity_score": 0.0,
                "active_days": 0,
                "current_streak": 0,
                "best_streak": 0,
                "busiest_weekday": "n/a",
                "busiest_category": "n/a",
                "completions_last_7": 0,
                "completions_prev_7": 0,
            }

        completed = int(df["is_completed"].sum())
        completed_df = df[df["is_completed"]]
        open_df = df[df["is_open"]]
        on_time = int(df["on_time"].sum())
        delay_values = completed_df["delay_days"].dropna()
        turnaround = (
            completed_df["completed_dt"] - completed_df["created_dt"]
        ).dt.total_seconds() / 86400
        turnaround = turnaround.dropna()

        actual_sum = float(completed_df["actual_hours"].dropna().sum())
        estimated_completed = float(
            completed_df.loc[
                completed_df["actual_hours"].notna(), "estimated_hours"
            ].sum()
        )

        completed_days = self._completed_days()
        current_streak, best_streak = self._streaks(completed_days)

        weekday_counts = self._weekday_counts()
        busiest_weekday = (
            max(weekday_counts, key=weekday_counts.get) if completed else "n/a"
        )
        category_counts = completed_df["category"].value_counts()
        busiest_category = category_counts.idxmax() if not category_counts.empty else "n/a"

        today_ts = pd.Timestamp(self.today)
        last_7 = int(
            (
                completed_df["completed_dt"].notna()
                & (completed_df["completed_dt"] >= today_ts - pd.Timedelta(days=6))
            ).sum()
        )
        prev_7 = int(
            (
                completed_df["completed_dt"].notna()
                & (completed_df["completed_dt"] >= today_ts - pd.Timedelta(days=13))
                & (completed_df["completed_dt"] < today_ts - pd.Timedelta(days=6))
            ).sum()
        )

        return {
            "total": total,
            "completed": completed,
            "pending": int((df["status"] == "Pending").sum()),
            "in_progress": int((df["status"] == "In Progress").sum()),
            "open": int(len(open_df)),
            "overdue": int(open_df["is_overdue"].sum()),
            "completion_rate": completed / total,
            "on_time_rate": (on_time / completed) if completed else 0.0,
            "avg_delay_days": float(delay_values.mean()) if len(delay_values) else 0.0,
            "avg_turnaround_days": (
                float(turnaround.mean()) if len(turnaround) else 0.0
            ),
            "estimated_hours": float(df["estimated_hours"].sum()),
            "actual_hours": actual_sum,
            "hours_variance": actual_sum - estimated_completed,
            "productivity_score": self.score["score"],
            "active_days": len(completed_days),
            "current_streak": current_streak,
            "best_streak": best_streak,
            "busiest_weekday": busiest_weekday,
            "busiest_category": busiest_category,
            "completions_last_7": last_7,
            "completions_prev_7": prev_7,
        }

    @cached_property
    def score(self) -> dict[str, object]:
        """Weighted productivity score for the trailing configured window.

        ``score = 100 * (0.5 * completion + 0.3 * punctuality + 0.2 * consistency)``
        where completion is completed/relevant, punctuality is on-time/completed
        and consistency is active days / window days.
        """
        df = self.frame
        days = config.SCORE_WINDOW_DAYS
        start = pd.Timestamp(self.today - timedelta(days=days - 1))
        end = pd.Timestamp(self.today)

        if df.empty:
            return {
                "score": 0.0,
                "window_days": days,
                "relevant": 0,
                "completed": 0,
                "on_time": 0,
                "completion": 0.0,
                "punctuality": 0.0,
                "consistency": 0.0,
            }

        window = df[df["due_dt"].notna() & (df["due_dt"] >= start) & (df["due_dt"] <= end)]
        relevant = len(window)
        completed = int(window["is_completed"].sum())
        on_time = int(window["on_time"].sum())
        active_days = window.loc[window["is_completed"], "completed_dt"].dt.normalize().nunique()

        completion = completed / relevant if relevant else 0.0
        punctuality = on_time / completed if completed else 0.0
        consistency = min(1.0, active_days / days)
        score = round(100 * (0.5 * completion + 0.3 * punctuality + 0.2 * consistency), 1)

        return {
            "score": score,
            "window_days": days,
            "relevant": relevant,
            "completed": completed,
            "on_time": on_time,
            "completion": completion,
            "punctuality": punctuality,
            "consistency": consistency,
        }

    # -- grouped summaries -------------------------------------------------
    @cached_property
    def category_summary(self) -> pd.DataFrame:
        rows = []
        for category in config.CATEGORIES:
            subset = self.frame[self.frame["category"] == category]
            total = len(subset)
            if total == 0:
                continue
            completed = int(subset["is_completed"].sum())
            delay = subset.loc[subset["is_completed"], "delay_days"].dropna()
            rows.append(
                {
                    "category": category,
                    "total": total,
                    "completed": completed,
                    "pending": int((subset["status"] == "Pending").sum()),
                    "in_progress": int((subset["status"] == "In Progress").sum()),
                    "overdue": int(subset["is_overdue"].sum()),
                    "completion_rate": completed / total,
                    "on_time_rate": (
                        int(subset["on_time"].sum()) / completed if completed else 0.0
                    ),
                    "estimated_hours": float(subset["estimated_hours"].sum()),
                    "actual_hours": float(
                        subset.loc[subset["is_completed"], "actual_hours"]
                        .dropna()
                        .sum()
                    ),
                    "avg_delay_days": float(delay.mean()) if len(delay) else 0.0,
                }
            )
        return pd.DataFrame(rows)

    @cached_property
    def priority_summary(self) -> pd.DataFrame:
        rows = []
        for priority in config.PRIORITIES:
            subset = self.frame[self.frame["priority"] == priority]
            total = len(subset)
            if total == 0:
                continue
            completed = int(subset["is_completed"].sum())
            rows.append(
                {
                    "priority": priority,
                    "total": total,
                    "completed": completed,
                    "pending": int((subset["status"] == "Pending").sum()),
                    "in_progress": int((subset["status"] == "In Progress").sum()),
                    "overdue": int(subset["is_overdue"].sum()),
                    "completion_rate": completed / total,
                }
            )
        return pd.DataFrame(rows)

    @cached_property
    def status_summary(self) -> pd.DataFrame:
        rows = []
        for status in config.STATUSES:
            rows.append(
                {"status": status, "count": int((self.frame["status"] == status).sum())}
            )
        return pd.DataFrame(rows)

    def weekly_series(self, weeks: int = config.TREND_WEEKS) -> pd.DataFrame:
        """Completed and created counts per calendar week (Monday start)."""
        today = self.today
        current_monday = today - timedelta(days=today.weekday())
        rows = []
        for offset in range(weeks - 1, -1, -1):
            start = current_monday - timedelta(weeks=offset)
            end = start + timedelta(days=6)
            start_ts = pd.Timestamp(start)
            end_ts = pd.Timestamp(end) + pd.Timedelta(hours=23, minutes=59, seconds=59)
            completed = 0
            created = 0
            if not self.frame.empty:
                completed = int(
                    (
                        self.frame["completed_dt"].notna()
                        & (self.frame["completed_dt"] >= start_ts)
                        & (self.frame["completed_dt"] <= end_ts)
                    ).sum()
                )
                created = int(
                    (
                        self.frame["created_dt"].notna()
                        & (self.frame["created_dt"] >= start_ts)
                        & (self.frame["created_dt"] <= end_ts)
                    ).sum()
                )
            rows.append(
                {
                    "week_start": pd.Timestamp(start),
                    "label": start.strftime("%d %b"),
                    "completed": completed,
                    "created": created,
                }
            )
        return pd.DataFrame(rows)

    def daily_series(self, days: int = 30) -> pd.DataFrame:
        """Completed counts for the last ``days`` days (zero-filled)."""
        rows = []
        for offset in range(days - 1, -1, -1):
            day = self.today - timedelta(days=offset)
            count = 0
            if not self.frame.empty:
                count = int(
                    (self.frame["completed_dt"].dt.normalize() == pd.Timestamp(day)).sum()
                )
            rows.append({"date": pd.Timestamp(day), "completed": count})
        return pd.DataFrame(rows)

    def due_load(self, days: int = config.DUE_NEXT_DAYS) -> pd.DataFrame:
        """Open tasks due in the next ``days`` days, one row per day."""
        rows = []
        for offset in range(days):
            day = self.today + timedelta(days=offset)
            count = 0
            if not self.frame.empty:
                count = int(
                    (self.frame["is_open"] & (self.frame["due_dt"] == pd.Timestamp(day))).sum()
                )
            rows.append({"date": pd.Timestamp(day), "due": count})
        return pd.DataFrame(rows)

    # -- helpers -----------------------------------------------------------
    def _completed_days(self) -> list[date]:
        if self.frame.empty:
            return []
        datetimes = self.frame.loc[self.frame["is_completed"], "completed_dt"].dropna()
        return sorted({stamp.date() for stamp in datetimes})

    def _streaks(self, completed_days: list[date]) -> tuple[int, int]:
        if not completed_days:
            return 0, 0
        day_set = set(completed_days)
        cursor = self.today
        if cursor not in day_set:
            cursor -= timedelta(days=1)
        current = 0
        while cursor in day_set:
            current += 1
            cursor -= timedelta(days=1)

        best = 1
        run = 1
        for previous, current_day in zip(completed_days, completed_days[1:]):
            if (current_day - previous).days == 1:
                run += 1
                best = max(best, run)
            else:
                run = 1
        return current, best

    def _weekday_counts(self) -> dict[str, int]:
        counts = {name: 0 for name in WEEKDAY_ORDER}
        if self.frame.empty:
            return counts
        completed = self.frame[self.frame["is_completed"]]
        for stamp in completed["completed_dt"].dropna():
            counts[WEEKDAY_ORDER[stamp.dayofweek]] += 1
        return counts

    def weekday_summary(self) -> pd.DataFrame:
        counts = self._weekday_counts()
        return pd.DataFrame(
            [{"weekday": name, "completed": counts[name]} for name in WEEKDAY_ORDER]
        )

    # -- written insights --------------------------------------------------
    @cached_property
    def insights(self) -> list[str]:
        """Rule-based, data-driven sentences for the dashboard and report."""
        if self.is_empty:
            return [
                "No tasks stored yet. Add a task or seed the demo dataset to unlock insights."
            ]

        m = self.metrics
        s = self.score
        lines: list[str] = []

        rate = float(m["completion_rate"])
        if rate >= 0.8:
            lines.append(
                f"Strong throughput: {_pct(rate)} of all tasks are complete "
                f"({m['completed']} of {m['total']})."
            )
        elif rate >= 0.6:
            lines.append(
                f"Solid progress: {_pct(rate)} completion rate — closing the remaining "
                f"{m['open']} open tasks would move you into the top band."
            )
        else:
            lines.append(
                f"Completion rate is {_pct(rate)}; {m['open']} tasks are still open, "
                "so focus on finishing before adding new work."
            )

        if int(m["overdue"]):
            overdue_df = self.frame[self.frame["is_overdue"]].sort_values("due_dt")
            oldest = overdue_df.iloc[0]
            age = (self.today - oldest["due_dt"].date()).days
            lines.append(
                f"{m['overdue']} task(s) are overdue; the oldest is "
                f"'{oldest['title']}' at {age} day(s) past due."
            )
        else:
            lines.append("No overdue tasks — your deadlines are fully under control.")

        punc = float(m["on_time_rate"])
        if m["completed"]:
            lines.append(
                f"{_pct(punc)} of completed tasks met their due date, with an average "
                f"completion delay of {float(m['avg_delay_days']):+.1f} day(s)."
            )

        weekday = str(m["busiest_weekday"])
        if weekday != "n/a":
            counts = self._weekday_counts()
            lines.append(
                f"{weekday} is your most productive day "
                f"({counts[weekday]} completions in the recorded period)."
            )

        category_summary = self.category_summary
        if not category_summary.empty:
            eligible = category_summary[category_summary["total"] >= 3]
            if not eligible.empty:
                best = eligible.sort_values(
                    ["completion_rate", "completed"], ascending=False
                ).iloc[0]
                lines.append(
                    f"{best['category']} is your most reliable category: "
                    f"{int(best['completed'])} of {int(best['total'])} tasks completed "
                    f"({_pct(float(best['completion_rate']))})."
                )

        completed_with_actuals = self.frame[
            self.frame["is_completed"] & self.frame["actual_hours"].notna()
        ]
        if len(completed_with_actuals) >= 3:
            variance = (
                completed_with_actuals["actual_hours"]
                - completed_with_actuals["estimated_hours"]
            ).mean()
            if variance > 0.3:
                lines.append(
                    f"Tasks run {variance:.1f} h over estimate on average — add buffer "
                    "time when planning similar work."
                )
            elif variance < -0.3:
                lines.append(
                    f"You finish {abs(variance):.1f} h under estimate on average; "
                    "your estimates are conservative."
                )
            else:
                lines.append(
                    f"Estimation accuracy is good: actual hours differ from estimates "
                    f"by only {variance:+.1f} h on average."
                )

        last_7 = int(m["completions_last_7"])
        prev_7 = int(m["completions_prev_7"])
        if prev_7:
            change = (last_7 - prev_7) / prev_7
            direction = "up" if change >= 0 else "down"
            lines.append(
                f"Completion momentum is {direction} {abs(change) * 100:.0f}% "
                f"week over week ({last_7} vs {prev_7} tasks)."
            )
        else:
            lines.append(
                f"{last_7} task(s) completed in the last 7 days; no comparison week available."
            )

        if int(m["current_streak"]) >= 2:
            lines.append(
                f"You are on a {m['current_streak']}-day completion streak "
                f"(personal best: {m['best_streak']} days)."
            )

        upcoming = int(self.due_load()["due"].sum())
        lines.append(
            f"{upcoming} open task(s) are due in the next {config.DUE_NEXT_DAYS} days; "
            f"your productivity score is {s['score']}/100."
        )
        return lines
