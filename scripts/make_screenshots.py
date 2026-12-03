"""Render real console transcripts as terminal-style PNG screenshots.

Screenshots are excerpts of the transcripts captured by
``scripts/capture_traces.py`` — every line comes from an actual run.  Excerpts
keep the images readable; the complete sessions remain in ``docs/traces``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TRACE_DIR = ROOT / "docs" / "traces"
OUT_DIR = ROOT / "docs" / "screenshots"
REPORTS_DIR = ROOT / "reports"

BG = "#0B1220"
BAR = "#111827"
TEXT = "#E2E8F0"
MUTED = "#94A3B8"
GREEN = "#34D399"
RED = "#F87171"
AMBER = "#FBBF24"
BLUE = "#60A5FA"

WRAP = 120


def _read(name: str) -> list[str]:
    return TRACE_DIR.joinpath(name).read_text(encoding="utf-8").splitlines()


def _wrap(line: str) -> list[str]:
    if len(line) <= WRAP:
        return [line]
    indent = len(line) - len(line.lstrip(" "))
    chunks = []
    remaining = line
    while len(remaining) > WRAP:
        cut = remaining.rfind(" ", 0, WRAP)
        if cut <= indent:
            cut = WRAP
        chunks.append(remaining[:cut])
        remaining = " " * indent + remaining[cut:].lstrip()
    chunks.append(remaining)
    return chunks


def _find(lines: list[str], marker: str, start: int = 0) -> int:
    for index in range(start, len(lines)):
        if marker in lines[index]:
            return index
    raise SystemExit(f"Marker not found in transcript: {marker!r}")


def extract(
    name: str,
    *,
    start: str | None = None,
    end: str | None = None,
    include_end: bool = False,
) -> list[str]:
    lines = _read(name)
    first = _find(lines, start) if start else 0
    if end:
        last = _find(lines, end, first)
        block = lines[first : last + (1 if include_end else 0)]
    else:
        block = lines[first:]
    while block and not block[-1].strip():
        block.pop()
    return block


def error_excerpt() -> list[str]:
    lines = _read("04_error_handling.txt")
    groups: list[list[str]] = []
    for index, line in enumerate(lines):
        if "[X]" not in line:
            continue
        group: list[str] = []
        previous = lines[index - 1] if index else ""
        if previous.strip() and "[X]" not in previous:
            group.append(previous)
        group.append(line)
        groups.append(group)

    output: list[str] = []
    for index, group in enumerate(groups):
        if index:
            output.append("...")
        output.extend(group)
    return output


def _colour_for(line: str) -> str:
    stripped = line.strip()
    if stripped.startswith("[X]"):
        return RED
    if stripped.startswith("[OK]"):
        return GREEN
    if stripped.startswith("[!]"):
        return AMBER
    if stripped.startswith("-- "):
        return BLUE
    if stripped and stripped.isupper() and any(char.isalpha() for char in stripped):
        return BLUE
    if stripped.startswith(("chart", "report", "csv")):
        return MUTED
    return TEXT


def render(lines: list[str], title: str, target: Path) -> None:
    wrapped: list[str] = []
    for line in lines:
        wrapped.extend(_wrap(line.rstrip()))
    if not wrapped:
        wrapped = [""]

    line_height = 0.172
    height = round(0.95 + line_height * len(wrapped) + 0.35, 2)
    longest = max(len(line) for line in wrapped)
    width = round(min(13.4, max(7.2, 0.074 * longest + 0.6)), 2)
    fig = plt.figure(figsize=(width, height), facecolor=BG)
    bar_height = 0.42
    fig.patches.append(
        Rectangle(
            (0, 1 - bar_height / height),
            1,
            bar_height / height,
            transform=fig.transFigure,
            facecolor=BAR,
            edgecolor="none",
        )
    )

    dot_y = 1 - 0.21 / height
    for index, colour in enumerate(("#F87171", "#FBBF24", "#34D399")):
        fig.patches.append(
            FancyBboxPatch(
                (0.012 + index * 0.016, dot_y - 0.006 / height),
                0.008,
                0.012 / height,
                boxstyle="round,pad=0.001,rounding_size=0.003",
                transform=fig.transFigure,
                facecolor=colour,
                edgecolor="none",
            )
        )
    fig.text(
        0.062,
        dot_y,
        f"TaskPulse  |  {title}",
        color=MUTED,
        fontsize=9,
        family="DejaVu Sans",
        va="center",
    )

    ax = fig.add_axes([0.012, 0.008, 0.98, 1 - 0.5 / height])
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    step = 1 / (len(wrapped) + 0.6)
    for index, line in enumerate(wrapped):
        ax.text(
            0.004,
            0.985 - index * step,
            line if line else " ",
            color=_colour_for(line),
            fontsize=8.8,
            family="DejaVu Sans Mono",
            va="top",
            ha="left",
            transform=ax.transAxes,
        )

    temp = target.with_suffix(".tmp.png")
    fig.savefig(temp, dpi=150, facecolor=BG)
    plt.close(fig)
    temp.replace(target)
    print(f"rendered {target.relative_to(ROOT)}")


JOBS = [
    (
        "screenshot_01_dashboard_kpis.png",
        "Dashboard: KPIs, score and insights",
        extract(
            "05_analytics.txt",
            start="PRODUCTIVITY OVERVIEW",
            end="CATEGORY BREAKDOWN",
        ),
    ),
    (
        "screenshot_02_dashboard_tables.png",
        "Dashboard: category and weekly breakdown",
        extract("05_analytics.txt", start="CATEGORY BREAKDOWN"),
    ),
    (
        "screenshot_03_search_results.png",
        "Filtered task list (keyword + category)",
        extract(
            "02_search_tasks.txt",
            start="-- VIEW / SEARCH TASKS",
            end="Showing",
            include_end=True,
        ),
    ),
    (
        "screenshot_04_add_task.png",
        "Guided task creation with validation",
        extract(
            "01_add_task.txt",
            start="-- ADD TASK",
            end="Description",
            include_end=True,
        ),
    ),
    (
        "screenshot_05_complete_task.png",
        "Completing a task",
        extract(
            "03_complete_task.txt",
            start="-- COMPLETE TASK",
            end="Description",
            include_end=True,
        ),
    ),
    (
        "screenshot_06_error_handling.png",
        "Validation and error handling",
        error_excerpt(),
    ),
    (
        "screenshot_07_reports.png",
        "Chart and report generation",
        extract("06_charts_report.txt", start="-- GENERATE CHARTS"),
    ),
]


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, title, lines in JOBS:
        render(lines, title, OUT_DIR / name)

    for chart in sorted(REPORTS_DIR.glob("*.png")):
        destination = OUT_DIR / f"chart_{chart.name}"
        shutil.copyfile(chart, destination)
        print(f"copied {destination.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
