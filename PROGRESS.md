# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Phase:** **Product Experience & UX Transformation Complete on `main`**
- **Last Updated:** 2026-12-10
- **Branch:** `main` *(local feature enhancements implemented cleanly on `main`; not pushed)*

### Product Experience & UX Transformation (Phases 1–5 Complete)
- **Phase 1 — Centralized Trip Workspace (`TripDashboardHeader`, `SavedPlacesPanel`, `TripWorkspaceBar`, `PlanView`):**
  - Added [TripDashboardHeader.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/trip/TripDashboardHeader.tsx) as the trip home dashboard surfacing destination, date span, traveler group count, computed status (`Upcoming` / `Ongoing` / `Completed`), visual day progress strip, real non-fabricated KPIs (`Est. Trip Cost`, live `Remaining Budget`, `Planned Activities`, `Upcoming Activity`), base stay, and schedule health reminders.
  - Updated [PlanView.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/plan/PlanView.tsx) with Morning / Afternoon / Evening period dividers, Expand All Days collapsible accordion mode, live budget fetching, docked `#assistant` and `#saved-places` sections, and bookmark integration across [TripWorkspaceBar.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/trip/TripWorkspaceBar.tsx).
- **Phase 2 — Context-Aware In-Trip AI Travel Helper (`assistant` router, `travel_assistant.py`, `TripAssistantPanel`):**
  - Added owner-scoped `POST /api/assistant/query` ([assistant.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/routers/assistant.py)) backed by [travel_assistant.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/llm/travel_assistant.py) with deterministic grounding across active itinerary timing, excluded visited stops, remaining budget variance, weather/rain honesty, safety context, optional GPS opt-in fallback, confirmable replan/add actions, and deterministic LLM-failure fallback.
  - Built [TripAssistantPanel.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/assistant/TripAssistantPanel.tsx) inside the Trip Workspace with trip-scoped quick prompts, `sessionStorage` turn persistence, optional geolocation opt-in, mini place cards (`Details`, `Save`, `Add to Day N`, `Map`), and explicit action confirmation buttons.
- **Phase 3 — Enriched Attraction & Place Details + Saved Places (`saved_places`, `PlaceCard`, `PlaceDetailDialog`):**
  - Added database table `saved_places` (`SavedPlaceORM`, migration `0004_saved_places`) and owner-scoped `GET/POST/DELETE /api/saved-places` ([saved_places.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/routers/saved_places.py)) synced with [tripContext.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/lib/tripContext.tsx) and rendered via [SavedPlacesPanel.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/trip/SavedPlacesPanel.tsx).
  - Expanded [PlaceDetailDialog.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/places/PlaceDetailDialog.tsx) with previous-stop leg transit metrics + Directions link, weekday closing notices, Indian/Student/Foreign fee tiers, collapsible weekday schedule + nearby picks + field-level provenance (`Confirmed` / `Estimated range` / `Unavailable / Not listed`, `Source`, `Last verified`), and direct `Save Place`, `Add to Day N`, `Replace`, and `Show on Map` actions.
- **Phase 4 — Effortless Direct & Preview-First Natural-Language Editing (`editor.py`, `chat_editor.py`, `/edit-preview`, `ChatEditorPanel`):**
  - Extended [editor.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/planner/editor.py) and `POST /api/plans/{plan_id}/edit` with `REPLACE_STOP`, `MOVE_STOP` (`target_day_number`), and `UPDATE_DURATION` (`duration_min` overrides in [engine.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/planner/engine.py)), added `POST /api/plans/{plan_id}/edit-preview` returning non-persisted `PlanChangeDiff` deltas (`travel_time_delta_min`, `cost_delta_inr`, `changes_summary`), and hardened lock preservation across multi-day trim adjustments.
  - Upgraded [chat_editor.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/llm/chat_editor.py) (`"Keep the first two stops unchanged"`, `"tomorrow"`, `"Move ... to evening"`, `"Reduce travel time"`, `"Add a sunset viewpoint"`, `"Add more food experiences"`, `preview_only`) and [ChatEditorPanel.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/components/plan/ChatEditorPanel.tsx) (`Preview first` confirmation diff box with `Accept & Save` / `Reject`), plus direct duration selectors, Move-to-Day controls, and HTML5 drag-and-drop alongside keyboard `↑`/`↓` arrows in `PlanView.tsx`.
- **Phase 5 — Verification & Documentation Sync:**
  - Verified **2026-12-10** after all code edits: `86 passed` in backend `pytest` (`15` test files including [test_assistant_and_workspace_editing.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/tests/test_assistant_and_workspace_editing.py)), `26 passed` in frontend Vitest (`11` test files including [trip_workspace_assistant.test.tsx](file:///c:/Users/sanju/OneDrive/Desktop/Travel/frontend/__tests__/trip_workspace_assistant.test.tsx)), `npx tsc --noEmit` exit `0`, `next build` compiling all `11/11` App Router routes cleanly (`exit 0`), and `validate --city all` passing all 5 cities (`452 / 195 / 170 / 105 / 73`).

### Recent Follow-Up Polish & Documentation Sync (`main`)
- Marked all 5 Rajasthan place datasets (`jaipur`: `452` + `12` tips, `udaipur`: `195` + `7` tips, `jodhpur`: `170` + `5` tips, `jaisalmer`: `105` + `4` tips, `pushkar`: `73` + `4` tips) owner-verified (`verified=true`, `verification_status=verified`, `last_verified_date=2026-12-10`) via new `scripts/verify_places.py` CLI + regenerated `data/VERIFY_ME*.md` checklists + updated `tests/test_places_schema.py` gate.
- Removed technical `Verified` / `Unverified · Est.` / `Unverified · Unknown` pills from traveler UI (`PlaceCard`, `PlaceDetailDialog`, `PlanView` stop rows, `SafetyView`, `design-system`) while retaining provenance tracking cleanly in the backend/CSVs.
- Consolidated local repository to single branch `main` (`feat/product-hardening-v2` merged via GitHub PR #1 and deleted locally).
- Extended `backend/app/llm/chat_editor.py` (`"lighter"`, `"light"`, `"slow down"`, `"chill"`, `"fewer stops"`) + regression check in `tests/test_quality_eval.py`.
- Bumped `frontend/public/sw.js` to `raahi-pwa-v13` and excluded private/authenticated `/api/*` endpoints from Service Worker HTTP caching.
- Updated `Makefile` and `scripts/manage.py` (`validate --city all`, `clean --city all`, `all` running all 5 city validators + `pytest` + `tsc` + `vitest`).
- Synchronized `README.md`, `docs/DEPLOY.md` (with Render stale-deploy / `RAAHI_DB_URL` guide), `docs/SCHEMA.md`, `docs/ARCHITECTURE.md`, `docs/TEST_REPORT.md`, `docs/DEMO_SCRIPT.md`, `docs/DESIGN_SYSTEM.md`, and `docs/USABILITY_KIT.md` with exact verified counts (`82` backend `pytest` tests across `14` files, `21` frontend `vitest` tests across `10` files, `tsc` + `next build` exit `0`, 5-city CSV counts `452 / 195 / 170 / 105 / 73`).

### Milestone History: Product Hardening & Feature Completion (Phases A–D)
- **Phase A — Security, Ownership, Migrations, Rate Limits & Logging (`c696eab`):**
  - Added backend session authentication (`POST /api/auth/guest`, cookie/Bearer support), server-side ownership checks on private profiles/plans/expenses, opaque read-only trip sharing (`shr_*` with PII scrubbed), sliding-window `429 Retry-After` rate limiting, `enable_demo_mode` gate, structured logging, and SQLite legacy schema migration (`backend/app/models/migrations.py`).
  - Added isolation and auth regression suite in `tests/test_security.py`.
- **Phase B — 5-City Data Trust, Parser, Recommender & Deterministic Planner (`be2a21a`):**
  - Cleaned noisy commercial outlets, supermarkets, neighborhood shrines, and Western QSR chains across all 5 Rajasthan cities; added curated landmark metadata (`data/curated/*_landmarks.json`), honest `verification_status` (`verified` / `estimated` / `unknown`, with `verified=False` preserved for unverified entries), weekday opening hours parsing (`opening_hours_by_day`, `closed_weekdays`), and visitor-tier entry fees (`indian` / `student` / `foreign`).
  - Upgraded `validate_places.py` datasets: Jaipur (`452`), Udaipur (`195`), Jodhpur (`170`), Jaisalmer (`105`), Pushkar (`73`) — all passing validation.
  - Upgraded `backend/app/llm/profile_parser.py` (exact family component summing `adults + children + seniors`, vibe negations, diet separation, city & student budget detection), `backend/app/recommender/engine.py` (diet exclusions, heritage significance, must-see prioritization, zero misleading OSM tag inflation), and deterministic planner/editor (`backend/app/planner/engine.py`, `validator.py`, `replanner.py`, `editor.py`, `quality_eval.py`) supporting weekday closures, heat-aware outdoor scheduling, evening experiences, incremental edits (`POST /api/plans/{id}/edit`), conversational edits (`POST /api/plans/{id}/chat-edit`), and itinerary quality evaluation.
- **Phase C & D — Trip-Centric UX, Multi-City Circuits, In-Trip Companion & Offline Resilience:**
  - Built open value-first Homepage (`frontend/components/onboarding/OnboardingFlow.tsx`) with single-city and multi-city Rajasthan circuit mode (`MultiCityCircuitCard.tsx` backed by `POST /api/plans/circuit`), date inputs, traveller composition steppers, fee tier, and safety priority.
  - Added unified `ActiveTripProvider` (`frontend/lib/tripContext.tsx`), unified trip workspace navigation (`TripWorkspaceBar.tsx`), interactive itinerary controls (`PlanView.tsx`: lock/unlock, reorder, remove, add stop, partial refresh, undo, `ChatEditorPanel.tsx`), Live `"What Should I Do Next?"` in-trip companion (`InTripAssistant.tsx`), trust distinction badges (`PlaceCard.tsx`, `PlaceDetailDialog.tsx`), read-only `?share=` view, offline trip download bundle, and offline expense queue with sync (`BudgetView.tsx`).
- **Verification Summary (Observed 2026-12-10):**
  - Backend `pytest`: `86 passed` across `15` files in `tests/` (including `tests/test_assistant_and_workspace_editing.py`, `tests/test_security.py`, `tests/test_quality_eval.py`, `tests/test_multi_city.py`).
  - Dataset validator (`scripts/validate_places.py`): passed for `jaipur` (`452`), `udaipur` (`195`), `jodhpur` (`170`), `jaisalmer` (`105`), `pushkar` (`73`).
  - Frontend typecheck (`npx tsc --noEmit`: exit `0`), Vitest (`npm test -- --run`: `11` files, `26` tests passed), and Next.js production build (`npm run build`: `11/11` routes compiled, exit `0`) all passed cleanly.
- **Known Limitations / Honest Notes:**
  - `Verified count` remains `0` in seeded CSVs because factual verification against primary sources belongs to the project owner via `data/VERIFY_ME*.md`; the UI surfaces `Unverified · Est.` / `Unverified · Unknown` badges transparently rather than claiming unverified values as facts.
  - `frontend/package.json` `npm run lint` prompts interactively because no `.eslintrc` config is checked in; Next.js type and build checks (`npx tsc --noEmit` + `npm run build`) serve as non-interactive frontend static gates.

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
