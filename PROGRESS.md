# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 3 — Deterministic Constraint-Based Itinerary Planner & Plan View** (COMPLETE — awaiting user review & approval before starting Milestone 4)
- **Last Updated:** 2026-11-26

---

## Milestone 3 Summary

### Done
- Wrote M3 concept & step-by-step math doc: [`docs/concepts/M3-itinerary-planner.md`](docs/concepts/M3-itinerary-planner.md).
- Externalized planner limits, meal windows, routing parameters, and optimization constants in [`backend/app/config/planner_config.json`](backend/app/config/planner_config.json) + Pydantic loader ([`planner_config.py`](backend/app/config/planner_config.py)).
- Implemented travel-time & polyline routing service ([`backend/app/services/routing.py`](backend/app/services/routing.py)): optional OSRM public demo client with automatic deterministic fallback to `haversine * 1.35 / 22 km/h`, explicitly flagged `travel_is_estimate=true`.
- Defined `TripPlan`, `PlanDay`, `ScheduledStop`, `RouteLeg`, and `PlanValidationResult` contracts ([`backend/app/models/plan.py`](backend/app/models/plan.py)) and SQLite persistence (`TripPlanORM`, [`plan_service.py`](backend/app/services/plan_service.py)).
- Implemented deterministic two-stage itinerary planner ([`backend/app/planner/engine.py`](backend/app/planner/engine.py)): greedy chronological construction (opening hours, pace/energy caps, morning/afternoon attractions, lunch & dinner windows, group/mobility/diet safety, daily budget) followed by deterministic intra-day 2-opt and cross-day local-search swaps + curated daily tips + stop swap alternatives.
- Implemented independent 10-constraint plan validator ([`backend/app/planner/validator.py`](backend/app/planner/validator.py)).
- Added FastAPI routes (`POST /api/plans/generate`, `GET /api/plans/{plan_id}`, `GET /api/plans/by-profile/{profile_id}`, `POST /api/plans/{plan_id}/swap`).
- Built `/plan` timeline UI (`PlanView.tsx` + `app/plan/page.tsx`) with day tabs, validator badge, travel leg connectors, cost breakdown pills, live stop swapper, OSRM toggle, and shared `PlaceDetailDialog`.
- Verified `54` backend `pytest` tests (including all **20 varied profiles** passing the validator, strict determinism, negative constraint checks, OSRM fallback, and API CRUD/swap), `4` Vitest smoke tests across `3` test files, `tsc --noEmit`, and `next build`.

### Not Done (Upcoming Milestones)
- **M4 (HERO):** Animated route map (MapLibre GL JS, smooth 60fps playback, stop cards, food stops along route, day scrubber).
- **M5:** Curated transport module with deep links.
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0–M3 Audit)
1. **Unverified dataset & estimated costs (`0/522` verified):** All entry fees, stay nightly prices, meal ranges, and unmapped attraction hours remain clearly flagged estimates (`EST`) until verified via `data/VERIFY_ME.md`.
2. **Base stay selection on tight family budgets:** For mid-budget families of 4 (`₹12,000/day`), double-room multiplication (`2 rooms × ₹4,000–₹11,000`) pushes `heritage_haveli` above the `62%` stay budget share, so the planner honestly picks a more affordable `mid_hotel`/`budget_hotel` (e.g., outside core areas if closer properties have higher estimated ranges) to keep the full day within budget.
3. **Rule-based NL parser boundaries (M1 carryover):** Negative exclusions (*"no temples"*) remain unhandled by rule-based NL parsing and default safely in the onboarding form.
4. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Shared `_simulate_day_schedule` simulator:** Both greedy construction and 2-opt local search use the exact same deterministic clock/budget/hours simulator, preventing infeasible swaps from slipping past greedy placement.
2. **Price-range quantile (`0.25 / 0.50 / 0.75`) by budget tier:** Models how budget vs mid vs luxury travelers actually spend within category ranges instead of forcing a single midpoint for everyone.
3. **Deterministic Haversine core optimization + optional OSRM post-enrichment:** Keeps identical inputs 100% reproducible (`plan_a == plan_b`) even when public OSRM servers fluctuate or run offline, while preserving real OSRM road polylines for Milestone 4.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places (`205` attraction, `135` stay, `170` food) + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven unified weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
