# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 2 — Transparent Weighted Recommender & Views** (COMPLETE — awaiting user review & approval before starting Milestone 3)
- **Last Updated:** 2026-11-26

---

## Milestone 2 Summary

### Done
- Wrote M2 concept & step-by-step math doc: [`docs/concepts/M2-recommender-and-views.md`](docs/concepts/M2-recommender-and-views.md).
- Created owner-editable curated Jaipur tips JSON ([`data/curated/jaipur_tips.json`](data/curated/jaipur_tips.json) — 12 entries covering crowd timing, hidden gems, common scams, etiquette, and seasonal/festival closures) and integrated via `curated_tips_json` in `data/cities/jaipur.json` and `backend/app/services/place_loader.py` (522 total unified `Place` records).
- Externalized recommender weights into [`backend/app/config/recommender_weights.json`](backend/app/config/recommender_weights.json) with Pydantic validation (`RecommenderConfig` checks weights sum to `1.0`).
- Implemented ONE unified scoring engine ([`backend/app/recommender/engine.py`](backend/app/recommender/engine.py)) across `stay | food | attraction | tip`, returning per-factor contributions (`vibe_match`, `budget_fit`, `group_and_mobility`, `diet_and_style`, `location_proximity`, `prominence_richness`, `data_trust`), stay affordability guard (`price_min_inr > 1.2 * daily_budget_inr`), spatial distance anchoring (`distance_km`), and configurable demo-mode unverified penalty (`-12.0`).
- Implemented grounded `"why this"` explainer ([`backend/app/llm/explanation_phrasing.py`](backend/app/llm/explanation_phrasing.py)) citing actual top factor contributions, with optional LLM phrasing + guaranteed template fallback.
- Added `/api/recommendations` (`GET` & `POST`) and `/api/recommendations/anchors` endpoints (`backend/app/routers/recommendations.py`).
- Built unified `/explore` 4-tab UI (`ExploreView.tsx`) reusing the single `PlaceCard` + `PlaceDetailDialog` (extended to display match score, km distance to anchor, demo-mode warning, and visual per-factor score breakdown bars) plus quick persona switcher for Family/Solo/Luxury comparison.
- Verified `30` backend `pytest` tests (including M2 recommender differentiation, custom config overrides, spatial anchoring, demo-mode penalty, LLM fallback, and API tests), `3` Vitest smoke tests, `tsc --noEmit`, and `next build`.

### Not Done (Upcoming Milestones)
- **M3:** Deterministic constraint-based itinerary planner + validator + plan view UI.
- **M4:** HERO animated route map (MapLibre GL JS).
- **M5:** Curated transport module with deep links.
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0–M2 Audit)
1. **Unverified dataset (`0/522` verified):** All 510 OSM places and 12 curated tips still have `verified=false` until the owner confirms entries in `data/VERIFY_ME.md` / `data/curated/jaipur_tips.json`. In Demo Mode, all current items receive the unverified penalty equally until at least some places are verified!
2. **Food diet metadata in OSM is sparse:** Only places explicitly tagged `diet:vegetarian`, `diet:vegan`, `diet:jain`, or `veg`/`sweets` in OSM carry explicit diet tags; places without diet tags get a neutral `0.55` score under `veg` (while explicit meat/grill names are filtered/penalized). Confirming top Jaipur restaurants in `VERIFY_ME.md` will sharpen diet filtering further.
3. **Rule-based NL parser boundaries (M1 carryover):** Negative exclusions (*"no temples"*) and multi-part schedules remain unhandled by rule-based NL parsing and default safely in the form.
4. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Stay affordability guard (`price_min_inr > 1.2 * daily_budget_inr`):** Prevents expensive heritage havelis (`₹4,000+/night`) from outscoring budget hostels (`Zostel`) on solo backpacker trips (`₹1,800/day` total) solely due to heritage/photography vibe tags.
2. **External `recommender_weights.json`:** Guarantees zero hardcoded weights (`AGENTS.md`), easy tuning, and verifiable unit tests proving config changes alter rankings.
3. **Curated tips unified as `Place(category="tip")`:** Keeps all 4 views (`stay | food | attraction | tip`) powered by one scoring engine and one `PlaceCard`/`PlaceDetailDialog` UI component.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places (`205` attraction, `135` stay, `170` food) + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
