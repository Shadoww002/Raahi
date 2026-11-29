# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Phase:** **Rajasthan Multi-City Expansion, Google Sign-In & Profile City Switching**
- **Last Updated:** 2026-11-29

---

## Rajasthan Multi-City Expansion Summary
- **5 Rajasthan Cities Live via City-Agnostic Registry (`data/cities/*.json`):**
  - Added **Udaipur** (`215` OSM places, `5` Wikimedia Commons thumbnails), **Jodhpur** (`200` OSM places, `2` Wikimedia thumbnails), **Jaisalmer** (`111` OSM places), and **Pushkar** (`80` OSM places, `2` Wikimedia thumbnails) alongside **Jaipur** (`510` OSM places, `15` Wikimedia thumbnails) — `1,116` total OSM places plus curated local tips.
  - Added city verification checklists (`data/VERIFY_ME_UDAIPUR.md`, `VERIFY_ME_JODHPUR.md`, `VERIFY_ME_JAISALMER.md`, `VERIFY_ME_PUSHKAR.md`) and curated city packs (`data/curated/<city>_{tips,transport,safety,media}.json`) marked `verified: false`, `source: "curated:raahi"`.
- **Backend Multi-City Readiness ([city_loader.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/config/city_loader.py), [cities.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/routers/cities.py), [profile_parser.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/llm/profile_parser.py), [demo_service.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/services/demo_service.py)):** Added `tagline` metadata, deterministic city display ordering, rule-based NL city detection (`Udaipur` / `City of Lakes`, `Jodhpur` / `Blue City`, `Jaisalmer` / `Golden City`, `Pushkar`), and dynamic Demo Mode bootstrap across all 5 cities.
- **Google Identity Services Auth + Email Profile Linking ([auth.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/routers/auth.py), [auth_service.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/services/auth_service.py), [GoogleSignInButton.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/auth/GoogleSignInButton.tsx)):** Added `GET /api/auth/config` and `POST /api/auth/google` ID-token verification via Google `tokeninfo`, optional `RAAHI_GOOGLE_CLIENT_ID` / `NEXT_PUBLIC_GOOGLE_CLIENT_ID` support with Name/Guest fallback, and `traveler_email` filtering on `/api/profiles`.
- **Post-Sign-In Home Planner, City Search & Profile City Switch ([city.ts](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/lib/city.ts), [AppShell.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/AppShell.tsx), [OnboardingFlow.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/onboarding/OnboardingFlow.tsx), [PlanView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/plan/PlanView.tsx)):** Moved Pre-Loaded Demo Trip + previews cleanly inside signed-in Home, added live city search (`#city-search-input`), expanded Saved Profile into a 6-card hub (Plan, How to Reach, Animated Map, Explore, Budget, Safety), and added in-profile + `/plan` city switching.
- **Known Trade-Offs / Limits:**
  - Every seeded OSM place (`0` manually verified) and curated transport/safety/tip entry remains marked `verified: false` / `EST` until reviewed against `data/VERIFY_ME_*.md`.
  - Transport arrival corridors and fares in `data/curated/*_transport.json` are curated estimates (`source: "curated:raahi"`), not live IRCTC/flight APIs.
  - Pushkar (`80` places) and Jaisalmer (`111` places) use town-appropriate validation thresholds (`min_places_threshold`: `75` / `100` vs `150` for larger cities).

---

## Post-M9 UX Polish Summary
- **License-Safe Place Photography (`scripts/fetch_wikimedia_images.py` + `data/curated/jaipur_media.json`):** Enriched `15` Wikidata-linked Jaipur landmarks in `data/places.csv` with real Wikimedia Commons thumbnail URLs (`thumb_url`) and exact artist + CC/PD attributions (`image_attribution`), alongside bespoke Jaipur architectural gradient fallback headers in [PlaceCard.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/places/PlaceCard.tsx) and attributed banners in [PlaceDetailDialog.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/places/PlaceDetailDialog.tsx).
- **Mobile-First Navigation, Transitions & Clean Chrome ([AppShell.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/AppShell.tsx)):** Added fixed 5-tab mobile bottom navigation (`Home`, `Plan`, `Map`, `Budget`, `Safety`) + mobile `Explore`/`Transport` header shortcuts, removed developer `System` link from traveler primary nav (moved to footer), cleaned dev milestone notes from footer, added subtle Framer Motion route transitions (`useReducedMotion`-aware), and added PWA `beforeinstallprompt` install banner.
- **Onboarding & Card Clarity ([OnboardingFlow.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/onboarding/OnboardingFlow.tsx), [ExploreView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/explore/ExploreView.tsx), [TransportView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/transport/TransportView.tsx)):** Added 3-step onboarding progress stepper, Lucide vibe icons, untruncated example prompts, sticky mobile Save bar with "What happens next" cue, deduplicated saved-card CTAs (`View My Itinerary` primary button + quiet ref ID), structured `<SkeletonCard />` / `<SkeletonGrid />` loading states, top-2 factor mini-bars on `PlaceCard`, sample-persona callout banners, and clearer transport deep-link hints.
- **Itinerary, Map HERO, Budget Chart & Safety Desktop UX ([PlanView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/plan/PlanView.tsx), [RouteMapView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/map/RouteMapView.tsx), [RouteMapCanvas.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/map/RouteMapCanvas.tsx), [BudgetView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/budget/BudgetView.tsx), [BudgetDonutChart.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/budget/BudgetDonutChart.tsx), [SafetyView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/safety/SafetyView.tsx)):** Added day theme labels, `?plan_id=...` shareable links, and 1-tap `Log ₹` quick-add expense buttons from itinerary stops (pre-filling `/budget` form); fullscreen toggle, dark-mode CARTO OSM raster tiles, and offline route-sequence fallback on `/map`; zero-dependency interactive SVG Donut Chart + smooth bar animations on `/budget`; and desktop `Copy` buttons + `+91` overseas calling guidance on `/safety`.
- **Mobile Chrome Smoothness & Zero-Overflow Hardening:** Fixed mobile horizontal overflow caused by `-mx-6` sticky bar mismatches and unclipped CSS grid tracks (`min-w-0` across multi-col layouts & `<select>`/`<pre>` elements + `overflow-x: clip`), removed heavy multi-layer mobile `backdrop-blur` compositing & wrapper transforms breaking `sticky` / MapLibre performance, scoped `sw.js` (`raahi-pwa-v2`) to cache only hashed production bundles, optimized 60fps GeoJSON updates in `RouteMapCanvas.tsx`, added `touch-action: manipulation` + `safe-area-inset-bottom`, and added `python scripts/manage.py start` for pre-built production speed.

---

## Milestone 9 Summary

### Done
- Wrote M9 evaluation & SUS math walkthrough: [`docs/concepts/M9-evaluation-and-deliverables.md`](docs/concepts/M9-evaluation-and-deliverables.md).
- Created moderated Usability Kit for **8–10 participants** + standard **10-item System Usability Scale (SUS)** questionnaire & observation log: [`docs/USABILITY_KIT.md`](docs/USABILITY_KIT.md).
- Created strictly timed **<3-minute live demo script** (`2m 45s`) + top 5 viva defense Q&A: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).
- Created report-ready **Mermaid system architecture & sequence diagrams** + 10-shot **Screenshots Checklist**: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- Compiled final **Automated Test & Mobile Lighthouse Report + Known Limitations & Future Work** (Rajasthan multi-city expansion, live rail/air/weather APIs, real bookings & shared expenses): [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md).
- Updated [`docs/SCHEMA.md`](docs/SCHEMA.md) (`curated_transport_json`, `curated_safety_json`) and [`README.md`](README.md) with clean navigation across all final deliverables.

---

## Brutal Honesty & Known Issues (Final Project Audit)
1. **Usability Kit is ready for live cohort execution (`N = 8–10`):** Task scripts and SUS tables are packaged in `docs/USABILITY_KIT.md`, while actual human volunteer SUS participant scores remain to be filled in by running the 10-minute sessions with your peers/evaluators.
2. **All seeded & curated records carry `verified: false` (`0/510` places confirmed):** Price bands, entry fees, transport fare estimates, and emergency numbers are honestly marked `EST` / unverified until reviewed against `data/VERIFY_ME.md` and `data/curated/*.json`.
3. **Screenshots checklist ready for capture:** Exact capture URLs and captions are documented in `docs/ARCHITECTURE.md`, ready to snap once you want PNG figures embedded into your written B.E. project report.
4. **External OSM raster tiles & offline SW bounds:** MapLibre renders live OpenStreetMap tiles when online; PWA caching serves previously visited views/data offline.
5. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Completed Milestones Archive (M0–M8)
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
- **M5:** Built curated intercity transport module, 6-factor ranker, `/transport` UI & deep links (`62` pytest + `7` Vitest passing).
- **M6:** Built 5-category pre-trip budget estimate, SQLite expense tracker & planned-vs-actual `/budget` UI (`64` pytest + `8` Vitest passing).
- **M7:** Built deterministic replanner (`closed`/`rain`/`late`) & `/safety` curated Jaipur panel (`67` pytest + `10` Vitest passing).
- **M8:** Added PWA offline SW & icons, 1-click Demo Mode bootstrap (`/api/demo/bootstrap`), skip-links & WCAG contrast polish (`68` pytest + `12` Vitest passing; Mobile Lighthouse: `Perf 96 / A11y 100 / Best Practices 100 / SEO 100`).
