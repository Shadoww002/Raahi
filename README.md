# Raahi — Rajasthan Travel Companion

> **"Padharo! Welcome. Your trip, sorted."**

Raahi is an end-to-end Rajasthan travel companion covering **Jaipur, Udaipur, Jodhpur, Jaisalmer, and Pushkar** (both single-city itineraries and multi-city Rajasthan circuits), built for a B.E. AI & Data Science minor project.

**Project Status:** **Complete (Milestones M0–M9 + End-to-End Product Hardening Phases A–D)** — Session Auth & Owner Isolation (`SQLite` + `PostgreSQL` migrations), 5-City Cleaned & Curated Datasets (`Verified` / `Unverified · Est.` / `Unverified · Unknown`), Unified Weighted Recommender, Deterministic Constraint Planner & Multi-City Circuit Orchestrator, Incremental Stop Editor + Conversational Chat Editor, In-Trip Live Companion, HERO 60fps Animated Route Map, Planned-vs-Actual Offline Expense Queue, Read-Only Sharing, and Safety Advisories.

---

## Quick Start (Under 10 Minutes)

### Prerequisites
- Python **3.11+** (tested on Python 3.12 / 3.14)
- Node.js **20+** & npm
- Git
- **Zero API keys required:** Works out of the box without an LLM key or Google OAuth Client ID. Set `RAAHI_LLM_API_KEY` in `.env` only if you want optional LLM-backed NL parsing/phrasing; otherwise Raahi runs deterministically via rule-based parsing and factor-grounded templates.

### 1. One-Command Setup
```bash
# Using Make (Linux / macOS / Git Bash with make):
make setup

# Or cross-platform / Windows PowerShell:
python scripts/manage.py setup
```

### 2. Copy Environment Config (Optional)
```bash
cp .env.example .env
```
By default, backend runs on SQLite (`data/raahi.db`) and frontend rewrites `/api/*` to `http://127.0.0.1:8000` (set `RAAHI_BACKEND_URL=http://127.0.0.1:8000` in `frontend/.env.local` if customizing).

### 3. Run the App (Backend + Frontend Together)
```bash
# Development mode (hot reload):
python scripts/manage.py dev

# Optimized Production mode (recommended for live demo / mobile testing):
python scripts/manage.py start
```

### Key Screens & Capabilities
- **Open Homepage & Trip Setup (`/`):** Greets with *"Padharo!"* — choose **Single-City** (`Jaipur`, `Udaipur`, `Jodhpur`, `Jaisalmer`, `Pushkar`) or **Multi-City Circuit**, describe your trip in plain English or structured controls (`Adults / Children / Seniors`, `Indian / Student / Foreign` fee tier, `Start/End Dates`, `Safety Priority`), **Launch Pre-Loaded Demo Trip**, or continue a saved trip. Guest backend sessions initialize automatically cleanly in the background (with optional Google Sign-In when configured).
- **Itinerary & In-Trip Companion (`/plan` & `?share=`):** Constraint-verified schedule respecting weekday closures and summer heat, plus **Lock/Unlock**, **Add/Remove/Reorder** stops, **Refresh Unlocked**, **Undo**, conversational **Chat Edit** (*"Make Day 2 lighter"*), **Closed/Rain/Late Re-planning**, **Share Read-Only**, **Download Offline**, and Live **"What Should I Do Next?"** (`Arrived` / `Skip` / `Directions` / `+1h Late`).
- **HERO Animated Route Map (`/map`):** 60fps MapLibre GL JS playback, smooth camera transitions, Day Scrubber, per-leg travel times (OSRM cached + Haversine estimate fallback), and on-route vegetarian/curated food stops.
- **Getting There (`/transport`):** Ranked trains, flights, buses, and highway cabs with explicit `EST` badges and booking deep links.
- **Explore Personalized Picks (`/explore`):** Unified `Place` view (`Attractions`, `Stays`, `Food`, `Tips`) with transparent score factor breakdown, weekday hours schedule, safety notes, and clear `Verified` vs `Unverified · Est.` / `Unverified · Unknown` trust pills.
- **Budget & Offline Expense Tracker (`/budget`):** Pre-trip 5-category baseline + interactive Donut Chart + SQLite/Postgres ledger with automatic **offline expense queue & sync**.
- **Rajasthan Safety Panel (`/safety`):** City-specific emergency numbers with `tel:` dial links, area cautions, and scam warnings.
- **Design System & API Docs:** `http://localhost:3000/design-system` · `http://127.0.0.1:8000/docs`

### 4. Run All Validation, Typechecks & Tests
```bash
# Clean & validate all 5 cities + backend pytest + frontend tsc + Vitest:
python scripts/manage.py all

# Validate all 5 city CSV datasets only:
python scripts/manage.py validate --city all

# Refresh OpenStreetMap raw data for a city (optional):
python scripts/manage.py seed --city jaipur
python scripts/manage.py clean --city jaipur
python scripts/manage.py validate --city jaipur
```

---

## Architecture & Repository Layout

Raahi uses **one unified `Place` model** (`stay | food | attraction | tip`) and **city-agnostic manifests** under `data/cities/<city_id>.json`. Every private profile, plan, and expense is server-scoped by `owner_id` (authenticated via signed HttpOnly cookie + Bearer session tokens).

```text
Travel/
├── data/
│   ├── cities/*.json               # Manifests for jaipur, udaipur, jodhpur, jaisalmer, pushkar
│   ├── curated/                    # Curated landmarks, tips, transport, safety & Wikimedia media JSONs
│   ├── raw/*_overpass.json         # Raw Overpass API snapshots
│   ├── *places.csv                 # Cleaned per-city Place datasets (places.csv for Jaipur)
│   ├── VERIFY_ME*.md               # Priority owner-verification checklists per city
│   └── raahi.db                    # SQLite database (auto-migrated & synced on backend startup)
├── backend/app/
│   ├── config/                     # City loader, settings, recommender/planner/budget/transport configs
│   ├── core/                       # Structured request-ID logging & sliding-window rate limiter
│   ├── models/                     # Pydantic schemas, SQLAlchemy ORM tables & schema migrations
│   ├── services/                   # Auth sessions, Overpass pipeline, profile/plan/budget/routing/safety
│   ├── llm/                        # NL profile parser, conversational chat editor & factor explainer
│   ├── planner/                    # Greedy+2-opt engine, 10+ rule validator, quality evaluator, editor, multi-city, replanner
│   ├── recommender/                # Config-driven weighted scoring engine
│   └── routers/                    # FastAPI routers (/auth, /cities, /profiles, /plans, /recommendations, /transport, /budget, /safety, /demo)
├── frontend/
│   ├── app/                        # Next.js 15 App Router pages
│   ├── components/                 # AppShell, TripWorkspaceBar, onboarding + multi-city, plan/chat/in-trip, map, budget, safety, transport
│   ├── lib/                        # Typed API client with auto guest auth, ActiveTripProvider, city helpers, offline bundles
│   ├── public/                     # PWA manifest, icons, Service Worker (sw.js)
│   └── __tests__/                  # Vitest + React Testing Library suites
├── scripts/                        # CLI runners (seed_overpass, clean_places, validate_places, fetch_wikimedia_images, manage)
├── tests/                          # Pytest suites (security/isolation, quality eval, multi-city, planner, recommender, data pipeline)
└── docs/                           # Walkthroughs, schemas, architecture diagrams, deployment guide, demo & usability kits
```

---

## Project Deliverables & Documentation
- [System Architecture Diagrams & Screenshots List](docs/ARCHITECTURE.md)
- [Automated Test Report & Known Limitations / Future Work](docs/TEST_REPORT.md)
- [3-Minute Live Demo Script & Viva Q&A](docs/DEMO_SCRIPT.md)
- [Usability Test Kit & SUS Questionnaire](docs/USABILITY_KIT.md)
- [Design System Specification](docs/DESIGN_SYSTEM.md)
- [Unified Place Schema & Data Dictionary](docs/SCHEMA.md)
- [Cloud Deployment Guide (Render + Vercel)](docs/DEPLOY.md)
- [Dependency Log](docs/DEPS.md)
- [Project Progress Tracker](PROGRESS.md)
- Concept Walkthroughs: [M0](docs/concepts/M0-data-foundation.md) · [M1](docs/concepts/M1-design-system-and-onboarding.md) · [M2](docs/concepts/M2-recommender-and-views.md) · [M3](docs/concepts/M3-itinerary-planner.md) · [M4](docs/concepts/M4-animated-route-map.md) · [M5](docs/concepts/M5-transport-module.md) · [M6](docs/concepts/M6-budget-and-expenses.md) · [M7](docs/concepts/M7-replan-and-safety.md) · [M8](docs/concepts/M8-polish-pwa-and-demo.md) · [M9](docs/concepts/M9-evaluation-and-deliverables.md)
