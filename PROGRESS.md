# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 4 — HERO Animated Route Map** (COMPLETE — awaiting user review & approval before starting Milestone 5)
- **Last Updated:** 2026-11-26

---

## Milestone 4 Summary

### Done
- Wrote M4 concept & math guide: [`docs/concepts/M4-animated-route-map.md`](docs/concepts/M4-animated-route-map.md).
- Logged and installed `maplibre-gl` (`^5.3.0`) in `frontend/package.json` and [`docs/DEPS.md`](docs/DEPS.md).
- Implemented local tangent-plane corridor food-stop matching (`backend/app/services/route_corridor.py`): computes exact point-to-segment distance and normalized route progression `route_progress ∈ [0, 1]` along each day's polyline, honoring `diet` constraints and returning top food stops within `0.85 km` of the route.
- Added `GET /api/plans/{plan_id}/map-data` endpoint (`CorridorFoodStop`, `PlanMapData`) + corridor geometry tests (`tests/test_route_corridor.py`).
- Built pure route arc-length parameterization & interpolation library (`frontend/lib/routeAnimation.ts`).
- Built `RouteMapCanvas.tsx` with OpenStreetMap raster tiles, GeoJSON layers (`route-full`, `route-completed`, `corridor-food`, numbered `stops`, animated `traveler-marker`), imperative 60fps `requestAnimationFrame` updates (`useImperativeHandle`), smooth camera tracking (`easeTo` / `Fit Day`), and graceful SVG fallback when WebGL is disabled.
- Built mobile-first `RouteMapView.tsx` (`/map`) with Play/Pause, Next/Prev Stop, `1×`/`2×`/`4×` speed toggle, interactive Day Scrubber, clickable stop pills, OSRM road geometry toggle, synced active stop card + leg travel time HUD, and "Food Along This Route" cards lighting up as the traveler passes their route mark.
- Added `/map` link in `AppShell.tsx` and direct **Animate Route Map** CTA in `PlanView.tsx`.
- Verified `57` backend `pytest` tests, `6` Vitest tests across `4` files, `tsc --noEmit`, `next build`, and live `/map` + `/api/plans/{id}/map-data` proxy smoke test.

### Not Done (Upcoming Milestones)
- **M5:** Curated transport module with deep links.
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0–M4 Audit)
1. **Unverified dataset (`0/522` verified):** All entry fees, stay nightly prices, meal ranges, and unmapped attraction hours remain clearly flagged estimates (`EST`) until confirmed in `data/VERIFY_ME.md`.
2. **External OSM raster tiles require internet:** MapLibre renders live OpenStreetMap raster tiles (`tile.openstreetmap.org`). Offline environments or strict firewalls will see the route overlays over an empty background (with SVG fallback when WebGL itself is unavailable).
3. **Rule-based NL parser boundaries (M1 carryover):** Negative exclusions (*"no temples"*) remain unhandled by rule-based NL parsing and default safely in the onboarding form.
4. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Direct imperative MapLibre GeoJSON `setData()` in `requestAnimationFrame`:** Avoids 60Hz React virtual-DOM re-renders while keeping the scrubber HUD smoothly synchronized at ~8–10 Hz.
2. **Corridor food-stop detection via local equirectangular point-to-segment projection:** Fast, deterministic, zero extra spatial database dependencies, and cleanly unit-testable.
3. **Graceful non-WebGL SVG route fallback:** Guarantees headless test suites (`jsdom`) and WebGL-restricted devices render a clean interactive route preview without crashes.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
