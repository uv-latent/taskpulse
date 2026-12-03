# Phase 5 — Final Report and Demonstration

**Project:** TaskPulse — Task & Productivity Insights System
**Course:** Python Capstone (100 marks)
**Stack:** Python 3.12, pandas 2.2.3, Matplotlib 3.11, JSON/CSV storage

---

## Abstract

TaskPulse is a single Python application that manages personal and study tasks,
stores them safely in JSON with a CSV export, and turns the stored records into a
quantitative productivity analysis. A menu-driven console provides create, read,
update, delete, search and completion workflows; a pandas layer computes completion
rate, punctuality, overdue load, effort accuracy, weekly momentum, streaks and a
weighted productivity score; Matplotlib produces five labelled charts and a Markdown
report summarises the findings in writing.

On the bundled 50-task demonstration dataset, TaskPulse reports a **71.8/100
productivity score**, a **78% completion rate**, **64% on-time completion**, five
overdue tasks and a two-day completion streak. The project is verified by **189
automated tests**, all passing, including corrupt-file recovery and boundary-input
checks.

---

## 1. Introduction

### 1.1 Motivation

Task lists usually record *what* to do but not *how the work is going*. A student can
finish a week feeling busy while deadlines slip and estimates stay unrealistic. The
gap is analysis: the same records can reveal whether work is completed on time,
which category is reliable, and whether effort estimates are honest.

### 1.2 Objectives

1. Model tasks with enough structure for prioritisation and analysis.
2. Persist data safely without a database server.
3. Deliver reliable CRUD and search from a console interface.
4. Compute meaningful productivity metrics with pandas.
5. Produce labelled charts and a written report from the same data.
6. Handle invalid input and damaged storage without crashing.

### 1.3 Scope

In scope: single-user local task management, JSON/CSV persistence, analytics,
charts and reporting. Out of scope: multi-user accounts, cloud sync, GUI/web front
ends, calendar integrations and recurring tasks.

---

## 2. Methodology

The project followed the five capstone phases:

| Phase | Activity | Artefact |
|---|---|---|
| 1 | Problem definition, field design, category/priority rules, storage and architecture decisions | `docs/phase1_design.md` |
| 2 | Modular implementation of CRUD, validation, JSON/CSV storage and the console UI | `src/` package, `main.py` |
| 3 | pandas analytics, productivity score, insights, Matplotlib charts and Markdown report | `src/analytics.py`, `src/charts.py`, `src/report.py` |
| 4 | 189 automated tests, failure injection, exception matrix | `tests/`, `docs/test_plan.md` |
| 5 | Documentation, real console evidence, screenshots, demonstration | `README.md`, this report, `docs/traces`, `docs/screenshots` |

Development was incremental: storage and validation first, then the manager, then
the CLI, then analytics and charts. Each layer was tested before the next was built,
which kept defects local and made the final integration predictable.

---

## 3. System design

The application is a one-way dependency chain:

```
main.py → cli → task_manager → storage → models → validation/config
                     ↘ analytics → charts/report
```

- **`config.py`** holds categories, priorities, limits and file paths, so business
  rules exist in exactly one place.
- **`validation.py`** contains pure functions that return cleaned values or raise a
  specific `ValidationError`. Because they do not touch files or stdin, they are
  trivial to test.
- **`models.py`** defines the `Task` dataclass, including derived behaviour (overdue,
  dynamic priority score, delay) and strict JSON deserialisation.
- **`storage.py`** writes atomically through a temporary file and `os.replace`,
  keeps the last five backups, quarantines corrupt files and restores the newest
  usable backup.
- **`task_manager.py`** implements every mutation and search operation and persists
  immediately.
- **`analytics.py`** converts tasks into a tidy pandas DataFrame with derived
  columns and exposes metrics, summaries, the score and rule-based insights.
- **`charts.py`** draws four analyses plus a combined 2×2 dashboard with titles, axis
  labels, legends and value annotations.
- **`report.py`** renders the same numbers as a console dashboard and a Markdown
  report, including embedded charts.
- **`cli.py`** is deliberately thin: prompts, tables, confirmations and error
  messages. Every domain error is caught at the menu loop, so a bad input never
  ends the session.

Full design detail, field dictionary and priority worked examples are in
[`phase1_design.md`](phase1_design.md).

---

## 4. Implementation highlights

| Feature | Implementation |
|---|---|
| Add / update / delete / complete / reopen | `TaskManager` methods, each validating and saving immediately |
| Search | Case-insensitive keyword over id/title/description/category/status/tags, plus category, status, priority, tag and overdue filters |
| Priority ordering | Dynamic score with overdue and due-soon boosts; tie-break by due date then title |
| Safe storage | Atomic replace, fsync, timestamped backups, five-backup rotation, corruption quarantine |
| CSV export | 13 columns, UTF-8 with BOM, refreshed on every save |
| Productivity score | `100 × (0.50 × completion + 0.30 × punctuality + 0.20 × consistency)` over 28 days |
| Insights | Nine data-driven rules (overdue age, best weekday/category, estimation bias, momentum, streak, due load) |
| Charts | Trend + moving average, category planned/completed, priority status stack, effort accuracy, dashboard |
| Testing | 189 `unittest` cases with a fixed clock and isolated temporary storage |

---

## 5. Results

### 5.1 Dataset

The demo dataset contains **50 tasks** across six categories and three priorities,
spread over roughly eight weeks. It is generated deterministically relative to the
current date, so the analysis is meaningful whenever the project is opened. Of the
50 tasks, 39 are completed (some early, some late), 9 are pending and 2 are in
progress.

### 5.2 Key metrics

| Metric | Value |
|---|---:|
| Total tasks | 50 |
| Completed | 39 (78%) |
| Open tasks | 11 (9 pending, 2 in progress) |
| Overdue | 5 |
| On-time completion rate | 64% |
| Average completion delay | +0.6 days |
| Average turnaround | 8.2 days |
| Estimated / actual effort | 70.5 h / 58.8 h |
| Estimation variance | +3.8 h total (+0.1 h per completed task) |
| Current streak | 2 days (best 4) |
| Busiest weekday | Monday (9 completions) |
| **Productivity score** | **71.8 / 100** |

Score breakdown: completion 81% (weight 50%), punctuality 67% (weight 30%),
consistency 57% (weight 20%). The score is intentionally transparent: a user can see
exactly which component is holding it back.

### 5.3 Category analysis

| Category | Total | Done | Overdue | Completion | Est h | Act h |
|---|---:|---:|---:|---:|---:|---:|
| Study | 14 | 12 | 0 | 86% | 23.5 | 22.5 |
| Work | 13 | 10 | 1 | 77% | 26.0 | 18.5 |
| Personal | 6 | 5 | 1 | 83% | 5.0 | 4.5 |
| Health | 7 | 6 | 1 | 86% | 9.2 | 8.8 |
| Finance | 4 | 3 | 1 | 75% | 2.8 | 1.5 |
| Errands | 6 | 3 | 1 | 50% | 4.0 | 3.0 |

Errands is the weakest category at 50% completion, while Study and Health both reach
86%. Work accounts for the largest planned effort (26.0 h) but only 18.5 h of
recorded actual effort, because three work tasks remain open.

### 5.4 Weekly trend

| Week starting | Completed | Created |
|---|---:|---:|
| 19 Oct | 7 | 8 |
| 26 Oct | 7 | 7 |
| 02 Nov | 6 | 6 |
| 09 Nov | 5 | 6 |
| 16 Nov | 7 | 8 |
| 23 Nov | 4 | 4 |
| 30 Nov | 3 | 5 |

Completion momentum is **down 43% week over week** (4 vs 7 tasks in the comparison
weeks). The 2-week moving average in the trend chart makes this slowdown visible
before it becomes a missed-deadline problem.

### 5.5 Visual analysis

![Productivity dashboard](../reports/05_dashboard.png)

| Chart | Insight |
|---|---|
| Completion trend | Weekly bars plus a moving average show the recent slowdown clearly |
| Category breakdown | Planned vs completed bars expose Errands as the bottleneck |
| Priority mix | High-priority work has the largest completed block but also two open items |
| Effort accuracy | Study and Health estimates are close to actual; Work is under-recorded because it is incomplete |

### 5.6 Generated insights

The rule engine produced, among others:

- “5 task(s) are overdue; the oldest is 'Drop documents at office' at 6 day(s) past due.”
- “Monday is your most productive day (9 completions in the recorded period).”
- “Study is your most reliable category: 12 of 14 tasks completed (86%).”
- “Estimation accuracy is good: actual hours differ from estimates by only +0.1 h on average.”
- “Completion momentum is down 43% week over week (4 vs 7 tasks).”
- “You are on a 2-day completion streak (personal best: 4 days).”

These sentences are generated from the computed metrics, not hard-coded for the demo.

### 5.7 Demonstration artefacts

- Terminal dashboard: [`screenshots/screenshot_01_dashboard_kpis.png`](screenshots/screenshot_01_dashboard_kpis.png)
- Search and filtering: [`screenshots/screenshot_03_search_results.png`](screenshots/screenshot_03_search_results.png)
- Error handling: [`screenshots/screenshot_06_error_handling.png`](screenshots/screenshot_06_error_handling.png)
- Raw console sessions: [`traces/`](traces)
- Auto-generated report: [`../reports/productivity_report.md`](../reports/productivity_report.md)

---

## 6. Testing summary

| Area | Tests | Outcome |
|---|---:|---|
| Validation (valid, invalid, boundary) | 46 | PASS |
| Model scoring and serialisation | 26 | PASS |
| Storage, backups, recovery, CSV | 20 | PASS |
| CRUD and search | 46 | PASS |
| Analytics, score, insights | 30 | PASS |
| Charts | 3 | PASS |
| CLI flows | 18 | PASS |
| **Total** | **189** | **PASS** |

Notable verified behaviours: titles of 3 and 100 characters accepted while 2 and 101
are rejected; leap day 2024-02-29 accepted while 2026-02-30 rejected; 0.25 and 24
hours accepted while 0.24 and 24.5 rejected; completing an already completed task
raises a clear error; a corrupt `tasks.json` is quarantined and the newest backup is
restored. Full case table and exception matrix: [`test_plan.md`](test_plan.md).

---

## 7. Challenges and resolutions

1. **pandas 3.x blocked by Windows Smart App Control.** The compiled extensions in
   the newest wheels were refused by the machine's application-control policy. The
   fix was to pin `pandas==2.2.3`, which loads correctly. No application code
   changed, and the pin is documented in `requirements.txt` and the README.
2. **Silent chart bug.** The priority chart initially failed with
   “cannot convert float NaN to integer”. A pandas Series used for the stack height
   was index-aligned against priority names, producing `NaN`. Replacing it with a
   NumPy array made the stack deterministic; the bug is now covered by the chart
   tests.
3. **Evidence quality.** Redirected console input does not echo typed characters, so
   early transcripts looked ambiguous. Capturing through a real Windows
   pseudo-terminal (pywinpty) produced authentic sessions, which are then rendered
   to images from the captured text.
4. **Date-dependent tests.** Injecting `today` and `now` into the manager and
   analyzer removed real-clock flakiness and made boundary cases exact.

---

## 8. Limitations and future work

**Limitations**

- Single user, single process; no file locking for concurrent writers.
- No recurrence, sub-tasks or reminders.
- Dates are local and timezone-naive.
- Insights are rule-based, not predictive.
- Screenshots are rendered from real terminal captures rather than OS-level
  screenshots; raw transcripts are included for verification.

**Future work**

1. Optional Streamlit or Tkinter dashboard for interactive exploration.
2. Recurring tasks and dependency-aware ordering.
3. SQLite backend with migrations for larger histories.
4. Forecasting of completion dates from historical throughput.
5. Calendar export (`.ics`) and reminder notifications.
6. Import from CSV/Notion/Todoist with a dry-run validation report.

---

## 9. Conclusion

TaskPulse meets the capstone brief as one integrated Python system: it manages tasks,
stores them safely in JSON and CSV, analyses productivity with pandas, visualises the
results with labelled charts and explains them in a generated report. The design keeps
business rules in one place, makes every layer testable, and treats failure as a
first-class case through custom exceptions, atomic writes, backups and recovery.

The demonstration dataset shows the system producing defensible, non-trivial
conclusions — 78% completion with a punctuality bottleneck, a visible week-over-week
slowdown, and an effort estimate that is accurate to within 0.1 hours per task. The
189-test suite provides evidence that those numbers come from correct, robust code.

---

## Appendix — how to run the demonstration

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt
python main.py                   # demo data loads automatically
```

Suggested 5-minute demo path:

1. Show the banner and task counts.
2. Menu `2` → keyword `python`, category `Study` → filtered table.
3. Menu `1` → add a task, deliberately enter a bad date and hours to show re-prompting.
4. Menu `7` → dashboard, score breakdown and insights.
5. Menu `8` → charts and report; open `reports/05_dashboard.png`.
6. Menu `9` → CSV export; open `data/tasks_export.csv`.
7. Show `python -m unittest discover -s tests -t .` finishing with `OK (189 tests)`.
