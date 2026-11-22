# NeuroShift Code Map

Last local orientation review: 2026-10-30. Keep this file concise; scheduling policy belongs in [SCHEDULING_RULES.md](SCHEDULING_RULES.md), with project instructions in the root `AGENTS.md`.

## Main Python application

- `01run_neuroshift.bat` launches `gui.app` using the user's Miniconda `neuroshift` environment. `gui/app.py` exposes monthly generation, finalized-history import and personal calendars; background threads report through a queue. The unused existing-workbook improvement option and all its UI handlers/state were removed on 2026-11-02 at the user's request.
- `core/config.py` identifies the template/backend, availability, clinic-calendar, and history Google workbooks and the service-account file. `core/data.py` provides lazy Google access, retry/backoff, cached tables, and history writes.
- `gui/calendar_window.py` adds the visible personal-calendar screen from the main header button. `core/personal_calendars.py` reads finalized workbooks, computes hours using canonical holidays and renders personal feeds; `core/calendar_publisher.py` previews changes and publishes monthly snapshots while preserving other months and links. It is separate from roster generation. See [CALENDAR_PUBLISHING.md](CALENDAR_PUBLISHING.md).
- `core/constants.py` holds shift order for initial filling, compatible same-day pairs, weekday/recency tuning, the simple-form toggle, email-to-canonical-name mappings, and senior-role overrides independent of on-call capability. Other business constants also live in `assign2.py`, `elig_utils.py`, `scheduling_exceptions.py`, and `export/excel.py`.
- `core/availability_simple_parser.py` translates latest form rows into date-specific blocks and preferred dates, including important markers. `core/availability.py` is a small data-access wrapper.
- `core/clinic_calendar.py` maps monthly hospital diary entries through `מפת מרפאות` into clinic dates, staffing counts, and owners. `core/holiday_utils.py` separates rest days, explicit/inferred eves, informational labels, and rest days that do not create an eve.
- `core/roster.py` creates the date/shift grid with `Needed`, `SoftCap`, and `Assigned`. Required staffing uses the effective holiday weekday while displayed weekdays remain actual weekdays.
- `core/elig_utils.py` caches worker capabilities and availability. `core/eligibility2.py` checks capability, availability, clinics, rest, adjacent resident nights, and same-day combinations.
- `core/assign_utils.py` expands fixed assignments, filters availability, scores candidates, couples Gandelman's EEG work, and writes the idle-worker ledger.
- `core/assign2.py` is the main generation engine (over 10,000 lines). It injects fixed/calendar assignments, seeds preferred nights, fills shifts, and performs bounded cleanup/refill and balancing passes. Its nested helpers cover resident metrics, swaps/chains, request recovery and causal audit events, senior duties/Fridays, personal rules, rotation reserves, and alternate-day markers.
- Resident objectives are represented by `ResidentNightMetrics` and `RESIDENT_PRIORITY_STAGES`; previous-month total compensation is inside the total-fairness metric. Request recovery can protect a completed stage prefix or the entire final core.
- `core/scheduling_exceptions.py` contains the exact fixed-pair Yom Kippur 2026 exception and its serialized representation. Do not generalize it to other dates.
- `core/resident_limits.py` validates `כללים אישיים` rows with `שיבוץ=תורנויות לילה`, compiles combined minimum/maximum ranges, supplies cap checks and minimum-preservation/shortfall helpers, and validates the final upper bounds. Equal bounds request exact monthly counts. Mandatory minimum placement reuses `assign2.py` personal-rule logic; shortfalls appear in GUI logs and the existing duty-audit exceptions section.
- `core/history_importer.py` reads finalized Excel calendars and duty sheets, deduplicates `(Date, Name, Shift)`, summarizes a month, and replaces that month's Google history rows.
- `core/optimizer.py` remains a separate legacy utility with its own cleanup/refill and resident-balance implementation, but is no longer exposed or imported by the GUI. Do not assume it uses every safeguard from `assign2.auto_assign`.

## Excel and VBA

- `core/export/__init__.py` selects `export/excel.py`; `export/origexcel.py` is the older exporter and is not selected there.
- `export/excel.py` reuses `templates/neuroshift_template.xlsm`, preserves VBA, builds the month/duty/worker/Friday/consultation sheets and the three-section duty explanation sheet, writes linked formulas and summary tables, and saves through a temporary file.
- The working `תורנויות` summary panel is protected by project instructions. Assignment explanations use exact date/shift/worker keys; unmet requests use the scheduler's causal audit attributes when available.
- `Module2.bas` recolors duplicate assignments and night/off/rotation overlaps. `tools/update_template_vba.ps1` imports that module and wires worksheet events through hidden Excel COM. The GUI can refresh a stale template before export.
- An older `Module2.bas` also exists under the October 2025 roster archive; it uses fixed row blocks and is separate from the current module.

## Availability web app

Location: `../סידורי עבודה/Google sheets/Apps_Script_Code/` relative to the Python project.

- `Backend_Main.js` serves `Index.html`; `Backend_Database.js` manages team identities/aliases, clean requests, holidays, and legacy migration; `Backend_Utils.js` formats dates.
- `Backend_API.js` handles submission locks, the active roster month, archiving, submissions, prior submissions, request statuses/bulk management, manager users, and email functions.
- `Vacation_Requests_Clean` is the detailed request store. `תגובות לטופס 1` is the scheduler-facing projection for the active `ROSTER_MONTH`; regular and important preferences must survive that projection separately.
- `Index.html`, `UI_CSS.html`, `UI_JS_Main.html`, and `UI_JS_Utils.html` implement the Hebrew form, Flatpickr calendars, important-date stars, team heatmaps, manager calendar/statistics, team editing, and request/email controls.
- `Debug.js`, `DebugHolidays.js`, `tmp_init.txt`, and `tmp_vars.txt` are support/debug files. `.clasp.json`, `appsscript.json`, and `deploy.bat` describe deployment. Existing deployment notes explain that pushing source alone does not update the production `/exec` version.

## Other local code

- `../ShiftMacro/` contains the older Google Apps Script scheduler: month creation, legacy availability expansion, fixed/preferred assignments, eligibility, load tracking, automatic assignment, holiday updates, and sheet presentation. Its shift labels and rules differ from the Python engine. Helpers and holiday function names are duplicated across files; do not mix implementations casually.
- `../automation/outputs/neuro_shift_export_automation.py` is a separate manual clinic-export preparation/upload tool. Its launchers select a month/export file; the script sorts the original sheet using Excel COM, uploads it to the clinic-calendar workbook, then recreates a filtered local sheet.
- Credential locations: Python `svc.json`; automation `credentials.json` and `token.json`. Values were not included in this review or this map.
- `tests/` contains 13 focused test modules covering parsing, caches/retries, eligibility/rest, holidays, resident priority rules and sandwiches, rotation reserves, date-bounded exceptions, senior Fridays, worker identity/roles, configurable combined night caps, and Excel formulas/audit output.

## Review boundary and future work

- The 2026-10-30 request was local code/configuration familiarization for later questions, without suggesting changes to existing assignments. No generation, existing-roster optimization, Google access, deployment, or email functions were executed.
- Static parsing checked 33 project Python files and JavaScript/inline script blocks. Test definitions/assertions were inspected; tests were not executed. This is an orientation map, not a guarantee that every behavior is correct.
- Existing uncommitted application/template/test changes were present and preserved. This review only added this map and its documentation link.
- Worker-status notes in older documentation are dated context. Resolve discrepancies against the latest user instructions and the relevant source before assuming current worker availability. Historical `TODO.txt` items are not new scheduling instructions.
- Follow-up on 2026-10-30: implemented Glinskaya's senior role/blue summary placement, Dalal's green placement and canonical email mapping, and adjusted available-worker formulas. All 113 unit tests passed without generating a roster; the test harness suppressed the generator's import-time production-log handler. Relevant worker/team rows and personal-rule headers were checked read-only in Google Sheets. See the dated worker-role and monthly-limit notes in `SCHEDULING_RULES.md`.
- Later follow-up on 2026-10-30: added Google-configurable combined resident-night caps and preserved Khadija's existing 5 in `כללים אישיים`. All 124 unit tests passed with full generation and Google authorization blocked in the test harness. Existing roster files remain unchanged. The user explicitly selected future exports only for the earlier name/role changes.
- Exact-count correction on 2026-10-30: the user intends equal monthly minimum and maximum. Removed the earlier upper-bound-only restriction and implemented constrained minimum placement/protection and explicit shortfall reporting. Live ranges parsed read-only as Khadija 6–6, Shir 5–5, Dalal 5–5. All 132 unit tests pass; no generation, optimization, or Google value changes were performed.
