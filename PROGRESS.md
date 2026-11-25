# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 1 — Design System, App Shell & Onboarding Flow** (COMPLETE — awaiting user review & approval before starting Milestone 2)
- **Last Updated:** 2026-11-26

---

## Milestone 1 Summary

### Done
- Wrote M1 concept & step-by-step math walkthrough: [`docs/concepts/M1-design-system-and-onboarding.md`](docs/concepts/M1-design-system-and-onboarding.md).
- Defined Jaipur-inspired Design System in [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md) and CSS tokens (`frontend/app/globals.css`, `frontend/tailwind.config.ts`) with Light ("Morning Sandstone") & Dark ("Twilight Indigo") modes, `Fraunces` + `Plus Jakarta Sans` typography, accessible focus rings, and Framer Motion `useReducedMotion` primitives.
- Updated [`docs/DEPS.md`](docs/DEPS.md) with all backend (`fastapi`, `uvicorn`, `sqlalchemy`) and frontend (`next`, `react`, `tailwindcss`, `framer-motion`, `lucide-react`, `vitest`, Testing Library) dependencies.
- Implemented `TripProfileInput`, `SavedTripProfile`, and `NLParseResponse` schemas (`backend/app/models/profile.py`) and SQLAlchemy 2.0 ORM (`trip_profiles` + `places` tables synced from `data/places.csv` on startup).
- Implemented hybrid NL profile parser (`backend/app/llm/profile_parser.py`): optional OpenAI-compatible JSON extractor (`RAAHI_LLM_API_KEY`) with deterministic rule-based fallback supporting `k`/`lakh` currency parsing, durations (`days`/`nights`/`weekend`/`week`), group/age mix, vibes, pace, mobility, diet, stay tier, and season.
- Implemented FastAPI app shell & routes (`GET /api/health`, `GET /api/cities`, `GET /api/cities/{city_id}`, `GET /api/places/preview`, `POST /api/profiles/parse`, `POST/GET/PUT /api/profiles`).
- Built Next.js App Router shell (`AppShell.tsx`), PWA manifest (`manifest.webmanifest`), canonical `PlaceCard` + accessible `PlaceDetailDialog`, live `/design-system` showcase, and `"Padharo!"` onboarding flow (`OnboardingFlow.tsx`).
- Updated `Makefile`, `scripts/manage.py` (`setup`, `dev`, `test`, `all`), and `README.md`.
- Verified `24` backend `pytest` tests (including 10 diverse NL test inputs, LLM validation + fallback, and SQLite API CRUD), `2` Vitest smoke tests, `tsc --noEmit`, `next build`, and live end-to-end HTTP smoke check through Next.js rewrite proxy.

### Not Done (Upcoming Milestones)
- **M2:** Transparent weighted Recommender + "why this" explanations + stay/food/attraction/tip views.
- **M3:** Deterministic constraint-based itinerary planner + validator + plan view UI.
- **M4:** HERO animated route map (MapLibre GL JS).
- **M5:** Curated transport module with deep links.
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Issues (M0 + M1 Audit)
1. **Unverified OSM dataset (M0 carryover):** Out of `510` places, `0` are human-verified yet; only `70` have verbatim OSM `opening_hours` and INR fees/prices remain flagged as `EST` or `Verify` until checked via `data/VERIFY_ME.md`.
2. **Rule-based NL parser boundaries:** Handles single-intent trip descriptions cleanly across 10 varied patterns, but negative constraints (e.g., *"no temples"*) or split multi-group schedules (e.g., *"first 2 days with family, last day solo"*) are not modeled yet — defaulted fields are reported transparently so the user adjusts them in the structured form.
3. **Dark-mode hydration flash:** Theme state reads `localStorage` in `useEffect`, so reloading in dark mode briefly renders the light canvas before switching to dark indigo.
4. **Global Python 3.14 `langsmith` warning:** User-site `langsmith` plugin still emits a third-party `DeprecationWarning` during `pytest` runs.

---

## Key Decisions Made & Why
1. **Next.js `/api/*` rewrite proxy (`frontend/next.config.ts`) + FastAPI CORS:** Allows browser calls to `/api/...` seamlessly on port 3000 without cross-origin friction while still supporting direct API access on port 8000.
2. **Sync `data/places.csv` into SQLite (`PlaceORM`) at FastAPI lifespan startup:** Preserves `data/places.csv` as the human-editable M0 truth while preparing indexed SQL queries for M2–M8.
3. **Hybrid NL Box + Live Form (`OnboardingFlow.tsx`):** Delivers immediate `"Padharo!"` AI/NLP ergonomics while preserving full user control and explicit confidence/default transparency.

---

## Milestone 0 Archive
- Seeded `1,026` raw OSM elements (`overpass.openstreetmap.fr`) → `510` deduplicated places (`205` attraction, `135` stay, `170` food) + top-60 `data/VERIFY_ME.md`.
