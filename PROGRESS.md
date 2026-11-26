# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 6 — Budget Estimate + Expense Tracker** (COMPLETE — awaiting user review & approval before starting Milestone 7)
- **Last Updated:** 2026-11-27

---

## Milestone 6 Summary

### Done
- Wrote M6 concept & math guide: [`docs/concepts/M6-budget-and-expenses.md`](docs/concepts/M6-budget-and-expenses.md).
- Added externalized budget defaults (`budget_config.json`, `budget_config.py`: `default_buffer_pct=0.10`, `warn_threshold_pct=0.85`).
- Added SQLite `ExpenseORM` (`trip_expenses`) in `backend/app/models/db_models.py` and Pydantic contracts in `backend/app/models/budget.py` (`BudgetCategory`, `BudgetStatus`, `ExpenseCreateRequest`, `BudgetSummaryResponse`).
- Implemented budget & variance service (`backend/app/services/budget_service.py`) computing bottom-up pre-trip category totals (`stay`, `food`, `transport`, `entry`, `buffer`), optional M5 intercity round-trip attachment, per-day planned-vs-actual variance, utilization percentages, and overspend alerts.
- Exposed REST endpoints (`GET /api/budget/{plan_id}`, `POST /api/budget/expenses`, `DELETE /api/budget/expenses/{expense_id}`) via `backend/app/routers/budget.py`.
- Built `/budget` route (`BudgetPage`, `BudgetView.tsx`) featuring KPI cards (`EST`-badged planned totals), adjustable buffer (`0%–20%`), optional M5 intercity selector, visual Planned-vs-Actual category comparison bars, day-by-day spend grid, 1-click plan stop quick-fill chips, expense form, live SQLite ledger, and delete support. Linked `/budget` in `AppShell.tsx`, `PlanView.tsx`, and `OnboardingFlow.tsx`.
- Added backend budget integration tests (`tests/test_budget.py`) and frontend Vitest test (`frontend/__tests__/budget.test.tsx`).

### Not Done (Upcoming Milestones)
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0–M6 Audit)
1. **Budget baseline inherits unverified `EST` estimates:** Because `stay`, `food`, and `entry` baselines derive from unverified Overpass/curated ranges (`0/510` places verified in `data/VERIFY_ME.md`), the pre-trip total is a planning estimate until live prices are logged in the expense tracker.
2. **Intercity round-trip attachment is query-time per session:** Selecting an M5 origin/option inside `/budget` updates the active view calculation cleanly, but is not saved back into the user's SQLite profile yet.
3. **Curated transport fares & 5-corridor scope (M5 carryover):** Intercity fares and times remain curated static estimates across 5 corridors.
4. **External OSM raster tiles & rule-based NL boundaries (M1/M4 carryover):** MapLibre base tiles require internet access, and negative NL exclusions (*"no temples"*) remain unparsed in fallback mode.
5. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Shared 5-category taxonomy across estimates and expenses (`stay | food | transport | entry | buffer`):** Unexpected purchases logged to `buffer` consume the configurable 10% reserve cleanly without leaving orphan unbudgeted categories.
2. **Zero external charting libraries:** Built clean dual-bar CSS/Tailwind comparison visualizations with tabular INR readouts to keep the Next.js bundle lightweight and avoid new third-party dependencies.
3. **Single source of truth for intercity transit cost:** `budget_service.py` calls `rank_transport_options()` directly rather than duplicating fare estimation math.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
- **M5:** Built curated intercity transport module, 6-factor ranker, `/transport` UI & deep links (`62` pytest + `7` Vitest passing).
