# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 5 — Transport to Jaipur Module** (COMPLETE — awaiting user review & approval before starting Milestone 6)
- **Last Updated:** 2026-11-27

---

## Milestone 5 Summary

### Done
- Wrote M5 concept & math guide: [`docs/concepts/M5-transport-module.md`](docs/concepts/M5-transport-module.md).
- Created owner-editable curated corridor dataset ([`data/curated/jaipur_transport.json`](data/curated/jaipur_transport.json)) covering 3 arrival hubs (`Jaipur Junction Railway Station (JP)`, `Jaipur International Airport (JAI)`, `Sindhi Camp Central Bus Stand`) and 5 origin corridors (`delhi`, `mumbai`, `bengaluru`, `ahmedabad`, `udaipur`) across `train`, `flight`, `bus`, and `car`, with `verified: false`, `confidence`, `source: "curated:raahi"`, and official outbound booking links (`IRCTC`, `NTES`, `RSRTC`, `redBus`, `Google Flights`, `OpenStreetMap Directions`).
- Extended city manifest [`data/cities/jaipur.json`](data/cities/jaipur.json) and `CityConfig` (`backend/app/config/city_loader.py`) with `curated_transport_json` so transport remains 100% city-agnostic.
- Externalized 6 scoring weights into `backend/app/config/transport_weights.json` validated via `TransportWeights` (`backend/app/config/transport_config.py`).
- Implemented Pydantic transport contracts (`backend/app/models/transport.py`), transparent 6-factor ranker (`backend/app/services/transport_service.py`), and REST endpoints `GET /api/transport/origins`, `GET /api/transport`, and `POST /api/transport/rank` (`backend/app/routers/transport.py`).
- Extracted shared demo personas to `frontend/lib/personas.ts` and built `TransportView.tsx` + `/transport` route with origin corridor switcher, traveler persona switcher, preferred-mode filter, active weights bar, `EST`-badged pricing & door-to-door time cards, factor-grounded `"Why this"` text, expandable 6-factor score math bars, Jaipur arrival gateway notes, and outbound booking links. Linked `/transport` in `AppShell.tsx`, `OnboardingFlow.tsx`, and `PlanView.tsx`.
- Added 5 backend unit/integration tests (`tests/test_transport.py`) and 1 frontend Vitest smoke test (`frontend/__tests__/transport.test.tsx`).

### Not Done (Upcoming Milestones)
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0–M5 Audit)
1. **Curated transport fares & durations are unverified static estimates (`verified: false`):** Live train Tatkal/dynamic fares, flight surge pricing, and monsoon/fog road delays fluctuate daily. All fares and door-to-door times are flagged `EST`, and users are pointed directly to official booking portals to verify live fares.
2. **Five curated origin corridors only:** Origins outside `Delhi NCR`, `Mumbai`, `Bengaluru`, `Ahmedabad`, and `Udaipur` (e.g., Kolkata, Pune, Chennai) are not yet listed in `data/curated/jaipur_transport.json`; adding a new origin requires only editing the JSON file.
3. **Zero live place verification (M0–M4 carryover):** `510`+ places remain marked unverified (`verified: false`) until reviewed against `data/VERIFY_ME.md`.
4. **External OSM raster tiles & rule-based NL boundaries (M1/M4 carryover):** MapLibre base tiles require internet access, and negative NL exclusions (*"no temples"*) remain unparsed in fallback mode.
5. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Curated JSON + official deep links over live scraping/paid APIs:** Keeps Raahi 100% free, fast, deterministic in tests, and compliant with `AGENTS.md` zero-invented-facts rules.
2. **Door-to-door hours instead of pure air time:** Includes realistic ~2h airport buffer so travelers from nearby cities like Delhi see fair flight vs express rail trade-offs.
3. **Per-person vs per-vehicle pricing unit:** Automatically models why solo travelers favor express rail/buses while groups of 4 get strong value from private highway cabs.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
