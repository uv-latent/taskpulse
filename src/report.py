"""Console dashboard and Markdown report generation.

``render_console_dashboard`` is reused by the interactive CLI and by the
non-interactive ``python main.py --report`` mode, so console evidence and the
submitted report always show the same numbers.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from . import config, ui
from .analytics import ProductivityAnalyzer, _pct


def render_console_dashboard(analyzer: ProductivityAnalyzer) -> str:
    """Build the text dashboard printed by menu option 6 and ``--report``."""
    m = analyzer.metrics
    s = analyzer.score
    lines: list[str] = []

    lines.append(ui.paint("PRODUCTIVITY OVERVIEW", "bold"))
    lines.append(f"As of {analyzer.today.strftime('%d %b %Y')}  |  {m['total']} tasks tracked")
    lines.append(ui.rule())

    kpis = [
        ("Completed", f"{m['completed']}/{m['total']}  ({_pct(float(m['completion_rate']))})"),
        ("Open tasks", f"{m['open']}  ({m['pending']} pending, {m['in_progress']} in progress)"),
        ("Overdue", f"{m['overdue']}"),
        ("On-time completions", _pct(float(m['on_time_rate']))),
        ("Average delay", f"{float(m['avg_delay_days']):+.1f} day(s)"),
        ("Avg. turnaround", f"{float(m['avg_turnaround_days']):.1f} day(s)"),
        (
            "Effort (estimate / actual)",
            f"{float(m['estimated_hours']):.1f} h / {float(m['actual_hours']):.1f} h",
        ),
        (
            "Estimation variance",
            f"{float(m['hours_variance']):+.1f} h",
        ),
        ("Current streak", f"{m['current_streak']} day(s)  (best {m['best_streak']})"),
        ("Busiest weekday", f"{m['busiest_weekday']}"),
    ]
    for label, value in kpis:
        lines.append(f"  {label:<28} {value}")

    lines.append("")
    lines.append(ui.paint(f"PRODUCTIVITY SCORE  {s['score']}/100", "bold"))
    lines.append(
        f"  window: last {s['window_days']} days by due date  |  "
        f"{s['completed']}/{s['relevant']} relevant tasks completed"
    )
    components = [
        ("Completion", float(s["completion"]), 0.50),
        ("Punctuality", float(s["punctuality"]), 0.30),
        ("Consistency", float(s["consistency"]), 0.20),
    ]
    for label, value, weight in components:
        lines.append(
            f"    {label:<12} {_pct(value):>4}  x {int(weight * 100)}%"
        )

    lines.append("")
    lines.append(ui.paint("INSIGHTS", "bold"))
    for insight in analyzer.insights:
        wrapped = ui.wrap(insight, 88)
        lines.append(f"  - {wrapped[0]}")
        lines.extend(f"    {part}" for part in wrapped[1:])

    category = analyzer.category_summary
    if not category.empty:
        rows = [
            [
                str(row.category),
                str(int(row.total)),
                str(int(row.completed)),
                str(int(row.total - row.completed)),
                str(int(row.overdue)),
                _pct(float(row.completion_rate)),
                f"{row.estimated_hours:.1f}",
                f"{row.actual_hours:.1f}",
            ]
            for row in category.itertuples()
        ]
        lines.append("")
        lines.append(ui.paint("CATEGORY BREAKDOWN", "bold"))
        lines.append(
            ui.render_table(
                ["Category", "Total", "Done", "Open", "Late", "Rate", "Est h", "Act h"],
                rows,
                aligns=["l", "r", "r", "r", "r", "r", "r", "r"],
            )
        )

    weekly = analyzer.weekly_series(weeks=8)
    if int(weekly["completed"].sum()):
        rows = [
            [
                row.label,
                str(int(row.completed)),
                str(int(row.created)),
                str(int(row.completed) - int(row.created)),
            ]
            for row in weekly.itertuples()
        ]
        lines.append("")
        lines.append(ui.paint("WEEKLY TREND (last 8 weeks)", "bold"))
        lines.append(
            ui.render_table(
                ["Week of", "Completed", "Created", "Net"],
                rows,
                aligns=["l", "r", "r", "r"],
            )
        )

    return "\n".join(lines)


def _markdown_table(headers: list[str], rows: list[list[str]], aligns: list[str]) -> str:
    def fmt(cell: str, align: str) -> str:
        if align == "r":
            return cell.rjust(6)
        if align == "c":
            return cell.center(6)
        return cell

    lines = ["| " + " | ".join(headers) + " |"]
    alignment = {"l": ":---", "r": "---:", "c": ":---:"}
    lines.append("| " + " | ".join(alignment[a] for a in aligns) + " |")
    for row in rows:
        lines.append("| " + " | ".join(fmt(str(cell), a) for cell, a in zip(row, aligns)) + " |")
    return "\n".join(lines)


def build_markdown_report(
    analyzer: ProductivityAnalyzer,
    chart_files: dict[str, Path],
    *,
    generated_at: datetime | None = None,
) -> str:
    """Create the full Markdown report with tables and chart embeds."""
    m = analyzer.metrics
    s = analyzer.score
    stamp = (generated_at or datetime.now()).strftime("%d %B %Y, %H:%M")
    lines: list[str] = []

    lines.append("# TaskPulse — Productivity Report")
    lines.append("")
    lines.append(
        f"*Generated on {stamp} · {m['total']} tasks · analysis window ending "
        f"{analyzer.today.strftime('%d %B %Y')}*"
    )
    lines.append("")
    lines.append("## 1. Executive summary")
    lines.append("")
    lines.append(
        f"> **Productivity score: {s['score']}/100** — "
        f"{m['completed']} of {m['total']} tasks completed "
        f"({_pct(float(m['completion_rate']))}), "
        f"{m['overdue']} overdue right now."
    )
    lines.append("")
    for insight in analyzer.insights:
        lines.append(f"- {insight}")
    lines.append("")

    lines.append("## 2. Key metrics")
    lines.append("")
    metric_rows = [
        ["Total tasks", str(m["total"])],
        ["Completed", f"{m['completed']} ({_pct(float(m['completion_rate']))})"],
        ["Open tasks", str(m["open"])],
        ["Overdue", str(m["overdue"])],
        ["On-time completion rate", _pct(float(m["on_time_rate"]))],
        ["Average completion delay", f"{float(m['avg_delay_days']):+.1f} days"],
        ["Average turnaround", f"{float(m['avg_turnaround_days']):.1f} days"],
        ["Estimated effort", f"{float(m['estimated_hours']):.1f} h"],
        ["Actual effort (completed)", f"{float(m['actual_hours']):.1f} h"],
        ["Estimation variance", f"{float(m['hours_variance']):+.1f} h"],
        ["Busiest weekday", str(m["busiest_weekday"])],
        ["Most active category", str(m["busiest_category"])],
        ["Completion streak", f"{m['current_streak']} days (best {m['best_streak']})"],
    ]
    lines.append(_markdown_table(["Metric", "Value"], metric_rows, ["l", "r"]))
    lines.append("")

    lines.append("### Score breakdown")
    lines.append("")
    lines.append(
        "`score = 100 × (0.50 × completion + 0.30 × punctuality + 0.20 × consistency)`"
    )
    lines.append("")
    score_rows = [
        ["Completion", _pct(float(s["completion"])), "50%"],
        ["Punctuality", _pct(float(s["punctuality"])), "30%"],
        ["Consistency", _pct(float(s["consistency"])), "20%"],
        ["**Weighted score**", f"**{s['score']}**", "100%"],
    ]
    lines.append(_markdown_table(["Component", "Value", "Weight"], score_rows, ["l", "r", "r"]))
    lines.append("")

    lines.append("## 3. Category analysis")
    lines.append("")
    category = analyzer.category_summary
    if category.empty:
        lines.append("*No categories to analyse yet.*")
    else:
        rows = [
            [
                str(row.category),
                str(int(row.total)),
                str(int(row.completed)),
                str(int(row.total - row.completed)),
                str(int(row.overdue)),
                _pct(float(row.completion_rate)),
                _pct(float(row.on_time_rate)),
                f"{row.estimated_hours:.1f}",
                f"{row.actual_hours:.1f}",
            ]
            for row in category.itertuples()
        ]
        lines.append(
            _markdown_table(
                ["Category", "Total", "Done", "Open", "Overdue", "Rate", "On time", "Est h", "Act h"],
                rows,
                ["l", "r", "r", "r", "r", "r", "r", "r", "r"],
            )
        )
    lines.append("")

    lines.append("## 4. Priority analysis")
    lines.append("")
    priority = analyzer.priority_summary
    if priority.empty:
        lines.append("*No priority data yet.*")
    else:
        rows = [
            [
                str(row.priority),
                str(int(row.total)),
                str(int(row.completed)),
                str(int(row.pending)),
                str(int(row.in_progress)),
                str(int(row.overdue)),
                _pct(float(row.completion_rate)),
            ]
            for row in priority.itertuples()
        ]
        lines.append(
            _markdown_table(
                ["Priority", "Total", "Done", "Pending", "In progress", "Overdue", "Rate"],
                rows,
                ["l", "r", "r", "r", "r", "r", "r"],
            )
        )
    lines.append("")

    lines.append("## 5. Weekly trend")
    lines.append("")
    weekly = analyzer.weekly_series(weeks=8)
    rows = [
        [row.label, str(int(row.completed)), str(int(row.created))]
        for row in weekly.itertuples()
    ]
    lines.append(_markdown_table(["Week starting", "Completed", "Created"], rows, ["l", "r", "r"]))
    lines.append("")

    lines.append("## 6. Visual analysis")
    lines.append("")
    captions = {
        "trend": "Weekly completion trend with moving average",
        "category": "Task volume and completion rate by category",
        "priority": "Status mix by priority",
        "hours": "Estimated vs actual effort by category",
        "dashboard": "Combined productivity dashboard",
    }
    for key in ("trend", "category", "priority", "hours", "dashboard"):
        path = chart_files.get(key)
        if not path:
            continue
        relative = Path(path).name
        lines.append(f"### {captions[key]}")
        lines.append("")
        lines.append(f"![{captions[key]}]({relative})")
        lines.append("")

    lines.append("## 7. Method notes")
    lines.append("")
    lines.append(
        "- A task is **overdue** when it is not completed and its due date is before today."
    )
    lines.append(
        "- **On-time** means the task was completed on or before its due date."
    )
    lines.append(
        "- The productivity score uses tasks whose due date falls inside the last "
        f"{config.SCORE_WINDOW_DAYS} days; consistency counts distinct days with at least "
        "one completion."
    )
    lines.append(
        "- Effort variance compares recorded actual hours with estimates for completed "
        "tasks only."
    )
    lines.append("")
    return "\n".join(lines)


def write_markdown_report(
    analyzer: ProductivityAnalyzer,
    chart_files: dict[str, Path],
    path: Path | str = config.REPORT_FILE,
) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        build_markdown_report(analyzer, chart_files), encoding="utf-8"
    )
    return target
