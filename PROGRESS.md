# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 7 — Dynamic Re-Planning & Safety Panel** (COMPLETE — awaiting user review & approval before starting Milestone 8)
- **Last Updated:** 2026-11-27

---

## Milestone 7 Summary

### Done
- Wrote M7 concept & logic guide: [`docs/concepts/M7-replan-and-safety.md`](docs/concepts/M7-replan-and-safety.md).
- Created owner-editable curated safety dataset ([`data/curated/jaipur_safety.json`](data/curated/jaipur_safety.json)) containing 5 India/Rajasthan emergency helplines (`112`, `100`, `108`, `1091`, `1363`), 5 neighborhood area cautions aligned to `jaipur.json` zones, and 4 common tourist scam alerts — all explicitly flagged `verified: false`, `source: "curated:raahi"`, and `confidence`.
- Extended `CityConfig` (`curated_safety_json`) in `backend/app/config/city_loader.py` and added `backend/app/models/safety.py`, `backend/app/services/safety_service.py`, and `GET /api/safety` (`backend/app/routers/safety.py`).
- Extended `_simulate_day_schedule` in `backend/app/planner/engine.py` with `day_start_override_min` and implemented deterministic replanning in `backend/app/planner/replanner.py` for:
  - **Closed stop (`closed`)**: swaps closed attraction/meal for best feasible alternative nearby without duplicates.
  - **Rain (`rain`)**: swaps `outdoor` stops for `indoor` / `mixed` sheltered venues while preserving meals, energy, and hours.
  - **Running late (`late`)**: shifts day departure by `+15..360 min` and drops only lowest-scoring attractions if required to satisfy closing windows.
- Added `POST /api/plans/{plan_id}/replan` (`ReplanRequest`, `ReplanResponse`) persisting repaired & re-validated itineraries in SQLite.
- Built interactive `DayReplanPanel.tsx` inside `/plan` (`PlanView.tsx`, also removing a duplicate header CTA link found during integration) and created the dedicated `/safety` panel (`SafetyView.tsx` + `app/safety/page.tsx`) with direct `tel:` links and plan-zone highlighting. Linked `/safety` in `AppShell.tsx`.
- Added unit/API tests (`tests/test_replan_and_safety.py`) and Vitest smoke tests (`frontend/__tests__/replan_safety.test.tsx`).

### Not Done (Upcoming Milestones)
- **M8:** Performance (Lighthouse mobile >= 85), PWA offline cache, accessibility pass, demo mode with pre-loaded sample trip.
- **M9:** Usability kit (8–10 user script, SUS questionnaire), 3-minute demo script, architecture diagram, screenshots list.

---

## Brutal Honesty & Known Issues (M0–M7 Audit)
1. **Curated safety numbers & scam guidance are unverified (`verified: false`):** Emergency helplines (`112`, `100`, `108`, `1091`, `1363`) and neighborhood hours/cautions should still be verified by the owner before deployment and marked `verified: true` in `jaipur_safety.json`.
2. **In-day rain check relies on OSM `indoor_outdoor` classification:** Many OSM heritage polygons lack explicit `indoor=yes` tags (`indoor_outdoor` is mapped heuristic-first by subcategory like museum vs fort); when few strict `indoor` substitutes fit opening hours/budget, sheltered `mixed` palaces/markets are used.
3. **Unverified prices/estimates & curated transport limits (M0/M5/M6 carryovers):** All Overpass attractions/stays/food items (`0/510` verified in `VERIFY_ME.md`) and 5 intercity transport corridors remain flagged `EST` / unverified.
4. **External OSM raster tiles & rule-based NL boundaries (M1/M4 carryover):** MapLibre base tiles require internet connectivity, and negative exclusions (*"no temples"*) remain unparsed in fallback mode.
5. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Separate `replanner.py` calling `_simulate_day_schedule()` and `validate_plan()`:** Guarantees repaired days never violate opening hours, diet, mobility, or daily budget caps, without inflating `engine.py`.
2. **Dedicated `jaipur_safety.json` referenced by `CityConfig`:** Keeps safety guidance cleanly separate from place-recommendation scoring while remaining 100% city-agnostic for multi-city expansion.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
- **M5:** Built curated intercity transport module, 6-factor ranker, `/transport` UI & deep links (`62` pytest + `7` Vitest passing).
- **M6:** Built 5-category pre-trip budget estimate, SQLite expense tracker & planned-vs-actual `/budget` UI (`64` pytest + `8` Vitest passing).
