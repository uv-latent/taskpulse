# TaskPulse — Task & Productivity Insights System

A single Python application for **managing tasks**, **storing records in JSON/CSV**, **analysing productivity with pandas** and **generating labelled charts and reports** with Matplotlib.

Built as a 100-mark Python capstone project covering all five rubric phases: design, CRUD + file storage, analytics & visualisation, testing & exception handling, and final documentation.

![TaskPulse productivity dashboard](reports/05_dashboard.png)

| | |
|---|---|
| **Language** | Python 3.12 (3.10+ compatible) |
| **Data analysis** | pandas 2.2 |
| **Visualisation** | Matplotlib (Agg backend, PNG output) |
| **Storage** | JSON (canonical) + CSV snapshot |
| **Tests** | 189 automated `unittest` cases — all passing |
| **Entry point** | `python main.py` |

> **Submission PDF:** [`TaskPulse_Submission_Report.pdf`](TaskPulse_Submission_Report.pdf) — 21-page printable report. Body text and tables are plain black on white; only the charts carry colour.

---

## 1. What it does

- **Task management** — add, view/search, update, complete, reopen and delete tasks from a guided console menu.
- **Validation** — titles, categories, priorities, dates, hours and tags are checked with clear, non-crashing error messages.
- **Safe storage** — every change is written atomically to `data/tasks.json`, the previous version is backed up, a corrupt file is quarantined and recovered, and a `data/tasks_export.csv` snapshot is refreshed for Excel.
- **Analytics** — completion rate, punctuality, overdue load, effort variance, weekly trend, streaks, a weighted productivity score and rule-based written insights.
- **Visualisation** — five labelled PNG charts, including a 2×2 dashboard, written to `reports/`.
- **Reporting** — a complete Markdown productivity report (`reports/productivity_report.md`) with tables, insights and embedded charts.

Everything runs through **one application** (`main.py`) with a shared data store and analytics engine.

---

## 2. Screenshots

| Dashboard (text) | Search & filter |
|---|---|
| ![Dashboard KPIs](docs/screenshots/screenshot_01_dashboard_kpis.png) | ![Search results](docs/screenshots/screenshot_03_search_results.png) |

| Validation & errors | Chart generation |
|---|---|
| ![Error handling](docs/screenshots/screenshot_06_error_handling.png) | ![Report generation](docs/screenshots/screenshot_07_reports.png) |

More images: [`docs/screenshots`](docs/screenshots) · raw transcripts: [`docs/traces`](docs/traces) · written walkthrough: [`docs/output_traces.md`](docs/output_traces.md).

---

## 3. Quick start

### Windows (PowerShell)

```powershell
cd taskpulse
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

### macOS / Linux

```bash
cd taskpulse
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On first launch TaskPulse automatically loads a **50-task demo dataset** so the dashboard and charts are immediately meaningful. Use `S` in the menu (or `--seed`) to reload it, and `R` to start empty.

### Non-interactive commands

```bash
python main.py --report          # print dashboard + write all charts, report and CSV
python main.py --seed --yes      # (re)load the demo dataset
python main.py --reset --yes     # delete all stored tasks (backups are kept)
python main.py --data-dir demo   # run against an alternative data folder
python main.py --no-color        # plain output for logs / CI
python -m unittest discover -s tests -t .   # run the 189 tests
```

---

## 4. Menu

```
 TASKS                              ANALYSIS
  1  Add task                        7  Productivity dashboard
  2  View / search tasks             8  Generate charts & report
  3  Update task                     9  Export CSV
  4  Complete a task
  5  Reopen a task                   DATA
  6  Delete a task                   S  Seed demo data
                                     R  Reset all data
  0  Exit
```

| Option | What happens |
|---|---|
| **1 Add** | Guided form: title, description, category, priority, due date, estimate, tags. Defaults are shown in `[brackets]`; invalid answers re-prompt. |
| **2 View / search** | Filter by keyword, category, status, priority and overdue flag, then sort by priority/due/created/title/status. |
| **3 Update** | Show a task, pick one field, enter the new value. |
| **4 Complete** | Pick an open task, record actual hours; shows on-time/late feedback. |
| **5 Reopen** | Move a completed task back to Pending. |
| **6 Delete** | Show the task, then require a `y` confirmation. |
| **7 Dashboard** | Text KPIs, productivity score and insights, plus the 7-day due list. |
| **8 Charts** | Writes five PNG charts and the Markdown report. |
| **9 CSV** | Refreshes `data/tasks_export.csv`. |
| **S / R** | Seed demo data / reset (both ask for confirmation). |

---

## 5. Data model

| Field | Type | Rule |
|---|---|---|
| `id` | string | Auto `TSK-0001`, sequential and unique |
| `title` | string | Required, 3–100 characters, unique among active tasks |
| `description` | string | Optional, ≤ 500 characters |
| `category` | enum | Study, Work, Personal, Health, Finance, Errands |
| `priority` | enum | High, Medium, Low |
| `status` | enum | Pending, In Progress, Completed |
| `due_date` | date | `YYYY-MM-DD`; must be a real calendar date |
| `created_at` | timestamp | Set automatically |
| `completed_at` | timestamp | Set when completed, cleared when reopened |
| `estimated_hours` | float | 0.25 – 24 |
| `actual_hours` | float | 0 – 24 (recorded on completion) |
| `tags` | list | Up to 5 tags, each ≤ 20 characters |

**Dynamic priority score** — `base (High 3 / Medium 2 / Low 1) + 2 if overdue + 1 if due within 2 days`. Lists sort by score, then earliest due date. Full rationale: [`docs/phase1_design.md`](docs/phase1_design.md).

**Productivity score** — `100 × (0.50 × completion + 0.30 × punctuality + 0.20 × consistency)` over the last 28 days by due date. Definitions: [`docs/final_report.md`](docs/final_report.md#5-results).

---

## 6. Analytics and charts

| Chart | File | What it shows |
|---|---|---|
| Completion trend | `reports/01_completion_trend.png` | Weekly completions with a moving average |
| Category breakdown | `reports/02_category_breakdown.png` | Planned vs completed tasks and completion rate per category |
| Priority status mix | `reports/03_priority_status.png` | Completed / in-progress / pending stacked by priority |
| Effort accuracy | `reports/04_estimate_vs_actual.png` | Estimated vs actual hours per category |
| Dashboard | `reports/05_dashboard.png` | All four panels in one 2×2 figure |

![Weekly completion trend](reports/01_completion_trend.png)
![Category breakdown](reports/02_category_breakdown.png)

Every chart has a title, axis labels, legend and value annotations. Rule-based insights call out overdue tasks, the most productive weekday, best category, estimation bias, week-over-week momentum, streaks and near-term due load.

**On the bundled demo dataset:** 39 of 50 tasks completed (78%), 5 overdue, 64% on time, 2-day streak, productivity score **71.8/100**.

---

## 7. Project structure

```
taskpulse/
├── main.py                  # single entry point (interactive + --report mode)
├── requirements.txt
├── data/
│   ├── tasks.json           # live JSON store (created/updated by the app)
│   ├── sample_tasks.json    # pristine 50-task demo dataset
│   ├── tasks_export.csv     # refreshed CSV snapshot
│   └── backups/             # timestamped backups (last 5, git-ignored)
├── src/
│   ├── config.py            # categories, priorities, limits, paths
│   ├── exceptions.py        # custom exception hierarchy
│   ├── validation.py        # pure input validators
│   ├── models.py            # Task dataclass, scoring, serialisation
│   ├── storage.py           # atomic JSON writes, backups, recovery, CSV
│   ├── task_manager.py      # CRUD, search, filtering, sorting
│   ├── analytics.py         # pandas metrics, score, insights
│   ├── charts.py            # five Matplotlib figures
│   ├── report.py            # console dashboard + Markdown report
│   ├── ui.py                # tables, wrapping, optional colour
│   ├── cli.py               # menu, prompts, screen flow
│   └── demo_data.py         # deterministic 50-task demo generator
├── tests/                   # 189 unittest cases + helpers
├── scripts/                 # seed, capture traces, render screenshots
├── reports/                 # generated charts + productivity_report.md
└── docs/                    # design, test plan, report, traces, screenshots
```

---

## 8. Testing

```bash
python -m unittest discover -s tests -t . -v
```

```
Ran 189 tests in 6.9s
OK
```

| Module | Tests | Focus |
|---|---:|---|
| `test_validation.py` | 46 | Valid, invalid and boundary inputs for every field |
| `test_models.py` | 26 | Priority scoring, overdue logic, state changes, serialisation |
| `test_storage.py` | 20 | Atomic saves, backups, CSV export, corrupt-file recovery |
| `test_task_manager.py` | 46 | CRUD, duplicates, status transitions, search, counts |
| `test_analytics.py` | 30 | Metrics, score formula, summaries, insights, empty data |
| `test_charts.py` | 3 | Headless generation, PNG signatures, empty-state charts |
| `test_cli.py` | 18 | Menu loop, add/complete/delete flows, table formatting |

Test cases, boundary values, error-handling matrix and manual checks: [`docs/test_plan.md`](docs/test_plan.md).

---

## 9. Documentation and evidence

| Document | Contents |
|---|---|
| [`TaskPulse_Submission_Report.pdf`](TaskPulse_Submission_Report.pdf) | Printable submission report: design, implementation, results, testing and evidence |
| [`docs/phase1_design.md`](docs/phase1_design.md) | Problem statement, field dictionary, category/priority logic, storage design, architecture, user flow, expected output |
| [`docs/test_plan.md`](docs/test_plan.md) | Test strategy, 40+ documented cases, exception matrix, manual test records |
| [`docs/final_report.md`](docs/final_report.md) | Full project report: design, implementation, results, testing, limitations |
| [`docs/output_traces.md`](docs/output_traces.md) | Annotated real console sessions and screenshot references |
| [`reports/productivity_report.md`](reports/productivity_report.md) | Auto-generated analysis of the current dataset |
| [`docs/screenshots`](docs/screenshots) | Terminal screenshots (rendered from real transcripts) and all charts |
| [`docs/traces`](docs/traces) | Raw captured console transcripts |

---

## 10. Rubric mapping

| Phase | Marks | Delivered evidence |
|---|---:|---|
| **1. Design & planning** | 20 | `docs/phase1_design.md`: problem, fields, categories, priority formula, storage choice, architecture, user flow, output formats |
| **2. Implementation & storage** | 20 | Modular `src/` package with CRUD/search, JSON + CSV persistence, atomic writes, backups, input validation (`src/task_manager.py`, `src/storage.py`) |
| **3. Analysis & visualization** | 20 | `src/analytics.py` (pandas metrics + score + insights) and `src/charts.py` (5 labelled PNG charts) |
| **4. Testing & exceptions** | 20 | 189 passing tests, custom exception hierarchy, corrupt-file recovery, validation loops, `docs/test_plan.md` |
| **5. Report & demonstration** | 20 | `README.md`, `docs/final_report.md`, real transcripts, screenshots, sample data, charts, deterministic demo mode |

---

## 11. Notes and troubleshooting

- **pandas is pinned to 2.2.3** because some Windows machines with Smart App Control block the compiled extensions shipped in pandas 3.x. The pin keeps the project runnable there without changing any code.
- Charts use the non-interactive `Agg` backend, so they generate on servers and CI without a display.
- If you edit `tasks.json` by hand and break it, the app quarantines the file as `tasks.corrupt-<timestamp>.json` and restores the newest backup automatically.
- Console colours are optional: `--no-color` or the `NO_COLOR` environment variable disables them.
- Logs are written to `logs/app.log` (rotating, 1 MB × 3) and are excluded from Git.

## License

MIT — see [`LICENSE`](LICENSE).

> Student capstone submission. The demo dataset is synthetic; names and tasks are fictional.
