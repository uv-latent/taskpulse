# Phase 1 — Task Management Design and Planning

**Project:** TaskPulse — Task & Productivity Insights System
**Application type:** Single Python console application
**Prepared for:** Python capstone (100 marks)

---

## 1. Problem statement

Students and early-career professionals juggle coursework, work items and personal
chores across notebooks, chat messages and memory. The result is predictable:

- deadlines are missed because urgency is not visible;
- effort is estimated badly, so planning repeats the same mistakes;
- there is no evidence of progress, only a vague feeling of being busy.

TaskPulse addresses this with **one small system that stores tasks reliably and then
tells the user something useful about how they work** — completion rate,
punctuality, effort accuracy, weekly momentum — using Python, pandas and Matplotlib.

### Objectives

1. Capture tasks with enough structure to support real prioritisation.
2. Persist data safely and legibly without a database server.
3. Provide reliable CRUD and search operations from a console menu.
4. Turn the stored records into quantitative productivity metrics and insights.
5. Produce labelled charts and a written report from the same data.
6. Fail gracefully on bad input, missing files and corrupted storage.

### Out of scope

- Multi-user accounts, authentication and cloud sync.
- A GUI or web front end (the console is the interface).
- Calendar/email integrations.
- Recurring tasks and sub-tasks (listed as future work).

---

## 2. Target users and use cases

| User | Need | TaskPulse support |
|---|---|---|
| Student | Track assignments, revision and exams | Categories, due dates, estimated effort, study tags |
| Working professional | Balance delivery work with admin | Priority scoring, overdue flags, weekly trend |
| Anyone | Understand productivity patterns | Dashboard, score, insights, charts |

**Primary use cases**

| ID | Use case | Actor |
|---|---|---|
| UC-1 | Add a task with title, category, priority, due date and estimate | User |
| UC-2 | Find tasks by keyword, category, status, priority or overdue flag | User |
| UC-3 | Update a task's details or status | User |
| UC-4 | Mark a task complete and record actual hours | User |
| UC-5 | Delete an obsolete task | User |
| UC-6 | Review KPIs, score and insights for the current workload | User |
| UC-7 | Generate charts and a Markdown productivity report | User |
| UC-8 | Export records to CSV for spreadsheet analysis | User |
| UC-9 | Recover from a damaged data file | System |

---

## 3. Functional requirements

| ID | Requirement | Implemented in |
|---|---|---|
| FR-1 | Add a task with validated fields and an auto-generated id | `task_manager.add_task` |
| FR-2 | Display all tasks in a fixed-width table with overdue/due-soon flags | `cli._print_tasks` |
| FR-3 | Search and filter by keyword, category, status, priority, tag, overdue | `task_manager.search` |
| FR-4 | Update any editable field, including status | `task_manager.update_task` |
| FR-5 | Complete a task with optional actual hours; reopen it later | `task_manager.complete_task` / `reopen_task` |
| FR-6 | Delete a task only after explicit confirmation | `cli.delete_task` |
| FR-7 | Persist to JSON after every mutation and refresh a CSV snapshot | `storage.TaskRepository` |
| FR-8 | Analyse productivity with pandas and print insights | `analytics.ProductivityAnalyzer` |
| FR-9 | Generate five labelled charts and a Markdown report | `charts.generate_all`, `report.write_markdown_report` |
| FR-10 | Recover from corrupt storage and report recoverable errors | `storage._recover_corrupt_file`, `cli.run` |

## 4. Non-functional requirements

| Area | Requirement |
|---|---|
| Usability | Menu-driven; every prompt shows valid options and a default; errors never terminate the session |
| Reliability | Atomic writes; automatic backups; corrupt files quarantined |
| Portability | Windows, macOS and Linux; Python 3.10+; only pandas + Matplotlib as third-party packages |
| Maintainability | One responsibility per module; business rules in `config.py`; typed function signatures |
| Testability | Pure validators; injectable clock; 189 automated tests |
| Performance | Loads and analyses 10,000 tasks in well under a second on a normal laptop |
| Accessibility | ASCII-only output, optional colour, UTF-8 safe, works in redirected output |

---

## 5. Task data fields

| # | Field | Type | Required | Validation / default | Why it exists |
|---|---|---|---|---|---|
| 1 | `id` | string | yes | `TSK-0001` pattern; auto-assigned | Stable reference for update/delete |
| 2 | `title` | string | yes | 3–100 chars, no control chars | Human-readable identifier |
| 3 | `description` | string | no | ≤ 500 chars | Context and acceptance notes |
| 4 | `category` | enum | yes | One of six categories | Grouping and category analytics |
| 5 | `priority` | enum | yes | High / Medium / Low | Base urgency weight |
| 6 | `status` | enum | yes | Pending / In Progress / Completed | Workflow state and completion analytics |
| 7 | `due_date` | date string | yes | `YYYY-MM-DD`, real calendar date, year 2000–2100 | Overdue and punctuality calculations |
| 8 | `created_at` | timestamp | auto | ISO `YYYY-MM-DD HH:MM:SS` | Turnaround time and audit trail |
| 9 | `completed_at` | timestamp / null | auto | Set on completion, cleared on reopen | Delay and streak calculations |
| 10 | `estimated_hours` | float | yes | 0.25–24 | Planned effort |
| 11 | `actual_hours` | float / null | on completion | 0–24 | Effort accuracy analysis |
| 12 | `tags` | list[string] | no | ≤ 5 tags, each ≤ 20 chars, normalised to lower case | Flexible cross-category grouping |

**Deliberately excluded:** free-form numeric "priority points" (the app computes the
score), attachments (complicates storage), and per-task reminders (requires a daemon).

---

## 6. Category logic

| Category | Intended content | Example tasks |
|---|---|---|
| **Study** | Courses, assignments, revision, exams | "Revise linear algebra notes" |
| **Work** | Job, internship, freelance delivery | "Fix login page validation bug" |
| **Personal** | Home, family, travel, admin | "Renew library books" |
| **Health** | Fitness, medical, sleep, nutrition | "Book dentist appointment" |
| **Finance** | Bills, budget, paperwork | "Pay electricity bill" |
| **Errands** | Short physical/logistics tasks | "Collect parcel from courier" |

Rules:

- Six categories keep the chart readable and the decision quick.
- The list is a single tuple in `config.CATEGORIES`, so adding a category updates
  validation, menus and analytics together.
- Categories are **single-valued** so every task contributes to exactly one bar in
  the category chart; tags provide the many-to-many dimension.

---

## 7. Priority rules

### 7.1 Base weight

| Priority | Base score | Intent |
|---|---:|---|
| High | 3 | Must happen; consequences if late |
| Medium | 2 | Should happen this cycle |
| Low | 1 | Nice to have / fill-in work |

### 7.2 Urgency boosts

| Condition | Boost | Rationale |
|---|---:|---|
| Open task past its due date | +2 | Overdue work must surface above new work |
| Open task due today or within 2 days | +1 | Imminent deadlines need attention |
| Completed task | +0 | No longer competes for attention |

```
score = base_priority
      + (2 if overdue)
      + (1 if 0 <= days_until_due <= 2 and not overdue)
```

### 7.3 Worked examples (today = 2026-06-15)

| Task | Priority | Due date | State | Score | Order |
|---|---|---|---:|---:|---|
| Finish tax filing | High | 2026-06-12 | Overdue by 3 d | 3 + 2 = **5** | 1 |
| Submit assignment | Medium | 2026-06-15 | Due today | 2 + 1 = **3** | 2 |
| Prepare demo | High | 2026-06-20 | Due in 5 d | **3** | 3 |
| Read chapter | Low | 2026-06-17 | Due in 2 d | 1 + 1 = **2** | 4 |
| Organise desk | Low | 2026-06-30 | Due in 15 d | **1** | 5 |

**Tie-breaking:** equal scores are ordered by earliest due date, then title
(alphabetical). This guarantees a deterministic list that is easy to defend in a
viva and easy to test.

### 7.4 Status lifecycle

```
           add / update                complete
  [Pending] ──────────► [In Progress] ──────────► [Completed]
      ▲                      │                        │
      │                      │                        │ reopen
      └──────────────────────┴────────────────────────┘
```

- Completing stamps `completed_at` and optionally records `actual_hours`.
- Reopening clears `completed_at` and returns the task to Pending.
- "Overdue" is **derived**, never stored: `status != Completed and due_date < today`.

---

## 8. Storage design

### 8.1 Why JSON

| Option | Verdict |
|---|---|
| **JSON (chosen)** | Nested data (tags, timestamps), native Python types, human-readable diffs, no server |
| CSV | Flat and spreadsheet-friendly, but awkward for nested tags and easy to corrupt with commas |
| SQLite | Robust, but adds SQL boilerplate and hides the file from a reviewer |

JSON is the canonical store; **CSV is an export**, not a second source of truth. This
avoids "which file wins?" bugs and still satisfies the spreadsheet requirement.

### 8.2 File schema (`data/tasks.json`)

```json
{
  "meta": {
    "version": 1,
    "application": "TaskPulse",
    "last_saved": "2026-12-03 10:44:27",
    "task_count": 50,
    "next_id": "TSK-0051"
  },
  "tasks": [
    {
      "id": "TSK-0001",
      "title": "Revise linear algebra notes",
      "description": "",
      "category": "Study",
      "priority": "High",
      "status": "Completed",
      "due_date": "2026-10-19",
      "created_at": "2026-10-12 09:00:00",
      "completed_at": "2026-10-19 18:30:00",
      "estimated_hours": 2.0,
      "actual_hours": 2.5,
      "tags": ["math", "exam"]
    }
  ]
}
```

### 8.3 Write safety

```
save(tasks):
  1. serialise to a temp file in the same folder
  2. flush + os.fsync
  3. os.replace(temp, tasks.json)      <- atomic on Windows and POSIX
  4. copy the *previous* file to data/backups/tasks_<timestamp>.json
  5. keep the newest 5 backups
  6. refresh data/tasks_export.csv
```

### 8.4 Failure handling

| Failure | Behaviour |
|---|---|
| Missing `tasks.json` | Start with an empty list (and offer the demo dataset) |
| Empty file | Treat as empty list; log a warning |
| Truncated / invalid JSON | Quarantine as `tasks.corrupt-<timestamp>.json`, restore newest usable backup |
| Corrupt backup | Try older backups, then continue with an empty list |
| One malformed task record | Skip that record, keep the rest, log the reason |
| Disk write error | Raise `StorageError`; the original file is untouched |

### 8.5 CSV export columns

`id, title, category, priority, status, due_date, created_at, completed_at,
estimated_hours, actual_hours, overdue, delay_days, tags`

Written as UTF-8 with BOM so Excel opens it correctly.

---

## 9. System architecture

```
                        ┌──────────────────────┐
                        │       main.py        │
                        │  CLI / --report mode │
                        └──────────┬───────────┘
                                   │
                 ┌─────────────────┼──────────────────┐
                 ▼                 ▼                  ▼
          ┌────────────┐   ┌──────────────┐   ┌──────────────┐
          │  src/cli   │   │ src/report   │   │  src/charts  │
          │ menu + I/O │   │ text + .md   │   │ Matplotlib   │
          └─────┬──────┘   └──────┬───────┘   └──────┬───────┘
                │                 │                  │
                └────────┬────────┴──────────────────┘
                         ▼
                ┌────────────────┐
                │src/analytics   │  pandas DataFrame + metrics
                └───────┬────────┘
                        ▼
                ┌────────────────┐        ┌──────────────┐
                │src/task_manager│───────►│ src/storage  │
                │ CRUD + search  │        │ JSON / CSV   │
                └───────┬────────┘        └──────┬───────┘
                        ▼                        ▼
                ┌────────────────┐        ┌──────────────┐
                │  src/models    │        │  data/*.json │
                │   Task entity  │        │  data/*.csv  │
                └───────┬────────┘        └──────────────┘
                        ▼
                ┌────────────────┐
                │src/validation  │  pure validators
                │src/config      │  rules & constants
                └────────────────┘
```

Dependency direction is one-way: CLI → manager → storage → model → validation/config.
Analytics depends only on models, so it can be tested without any I/O.

---

## 10. Task flow

```
Start
  │
  ├─ data file missing? ── yes ─► seed 50-task demo dataset
  │
  ▼
Show banner + task counts
  │
  ▼
Menu ──► 1 Add ────────► validate each field ─► duplicate check ─► save
      ├─► 2 Search ─────► build filter ─► sort ─► render table
      ├─► 3 Update ─────► load task ─► validate new value ─► save
      ├─► 4 Complete ───► validate hours ─► stamp completed_at ─► save
      ├─► 5 Reopen ─────► clear completed_at ─► save
      ├─► 6 Delete ─────► confirm ─► remove ─► save
      ├─► 7 Dashboard ──► pandas analysis ─► KPIs + score + insights
      ├─► 8 Charts ─────► 5 PNGs + Markdown report
      ├─► 9 Export ─────► CSV snapshot
      ├─► S / R ────────► seed / reset
      └─► 0 Exit
```

---

## 11. Expected output formats

| Output | Format | Location |
|---|---|---|
| Task list | Fixed-width text table with ID, title, category, priority, status, due date, estimate, flags | Console |
| Task detail | Labelled key/value block | Console |
| Dashboard | Text KPI block, score breakdown, insight bullets, category and weekly tables | Console |
| Task store | Indented JSON | `data/tasks.json` |
| Spreadsheet export | UTF-8-BOM CSV | `data/tasks_export.csv` |
| Charts | PNG, 160 dpi, titled/labelled/legend | `reports/01…05_*.png` |
| Report | Markdown with tables, insights and embedded charts | `reports/productivity_report.md` |

---

## 12. Assumptions and constraints

1. A single local user runs the app; file locking for concurrent writers is out of scope.
2. Dates are local (naive) dates; the system does not attempt timezone conversion.
3. Estimated hours are valid between 15 minutes and 24 hours; longer work should be split.
4. A task title must be unique among **active** tasks, so recurring work can reuse a title after completion.
5. Deleting a task removes it from analytics; the pre-delete file remains in `data/backups`.
6. The demo dataset is synthetic and regenerated relative to the current date.
7. Chart rendering uses the Agg backend, so output is identical in terminals and CI.

---

## 13. Phase 1 checklist

- [x] Problem statement and objectives
- [x] Users, use cases and scope boundaries
- [x] Functional and non-functional requirements
- [x] Field dictionary with types, rules and rationale
- [x] Category logic
- [x] Priority formula with worked examples and tie-breaking
- [x] Status lifecycle
- [x] Storage choice, schema, atomic-write and recovery design
- [x] Module architecture and dependency direction
- [x] Task flow and expected output formats
- [x] Assumptions and constraints
