"""Capture genuine console sessions for the submission evidence.

Interactive sessions run inside a Windows pseudo-terminal (pywinpty) so that the
transcripts include exactly what a user would see, including echoed keystrokes.
The combined output is saved under ``docs/traces`` and rendered to PNG by
``scripts/make_screenshots.py``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

try:
    from winpty import PtyProcess
except ImportError:  # pragma: no cover - optional evidence tooling
    PtyProcess = None

ROOT = Path(__file__).resolve().parent.parent
TRACE_DIR = ROOT / "docs" / "traces"
DATA_DIR = Path(tempfile.mkdtemp(prefix="taskpulse-traces-"))

ENV = {
    **os.environ,
    "NO_COLOR": "1",
    "PYTHONIOENCODING": "utf-8",
    "PYTHONUTF8": "1",
    "TERM": "xterm-256color",
}

ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*?\x07|\x1b[()][A-Z0-9]")


def clean(text: str) -> str:
    text = ANSI.sub("", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x08", "")
    # Collapse the blank-line runs produced by repeated redraws.
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines) + "\n"


def run_plain(args: list[str]) -> str:
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=ROOT,
        env=ENV,
        timeout=180,
    )
    return clean(result.stdout + result.stderr)


def run_interactive(args: list[str], inputs: list[str]) -> str:
    if PtyProcess is None:
        return run_plain(args)  # pragma: no cover

    command = [sys.executable, str(ROOT / "main.py"), *args]
    process = PtyProcess.spawn(command, dimensions=(50, 170), cwd=str(ROOT), env=ENV)
    chunks: list[str] = []

    def reader() -> None:
        while True:
            try:
                data = process.read(4096)
            except EOFError:
                break
            except Exception:  # pragma: no cover - pty teardown race
                break
            if not data:
                break
            chunks.append(data)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    time.sleep(0.6)
    for value in inputs:
        process.write(value + "\r")
        time.sleep(0.22)
    process.wait()
    thread.join(timeout=5)
    try:
        process.close()
    except Exception:  # pragma: no cover
        pass
    return clean("".join(chunks))


def save(name: str, text: str) -> None:
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    path = TRACE_DIR / name
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)} ({len(text.splitlines())} lines)")


def main() -> int:
    print(f"Trace data directory: {DATA_DIR}")

    save(
        "00_seed.txt",
        run_plain(["--seed", "--yes", "--data-dir", str(DATA_DIR), "--no-color"]),
    )

    data_args = ["--data-dir", str(DATA_DIR), "--no-color"]

    save(
        "01_add_task.txt",
        run_interactive(
            data_args,
            [
                "1",
                "Prepare capstone demonstration",
                "Walk the evaluator through the analytics dashboard and report",
                "1",
                "1",
                "",
                "3",
                "demo, capstone",
                "0",
            ],
        ),
    )

    save(
        "02_search_tasks.txt",
        run_interactive(data_args, ["2", "python", "1", "", "", "", "", "0"]),
    )

    save(
        "03_complete_task.txt",
        run_interactive(data_args, ["4", "TSK-0012", "2.5", "0"]),
    )

    save(
        "04_error_handling.txt",
        run_interactive(
            data_args,
            [
                "X",
                "1",
                "ab",
                "Capstone demo task",
                "",
                "9",
                "1",
                "1",
                "31-12-2026",
                "2026-12-20",
                "30",
                "2",
                "",
                "1",
                "capstone DEMO task",
                "",
                "1",
                "1",
                "2026-12-20",
                "2",
                "",
                "4",
                "TSK-9999",
                "0",
            ],
        ),
    )

    save("05_analytics.txt", run_interactive(data_args, ["7", "0"]))
    save("06_charts_report.txt", run_interactive(data_args, ["8", "0"]))
    save("07_export_csv.txt", run_interactive(data_args, ["9", "0"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
