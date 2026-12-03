# Output Traces and Demonstration Evidence

All screenshots in this document were rendered from **real captured console output**
(`docs/traces/*.txt`). Interactive sessions were run in a Windows pseudo-terminal so
typed keystrokes appear exactly as a user would see them. The analytics trace was
captured in an isolated demo folder, so its task count includes the task added during
the session.

To reproduce any session:

```bash
python main.py --seed --yes
python main.py
# then choose the menu options listed under each heading
```

---

## 1. Dashboard — KPIs, score and insights (menu `7`)

![Dashboard KPIs](screenshots/screenshot_01_dashboard_kpis.png)

```text
-- PRODUCTIVITY DASHBOARD --------------------------------------------
PRODUCTIVITY OVERVIEW
As of 03 Dec 2026  |  52 tasks tracked
--------------------------------------------------------------------
  Completed                    40/52  (77%)
  Open tasks                   12  (11 pending, 1 in progress)
  Overdue                      5
  On-time completions          65%
  Average delay                +0.5 day(s)
  Avg. turnaround              8.1 day(s)
  Effort (estimate / actual)   75.5 h / 61.2 h
  Estimation variance          +4.2 h
  Current streak               2 day(s)  (best 4)
  Busiest weekday              Monday

PRODUCTIVITY SCORE  71.8/100
  window: last 28 days by due date  |  21/26 relevant tasks completed
    Completion    81%  x 50%
    Punctuality   67%  x 30%
    Consistency   57%  x 20%
```

The score is broken into its three weighted components so the user can see where to
improve. Below this block the dashboard prints nine rule-based insights, followed by
the category and weekly tables.

Full transcript: [`traces/05_analytics.txt`](traces/05_analytics.txt)

---

## 2. Dashboard — category and weekly tables

![Dashboard tables](screenshots/screenshot_02_dashboard_tables.png)

```text
CATEGORY BREAKDOWN
Category  Total  Done  Open  Late  Rate  Est h  Act h
-----------------------------------------------------
Study        14    12     2     0   86%   23.5   22.5
Work         13    10     3     1   77%   26.0   18.5
Personal      6     5     1     1   83%    5.0    4.5
Health        7     6     1     1   86%    9.2    8.8
Finance       4     3     1     1   75%    2.8    1.5
Errands       6     3     3     1   50%    4.0    3.0

WEEKLY TREND (last 8 weeks)
Week of  Completed  Created  Net
--------------------------------
12 Oct           0        5   -5
19 Oct           7        8   -1
26 Oct           7        7    0
02 Nov           6        6    0
09 Nov           5        6   -1
16 Nov           7        8   -1
23 Nov           4        4    0
30 Nov           3        5   -2
```

---

## 3. Search and filtering (menu `2`)

Filters: keyword `python`, category `Study`, all other filters blank, sorted by
priority.

![Search results](screenshots/screenshot_03_search_results.png)

```text
Keyword (title, tag, description): python
Category: 1) Study  2) Work  3) Personal  4) Health  5) Finance  6) Errands
Choice (number or name, blank = any): 1
...
ID        Title                         Category  Priority  Status     Due         Est  Flags
---------------------------------------------------------------------------------------------
TSK-0002  Complete Python assignment 3  Study     High      Completed  2026-10-22    3  ON TIME
TSK-0009  Solve 10 recursion problems   Study     High      Completed  2026-11-13    2  ON TIME

Showing 2 of 51 task(s).
```

Full transcript: [`traces/02_search_tasks.txt`](traces/02_search_tasks.txt)

---

## 4. Adding a task (menu `1`)

![Add task](screenshots/screenshot_04_add_task.png)

```text
-- ADD TASK ----------------------------------------------------------
Title: Prepare capstone demonstration
Description (optional): Walk the evaluator through the analytics dashboard and report
Category: 1) Study  2) Work  3) Personal  4) Health  5) Finance  6) Errands
Choice: 1
Priority: 1) High  2) Medium  3) Low
Choice: 1
Due date (YYYY-MM-DD) [2026-12-10]:
Estimated hours (0.25-24) [1.0]: 3
Tags (comma separated, optional): demo, capstone
[OK] Task TSK-0051 added.

--------------------------------------------------------------------
  TSK-0051  Prepare capstone demonstration
--------------------------------------------------------------------
  Category     Study
  Priority     High (dynamic score 3)
  Status       Pending
  Due date     2026-12-10  (due in 7 day(s))
  Estimated    3 h
  Actual       -
  Tags         demo, capstone
  Created      2026-12-03 10:54:40
  Description  Walk the evaluator through the analytics dashboard and report
--------------------------------------------------------------------
```

Full transcript: [`traces/01_add_task.txt`](traces/01_add_task.txt)

---

## 5. Completing a task (menu `4`)

![Complete task](screenshots/screenshot_05_complete_task.png)

```text
-- COMPLETE TASK -----------------------------------------------------
ID        Title                             Category  Priority  Status       Due         Est  Flags
---------------------------------------------------------------------------------------------------
TSK-0023  Fix invoice rounding issue        Work      High      In Progress  2026-12-01    3  OVERDUE 2d
TSK-0044  Drop documents at office          Errands   Medium    Pending      2026-11-27  0.5  OVERDUE 6d
TSK-0036  Schedule eye check-up             Health    Medium    Pending      2026-11-30  0.5  OVERDUE 3d
...
Task ID to complete: TSK-0012
Actual hours spent [2]: 2.5
[OK] Task TSK-0012 completed.
[OK] Finished on time — nice work.

--------------------------------------------------------------------
  TSK-0012  Write project synopsis draft
--------------------------------------------------------------------
  Category     Study
  Priority     High (dynamic score 3)
  Status       Completed
  Due date     2026-12-06  (completed 2026-12-03 10:54:44 (-3d vs due))
  Estimated    2 h
  Actual       2.5 h
```

Full transcript: [`traces/03_complete_task.txt`](traces/03_complete_task.txt)

---

## 6. Error handling (menu options and form prompts)

![Error handling](screenshots/screenshot_06_error_handling.png)

```text
Select an option: X
[X] Invalid option. Choose 0-9, S or R.
...
Title: ab
[X] Title must be at least 3 characters.
...
Choice: 9
[X] Choose a number between 1 and 6.
...
Due date (YYYY-MM-DD) [2026-12-10]: 31-12-2026
[X] Invalid date '31-12-2026'. Use YYYY-MM-DD (for example 2026-06-15).
...
Estimated hours (0.25-24) [1.0]: 30
[X] Estimated hours must be between 0.25 and 24 (received 30).
...
Tags (comma separated, optional):
[X] An active task titled 'capstone DEMO task' already exists.
...
Task ID to complete: TSK-9999
[X] No task found with id 'TSK-9999'.
```

Each error is specific, the invalid value is not saved, and the session continues from
the appropriate prompt. Full transcript:
[`traces/04_error_handling.txt`](traces/04_error_handling.txt)

---

## 7. Charts and report generation (menu `8`)

![Report generation](screenshots/screenshot_07_reports.png)

```text
-- GENERATE CHARTS & REPORT ------------------------------------------
[OK] Generated 5 charts in reports.
   - trend      reports\01_completion_trend.png
   - category   reports\02_category_breakdown.png
   - priority   reports\03_priority_status.png
   - hours      reports\04_estimate_vs_actual.png
   - dashboard  reports\05_dashboard.png
[OK] Markdown report: reports\productivity_report.md
```

Full transcript: [`traces/06_charts_report.txt`](traces/06_charts_report.txt)

---

## 8. CSV export (menu `9`)

```text
-- EXPORT CSV --------------------------------------------------------
[OK] CSV snapshot written to ...\tasks_export.csv
```

The export contains 13 columns:

```csv
id,title,category,priority,status,due_date,created_at,completed_at,estimated_hours,actual_hours,overdue,delay_days,tags
TSK-0001,Revise linear algebra notes,Study,High,Completed,2026-10-19,... ,2,2.5,no,0,math; exam
```

Full transcript: [`traces/07_export_csv.txt`](traces/07_export_csv.txt)

---

## 9. Generated charts

| Chart | Preview |
|---|---|
| Completion trend | ![Trend](screenshots/chart_01_completion_trend.png) |
| Category breakdown | ![Category](screenshots/chart_02_category_breakdown.png) |
| Priority status mix | ![Priority](screenshots/chart_03_priority_status.png) |
| Estimate vs actual | ![Hours](screenshots/chart_04_estimate_vs_actual.png) |
| Combined dashboard | ![Dashboard](screenshots/chart_05_dashboard.png) |

---

## 10. Non-interactive reporting mode

`python main.py --report` prints the same dashboard, writes all charts, the Markdown
report and a fresh CSV, then exits with status 0. This is the mode used to regenerate
the committed results:

```text
$ python main.py --report
PRODUCTIVITY OVERVIEW
As of 03 Dec 2026  |  50 tasks tracked
...
  Productivity score: 71.8/100
...
chart [trend    ] -> reports\01_completion_trend.png
chart [category ] -> reports\02_category_breakdown.png
chart [priority ] -> reports\03_priority_status.png
chart [hours    ] -> reports\04_estimate_vs_actual.png
chart [dashboard] -> reports\05_dashboard.png
report           -> reports\productivity_report.md
csv              -> data\tasks_export.csv
```

## 11. Transcript inventory

| File | Session |
|---|---|
| `00_seed.txt` | Seeding 50 demo tasks |
| `01_add_task.txt` | Guided task creation |
| `02_search_tasks.txt` | Keyword + category filtering |
| `03_complete_task.txt` | Listing open tasks and completing one |
| `04_error_handling.txt` | Invalid menu, title, choice, date, hours, duplicate and id |
| `05_analytics.txt` | Text dashboard and insights |
| `06_charts_report.txt` | Chart and report generation |
| `07_export_csv.txt` | CSV export |

Regenerate everything with:

```bash
python scripts/capture_traces.py
python scripts/make_screenshots.py
```
