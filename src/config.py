"""Central configuration for TaskPulse.

Every tunable constant (categories, priority weights, validation limits and
file locations) lives here so that the rest of the application never hard-codes
business rules.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "TaskPulse"
VERSION = "1.0.0"
TAGLINE = "Task & Productivity Insights System"

# ---------------------------------------------------------------------------
# File system layout
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent

# The data directory can be redirected for demos and for the test suite.
DATA_DIR = Path(os.environ.get("TASKPULSE_DATA_DIR", BASE_DIR / "data"))
BACKUP_DIR = DATA_DIR / "backups"
REPORTS_DIR = Path(os.environ.get("TASKPULSE_REPORTS_DIR", BASE_DIR / "reports"))
LOGS_DIR = Path(os.environ.get("TASKPULSE_LOGS_DIR", BASE_DIR / "logs"))

TASKS_FILE = DATA_DIR / "tasks.json"
SAMPLE_TASKS_FILE = DATA_DIR / "sample_tasks.json"
CSV_EXPORT_FILE = DATA_DIR / "tasks_export.csv"

CHART_FILES = {
    "trend": "01_completion_trend.png",
    "category": "02_category_breakdown.png",
    "priority": "03_priority_status.png",
    "hours": "04_estimate_vs_actual.png",
    "dashboard": "05_dashboard.png",
}
REPORT_FILE = REPORTS_DIR / "productivity_report.md"

# ---------------------------------------------------------------------------
# Domain rules
# ---------------------------------------------------------------------------
CATEGORIES = ("Study", "Work", "Personal", "Health", "Finance", "Errands")

PRIORITIES = ("High", "Medium", "Low")
PRIORITY_WEIGHTS = {"High": 3, "Medium": 2, "Low": 1}

STATUSES = ("Pending", "In Progress", "Completed")

DATE_FORMAT = "%Y-%m-%d"
DATE_INPUT_HINT = "YYYY-MM-DD"

# Validation limits (Phase 1 spec).
TITLE_MIN_LEN = 3
TITLE_MAX_LEN = 100
DESCRIPTION_MAX_LEN = 500
TAG_MAX_LEN = 20
MAX_TAGS = 5
ESTIMATED_HOURS_MIN = 0.25
ESTIMATED_HOURS_MAX = 24.0
ACTUAL_HOURS_MIN = 0.0
ACTUAL_HOURS_MAX = 24.0

# Priority scoring: base weight + urgency boosts.
OVERDUE_BONUS = 2
DUE_SOON_BONUS = 1
DUE_SOON_DAYS = 2

# Analytics.
SCORE_WINDOW_DAYS = 28
TREND_WEEKS = 8
DUE_NEXT_DAYS = 7

# Presentation.
DEFAULT_TABLE_WIDTH = 100
MAX_BACKUPS = 5
