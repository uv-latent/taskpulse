"""Matplotlib visualisations for productivity analysis.

The module forces the non-interactive ``Agg`` backend so charts can be generated
from the CLI, scripts and the test suite without a display.  Every chart is
saved as a PNG with a title, axis labels, legend and value annotations.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402  (backend must be set first)
import numpy as np  # noqa: E402

from . import config  # noqa: E402
from .analytics import ProductivityAnalyzer  # noqa: E402

COLORS = {
    "primary": "#2563EB",
    "secondary": "#93C5FD",
    "accent": "#F59E0B",
    "completed": "#10B981",
    "progress": "#F59E0B",
    "pending": "#94A3B8",
    "danger": "#EF4444",
    "purple": "#8B5CF6",
    "teal": "#14B8A6",
    "slate": "#475569",
}

PALETTE = [
    "#2563EB",
    "#F59E0B",
    "#10B981",
    "#8B5CF6",
    "#EF4444",
    "#14B8A6",
]

plt.rcParams.update(
    {
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": "#CBD5E1",
        "axes.labelcolor": "#334155",
        "axes.titleweight": "bold",
        "axes.titlesize": 13,
        "axes.labelsize": 10.5,
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linewidth": 0.8,
        "font.family": "DejaVu Sans",
        "legend.frameon": False,
        "legend.fontsize": 9.5,
        "xtick.color": "#475569",
        "ytick.color": "#475569",
        "savefig.bbox": "tight",
    }
)


# ---------------------------------------------------------------------------
# Drawing helpers (shared by single charts and the dashboard)
# ---------------------------------------------------------------------------
def _finish(ax, *, title: str, xlabel: str | None = None, ylabel: str | None = None) -> None:
    ax.set_title(title, pad=12, loc="left")
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.grid(axis="x", visible=False)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def _blank(ax, message: str = "No data available yet") -> None:
    ax.axis("off")
    ax.text(
        0.5,
        0.5,
        message,
        ha="center",
        va="center",
        fontsize=12,
        color=COLORS["slate"],
        transform=ax.transAxes,
    )


def _draw_trend(ax, analyzer: ProductivityAnalyzer) -> None:
    weekly = analyzer.weekly_series()
    if weekly["completed"].sum() == 0:
        _blank(ax, "No completed tasks to plot yet")
        return

    positions = range(len(weekly))
    bars = ax.bar(
        positions,
        weekly["completed"].astype(int),
        color=COLORS["primary"],
        width=0.65,
        label="Tasks completed",
        zorder=3,
    )
    ax.bar_label(bars, padding=2, fontsize=8.5, color=COLORS["slate"])

    rolling = weekly["completed"].rolling(2, min_periods=1).mean()
    ax.plot(
        list(positions),
        rolling,
        color=COLORS["accent"],
        marker="o",
        markersize=5,
        linewidth=2.2,
        label="2-week moving average",
        zorder=4,
    )

    ax.set_xticks(list(positions))
    ax.set_xticklabels(weekly["label"], rotation=45, ha="right", fontsize=8.5)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.set_ylim(0, max(1, int(weekly["completed"].max()) + 2))
    ax.legend(loc="upper left")
    _finish(
        ax,
        title="Weekly completion trend",
        xlabel="Week starting",
        ylabel="Tasks completed",
    )


def _draw_category(ax, analyzer: ProductivityAnalyzer) -> None:
    summary = analyzer.category_summary
    if summary.empty:
        _blank(ax, "No category data available")
        return

    summary = summary.sort_values("total", ascending=True)
    positions = range(len(summary))
    height = 0.38
    total_bars = ax.barh(
        [p + height / 2 for p in positions],
        summary["total"].astype(int),
        height=height,
        color=COLORS["secondary"],
        label="Planned",
        zorder=3,
    )
    done_bars = ax.barh(
        [p - height / 2 for p in positions],
        summary["completed"].astype(int),
        height=height,
        color=COLORS["primary"],
        label="Completed",
        zorder=3,
    )
    ax.bar_label(total_bars, padding=3, fontsize=8.5, color=COLORS["slate"])
    ax.bar_label(done_bars, padding=3, fontsize=8.5, color=COLORS["primary"])

    ax.set_yticks(list(positions))
    ax.set_yticklabels(summary["category"])
    for tick, row in zip(ax.get_yticklabels(), summary.itertuples()):
        tick.set_text(f"{tick.get_text()}  ({row.completion_rate * 100:.0f}%)")

    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.set_xlim(0, max(2, int(summary["total"].max()) + 3))
    ax.legend(loc="lower right")
    _finish(
        ax,
        title="Task volume and completion by category",
        xlabel="Number of tasks",
    )


def _draw_priority(ax, analyzer: ProductivityAnalyzer) -> None:
    summary = analyzer.priority_summary
    if summary.empty:
        _blank(ax, "No priority data available")
        return

    summary = summary.set_index("priority").reindex(
        [p for p in config.PRIORITIES if p in summary["priority"].values]
    )
    positions = range(len(summary))
    width = 0.55
    bottom = np.zeros(len(summary), dtype=int)

    stacked = (
        ("Completed", "completed", COLORS["completed"]),
        ("In Progress", "in_progress", COLORS["progress"]),
        ("Pending", "pending", COLORS["pending"]),
    )
    for label, column, color in stacked:
        values = summary[column].astype(int).to_numpy()
        ax.bar(
            list(positions),
            values,
            width=width,
            bottom=bottom,
            color=color,
            label=label,
            zorder=3,
        )
        bottom = bottom + values

    for index, total in enumerate(bottom):
        ax.text(index, total + 0.15, str(int(total)), ha="center", fontsize=9)

    ax.set_xticks(list(positions))
    ax.set_xticklabels(summary.index)
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.set_ylim(0, max(2, int(bottom.max()) + 3))
    ax.legend(loc="upper right")
    _finish(
        ax,
        title="Status mix by priority",
        xlabel="Priority",
        ylabel="Number of tasks",
    )


def _draw_hours(ax, analyzer: ProductivityAnalyzer) -> None:
    summary = analyzer.category_summary
    if summary.empty:
        _blank(ax, "No effort data available")
        return
    summary = summary.sort_values("estimated_hours", ascending=False)
    positions = range(len(summary))
    width = 0.38

    estimated = ax.bar(
        [p - width / 2 for p in positions],
        summary["estimated_hours"].astype(float),
        width=width,
        color=COLORS["purple"],
        label="Estimated hours",
        zorder=3,
    )
    actual = ax.bar(
        [p + width / 2 for p in positions],
        summary["actual_hours"].astype(float),
        width=width,
        color=COLORS["accent"],
        label="Actual hours (completed)",
        zorder=3,
    )
    ax.bar_label(estimated, fmt="%.1f", padding=2, fontsize=8, color=COLORS["slate"])
    ax.bar_label(actual, fmt="%.1f", padding=2, fontsize=8, color=COLORS["accent"])

    ax.set_xticks(list(positions))
    ax.set_xticklabels(summary["category"], rotation=0, fontsize=9)
    ax.legend(loc="upper right")
    _finish(
        ax,
        title="Estimated vs actual effort by category",
        xlabel="Category",
        ylabel="Hours",
    )


# ---------------------------------------------------------------------------
# Public chart functions
# ---------------------------------------------------------------------------
def _save(fig, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
    return path


def plot_completion_trend(analyzer: ProductivityAnalyzer, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 5))
    _draw_trend(ax, analyzer)
    return _save(fig, path)


def plot_category_breakdown(analyzer: ProductivityAnalyzer, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 5.5))
    _draw_category(ax, analyzer)
    return _save(fig, path)


def plot_priority_status(analyzer: ProductivityAnalyzer, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 5.5))
    _draw_priority(ax, analyzer)
    return _save(fig, path)


def plot_estimate_vs_actual(analyzer: ProductivityAnalyzer, path: Path) -> Path:
    fig, ax = plt.subplots(figsize=(10, 5.5))
    _draw_hours(ax, analyzer)
    return _save(fig, path)


def plot_dashboard(analyzer: ProductivityAnalyzer, path: Path) -> Path:
    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    fig.suptitle(
        f"{config.APP_NAME} — Productivity Dashboard",
        fontsize=18,
        fontweight="bold",
        color="#0F172A",
        x=0.01,
        y=0.985,
        ha="left",
    )
    fig.text(
        0.01,
        0.948,
        f"Generated {analyzer.today.strftime('%d %b %Y')} · "
        f"{analyzer.metrics['completed']}/{analyzer.metrics['total']} tasks completed · "
        f"score {analyzer.score['score']}/100",
        fontsize=10,
        color=COLORS["slate"],
        ha="left",
    )
    _draw_trend(axes[0][0], analyzer)
    _draw_category(axes[0][1], analyzer)
    _draw_priority(axes[1][0], analyzer)
    _draw_hours(axes[1][1], analyzer)
    fig.tight_layout(rect=(0, 0, 1, 0.925), h_pad=3.0, w_pad=3.0)
    return _save(fig, path)


def generate_all(
    analyzer: ProductivityAnalyzer,
    out_dir: Path | str = config.REPORTS_DIR,
) -> dict[str, Path]:
    """Generate every chart and return a mapping of chart key to file path."""
    out_dir = Path(out_dir)
    return {
        "trend": plot_completion_trend(analyzer, out_dir / config.CHART_FILES["trend"]),
        "category": plot_category_breakdown(
            analyzer, out_dir / config.CHART_FILES["category"]
        ),
        "priority": plot_priority_status(
            analyzer, out_dir / config.CHART_FILES["priority"]
        ),
        "hours": plot_estimate_vs_actual(
            analyzer, out_dir / config.CHART_FILES["hours"]
        ),
        "dashboard": plot_dashboard(
            analyzer, out_dir / config.CHART_FILES["dashboard"]
        ),
    }
