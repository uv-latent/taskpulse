# Phase 4 — Testing and Exception Handling

**Test framework:** Python `unittest` (standard library)
**Total automated tests:** 189
**Result:** `Ran 189 tests in 6.9s — OK`
**Environment:** Windows 11, Python 3.12.10, pandas 2.2.3, Matplotlib 3.11.2

---

## 1. Strategy

| Level | What is covered | Where |
|---|---|---|
| **Unit** | Pure validators, model scoring, serialisation | `tests/test_validation.py`, `tests/test_models.py` |
| **Integration** | Storage + manager CRUD against a real temporary JSON file | `tests/test_storage.py`, `tests/test_task_manager.py` |
| **Analytical** | Metrics, score formula, summaries, insights, empty data | `tests/test_analytics.py` |
| **Output** | Chart generation and PNG validity | `tests/test_charts.py` |
| **Interface** | Menu loop, guided add/complete/delete flows, table layout | `tests/test_cli.py` |
| **Failure injection** | Corrupt JSON, missing backups, malformed records, invalid input loops | storage + CLI tests |

Isolation rules:

- Every test gets a fresh temporary directory and a `TaskRepository` pointed at it.
- The clock is injected (`today=2026-06-15`, `now=lambda: 2026-06-15 12:00`) so no test depends on the real date.
- The chart tests use the Agg backend and assert on file signatures, not pixels.

Run the suite:

```bash
python -m unittest discover -s tests -t . -v
```

| Module | Tests | Result |
|---|---:|---|
| `test_validation.py` | 46 | PASS |
| `test_models.py` | 26 | PASS |
| `test_storage.py` | 20 | PASS |
| `test_task_manager.py` | 46 | PASS |
| `test_analytics.py` | 30 | PASS |
| `test_charts.py` | 3 | PASS |
| `test_cli.py` | 18 | PASS |
| **Total** | **189** | **PASS** |

---

## 2. Representative automated test cases

| ID | Area | Input / action | Expected result | Actual |
|---|---|---|---|---|
| TC-01 | Title (valid) | `"  Read notes  "` | Stored as `"Read notes"` | PASS |
| TC-02 | Title (boundary −1) | `"ab"` (2 chars) | `ValidationError` | PASS |
| TC-03 | Title (boundary) | `"abc"` (3 chars) | Accepted | PASS |
| TC-04 | Title (boundary) | 100 chars | Accepted | PASS |
| TC-05 | Title (boundary +1) | 101 chars | `ValidationError` | PASS |
| TC-06 | Title (invalid) | `"bad\ttitle"` | Control characters rejected | PASS |
| TC-07 | Description | 500 chars / 501 chars | Accepted / rejected | PASS |
| TC-08 | Category | `"study"` | Normalised to `"Study"` | PASS |
| TC-09 | Category (invalid) | `"Hobbies"` | `ValidationError` listing valid values | PASS |
| TC-10 | Date (leap year) | `"2024-02-29"` | Accepted | PASS |
| TC-11 | Date (impossible) | `"2026-02-30"` | `ValidationError` | PASS |
| TC-12 | Date (format) | `"15/06/2026"` | `ValidationError` with format hint | PASS |
| TC-13 | Date (range) | `"1999-12-31"` | Rejected (year < 2000) | PASS |
| TC-14 | Estimated hours (min) | `"0.25"` | Accepted as `0.25` | PASS |
| TC-15 | Estimated hours (below) | `"0.24"` | `ValidationError` | PASS |
| TC-16 | Estimated hours (max) | `"24"` | Accepted as `24.0` | PASS |
| TC-17 | Estimated hours (above) | `"24.5"` | `ValidationError` | PASS |
| TC-18 | Hours (invalid type) | `"two"` | `ValidationError` | PASS |
| TC-19 | Hours (non-finite) | `"nan"`, `"inf"` | `ValidationError` | PASS |
| TC-20 | Actual hours (boundary) | `"0"` | Accepted as `0.0` | PASS |
| TC-21 | Tags | `"Math, math, EXAM"` | `["math", "exam"]` (deduped, lower case) | PASS |
| TC-22 | Tags (boundary) | 5 tags / 6 tags | Accepted / rejected | PASS |
| TC-23 | Tags (length) | 21-character tag | Rejected | PASS |
| TC-24 | Priority score | High, far-future due date | `3` | PASS |
| TC-25 | Priority score | High, overdue 3 days | `5` (3 + 2) | PASS |
| TC-26 | Priority score | Medium, due today | `3` (2 + 1) | PASS |
| TC-27 | Priority score | Low, due in 3 days | `1` (no boost) | PASS |
| TC-28 | Overdue boundary | Due today | Not overdue | PASS |
| TC-29 | Delay | Due 10 Jun, completed 12 Jun | `+2` days | PASS |
| TC-30 | Task round-trip | `Task → dict → Task` | Identical object | PASS |
| TC-31 | Load invalid record | Task with 1 bad record in JSON | 1 valid record loaded, bad one skipped | PASS |
| TC-32 | Add | Two tasks with the same title (case differs) | `DuplicateTaskError` | PASS |
| TC-33 | Add after completion | Reuse title of a completed task | Allowed, new id | PASS |
| TC-34 | IDs | Add three tasks | `TSK-0001`, `TSK-0002`, `TSK-0003` | PASS |
| TC-35 | Update | Unknown field `colour` | `ValidationError` | PASS |
| TC-36 | Update | Change status to Completed | `completed_at` stamped | PASS |
| TC-37 | Update | Completed → Pending | `completed_at` cleared | PASS |
| TC-38 | Complete | Complete twice | `ValidationError` | PASS |
| TC-39 | Reopen | Reopen a pending task | `ValidationError` | PASS |
| TC-40 | Delete | Delete a valid id | Record gone, file saved | PASS |
| TC-41 | Delete (missing) | `TSK-9999` | `TaskNotFoundError` | PASS |
| TC-42 | Search | Keyword in description | Matching task returned | PASS |
| TC-43 | Search | Tag filter `"math"` | Only tagged tasks | PASS |
| TC-44 | Search | No match | Empty list, no crash | PASS |
| TC-45 | Search | Invalid sort value | `ValidationError` | PASS |
| TC-46 | Metrics | Fixed 7-task dataset | 7 total, 3 completed, 1 overdue | PASS |
| TC-47 | On-time rate | 3 completions, 1 on time | `0.333…` | PASS |
| TC-48 | Effort variance | 6.0 h actual vs 5.0 h estimate | `+1.0 h` | PASS |
| TC-49 | Score formula | Components recomputed independently | Matches reported score | PASS |
| TC-50 | Empty analytics | No tasks | All metrics zero, no exception | PASS |
| TC-51 | Weekly series | 8-week window, 3 completions | 8 rows, sum = 3 | PASS |
| TC-52 | Due load | 2 open tasks within 7 days | Sum = 2 | PASS |
| TC-53 | Charts | Demo dataset | 5 PNGs > 5 KB, valid signature | PASS |
| TC-54 | Charts (empty) | No tasks | 5 placeholder PNGs generated | PASS |
| TC-55 | CLI menu | Input `Z` then `0` | Error message, clean exit code 0 | PASS |
| TC-56 | CLI add | Scripted valid form | Task persisted with normalised fields | PASS |
| TC-57 | CLI add (invalid) | Title `"ab"` then valid value | Re-prompts, then saves | PASS |
| TC-58 | CLI complete | Open task + hours `2.5` | Status Completed, actual 2.5 | PASS |
| TC-59 | CLI delete | Answer `n` | Deletion cancelled, task remains | PASS |
| TC-60 | CLI unknown id | Complete `TSK-9999` | Error shown, session continues | PASS |
| TC-61 | CSV export | One overdue + one completed task | 13 columns, `overdue=yes`, actual hours present | PASS |
| TC-62 | Backup | Two saves | One backup containing the previous version | PASS |
| TC-63 | Backup pruning | `max_backups=2`, four saves | Exactly 2 backups kept | PASS |

---

## 3. Boundary value summary

| Field | Invalid below | Valid boundary | Invalid above |
|---|---|---|---|
| Title length | 2 | 3 … 100 | 101 |
| Description length | — | 0 … 500 | 501 |
| Estimated hours | 0.24 | 0.25 … 24 | 24.5 |
| Actual hours | −0.01 | 0 … 24 | 24.01 |
| Tags per task | — | 0 … 5 | 6 |
| Tag length | — | 1 … 20 | 21 |
| Due date year | 1999 | 2000 … 2100 | 2101 |
| Task id | `TSK-1`, `TASK-0001` | `TSK-0001` | `TSK-00001` |

---

## 4. Exception handling matrix

| Exception | Raised when | User sees | System behaviour |
|---|---|---|---|
| `ValidationError` | Field fails a rule | `[X] <specific reason>` | Prompt repeats; nothing saved |
| `TaskNotFoundError` | Id does not exist | `[X] No task found with id 'TSK-0042'.` | Returns to menu |
| `DuplicateTaskError` | Active task has the same title | `[X] An active task titled … already exists.` | Returns to menu |
| `StorageError` | Save/read fails, invalid stored record | `Error: …` at top level | Original file untouched; exit code 2 |
| `TaskPulseError` (base) | Any handled domain failure | `[X] …` | Session continues |
| `KeyboardInterrupt` / `EOFError` | Ctrl+C, closed stdin | `Session ended. Your tasks are saved.` | Exit code 0, no traceback |
| Unexpected exception | Programming error | `Unexpected error …` + log hint | Traceback written to `logs/app.log`, exit code 2 |

Recovery behaviour is verified by tests:

| Failure injection | Expected | Actual |
|---|---|---|
| Overwrite `tasks.json` with `{ this is not json` | Newest backup restored; corrupt file quarantined | PASS |
| Corrupt file and no backups | Empty list, `.corrupt-` file kept, no crash | PASS |
| JSON root is a string | Recovery path triggered | PASS |
| Task record missing `category/priority/status/due_date` | Bad record skipped, valid records kept | PASS |
| `tasks.json` is whitespace only | Treated as empty | PASS |
| Legacy bare JSON list | Loaded successfully | PASS |

---

## 5. Manual test records

| ID | Scenario | Steps | Observed | Result |
|---|---|---|---|---|
| MT-01 | First run | Delete `data/tasks.json`, run `python main.py` | Demo dataset auto-loaded, 50 tasks in banner | PASS |
| MT-02 | Add task | Menu `1`, enter valid values, accept defaults | `[OK] Task TSK-0051 added.` then detail block | PASS |
| MT-03 | Filter | Menu `2`, keyword `python`, category `Study` | 2 matching rows, “Showing 2 of 51” | PASS |
| MT-04 | Invalid input | Title `ab`, category `9`, date `31-12-2026`, hours `30` | Four distinct error messages, form continues | PASS |
| MT-05 | Complete | Menu `4`, task `TSK-0012`, hours `2.5` | Status completed, on-time message | PASS |
| MT-06 | Dashboard | Menu `7` | KPIs, score 71.8/100, 9 insights, category and weekly tables | PASS |
| MT-07 | Charts | Menu `8` | 5 PNGs and Markdown report written to `reports/` | PASS |
| MT-08 | CSV | Menu `9` | `data/tasks_export.csv` refreshed | PASS |
| MT-09 | Ctrl+C | Press Ctrl+C at the menu | “Session ended. Your tasks are saved.”, no traceback | PASS |
| MT-10 | Read-only log folder | Not applicable to normal use; storage errors surface as `StorageError` | Documented behaviour | N/A |

Evidence: full transcripts in [`docs/traces`](traces), screenshots in
[`docs/screenshots`](screenshots), annotated walkthrough in
[`docs/output_traces.md`](output_traces.md).

---

## 6. Residual risks

1. **Concurrent writers** — two app instances saving at once could overwrite each
   other. Out of scope for a single-user console tool; the atomic write prevents
   partial files, and backups limit data loss.
2. **Clock changes** — streak and overdue logic depend on the system date; changing
   the clock mid-session can shift results.
3. **Very large datasets** — pandas handles them, but JSON is re-read on each
   mutation, so bulk imports should use a script rather than the menu.
4. **Screenshot provenance** — screenshots are rendered from real captured
   transcripts; if a reviewer requires OS-level screenshots, run the app and capture
   the same menu options.
