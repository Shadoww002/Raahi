# Raahi — Jaipur Travel Companion

> **"Padharo! Welcome. Your trip, sorted."**

Raahi is an AI-powered, end-to-end Jaipur travel companion built as a complete product experience for a B.E. AI & Data Science minor project.

**Current Status:** Milestone 8 (Polish: Mobile Performance, PWA Offline Cache, Accessibility & 1-Click Pre-Loaded Demo Mode)

---

## Quick Start (Under 10 Minutes)

### Prerequisites
- Python **3.11+** (tested on Python 3.14)
- Node.js **20+** & npm (tested on Node v24.11)
- Git
- No LLM API key is required. Set `RAAHI_LLM_API_KEY` in `.env` only if you want optional LLM-backed NL parsing or phrasing; otherwise Raahi runs deterministically via rule-based parsing and factor-grounded explanation templates.

### 1. One-Command Setup
```bash
# Using Make (Linux / macOS / Git Bash with make):
make setup

# Or cross-platform / Windows PowerShell:
python scripts/manage.py setup
```

### 2. Run the App (Backend + Frontend Together)
```bash
# Using Make or cross-platform runner:
python scripts/manage.py dev
```
- **Onboarding & 1-Click Demo Mode:** `http://localhost:3000` (`Padharo!` onboarding + **Launch Pre-Loaded Demo Trip**)
- **Getting to Jaipur (Transport):** `http://localhost:3000/transport` (Ranked trains, flights, buses & highway cabs + `EST` badges + booking links)
- **Explore Personalized Picks:** `http://localhost:3000/explore` (Attractions, Stays, Food, Don't-Miss Tips + Demo Mode)
- **Day-by-Day Itinerary & Live Re-planner:** `http://localhost:3000/plan` (Deterministic timeline, stop swapper, Closed/Rain/Running-Late re-planner)
- **HERO Animated Route Map:** `http://localhost:3000/map` (60fps MapLibre GL JS route playback, day scrubber, leg travel times, food stops along route)
- **Budget & Expense Tracker:** `http://localhost:3000/budget` (Pre-trip 5-category estimate, contingency buffer, SQLite expense ledger, planned-vs-actual bars)
- **Jaipur Safety Panel:** `http://localhost:3000/safety` (Emergency helplines with `tel:` dial links, area cautions, common scam warnings)
- **Design System:** `http://localhost:3000/design-system`
- **FastAPI Docs:** `http://127.0.0.1:8000/docs`

### 3. Run All Validation & Tests
```bash
# Using Make:
make validate
make test

# Or run data cleaning, validation, backend pytest, and frontend Vitest in one command:
python scripts/manage.py all
```

### 4. Refresh OpenStreetMap Data (Optional)
```bash
python scripts/manage.py seed --city jaipur
python scripts/manage.py clean --city jaipur
python scripts/manage.py validate --city jaipur
```

---

## Architecture & Repository Layout

Raahi uses **one unified `Place` model** (`stay | food | attraction | tip`) and **city-agnostic manifests** under `data/cities/<city_id>.json`. Adding another city (e.g., Udaipur) requires adding a JSON manifest and data files with zero code changes.

```text
Travel/
├── data/
│   ├── cities/jaipur.json          # City bounding box, zones, and file paths
│   ├── curated/                    # Owner-editable curated tips, transport & safety JSONs
│   ├── raw/jaipur_overpass.json    # Raw Overpass API snapshot (reproducible offline)
│   ├── places.csv                  # Cleaned, deduplicated Place records
│   ├── raahi.db                    # SQLite database (auto-created & synced on backend start)
│   └── VERIFY_ME.md                # Top 60 places prioritized for manual verification
├── backend/app/
│   ├── config/                     # City manifest, scoring weights, budget & settings loader
│   ├── models/                     # Unified Place, TripProfile, Transport, Budget, Safety & ORM models
│   ├── services/                   # Geo, Overpass, CSV, profile, transport, budget, safety & demo services
│   ├── llm/                        # NL profile parser (LLM + deterministic fallback)
│   ├── routers/                    # FastAPI routes (/profiles, /plans, /transport, /budget, /safety, /demo)
│   ├── recommender/                # Weighted scoring engine (Milestone 2)
│   └── planner/                    # Constraint planner, validator & M7 replanner
├── frontend/
│   ├── app/                        # Next.js App Router pages (/, /transport, /explore, /plan, /map, /budget, /safety)
│   ├── components/                 # AppShell (PWA SW + Skip Link), UI primitives, feature views
│   ├── lib/                        # Typed API client, shared personas & animation helpers
│   ├── public/                     # PWA manifest, icons (192/512px PNG), Service Worker (sw.js)
│   └── __tests__/                  # Vitest + React Testing Library smoke tests
├── scripts/                        # CLI entry points (seed, clean, validate, manage)
├── tests/                          # Automated pytest suite
└── docs/
    ├── concepts/                   # Viva-ready concept & math walkthroughs per milestone
    ├── DESIGN_SYSTEM.md            # Jaipur color palette, typography, spacing & motion rules
    ├── SCHEMA.md                   # Data dictionary & invariants
    └── DEPS.md                     # Logged dependencies and rationale
```

---

## Documentation
- [Milestone 0 Concept & Math Walkthrough](docs/concepts/M0-data-foundation.md)
- [Milestone 1 Concept, NL Parser & Design System Guide](docs/concepts/M1-design-system-and-onboarding.md)
- [Milestone 2 Concept, Recommender Math & Explanations](docs/concepts/M2-recommender-and-views.md)
- [Milestone 3 Concept, Constraint Planner & Routing Math](docs/concepts/M3-itinerary-planner.md)
- [Milestone 4 Concept, 60fps Playback & Corridor Math](docs/concepts/M4-animated-route-map.md)
- [Milestone 5 Concept, 6-Factor Transport Math & Deep Links](docs/concepts/M5-transport-module.md)
- [Milestone 6 Concept, Pre-Trip Budget & Variance Math](docs/concepts/M6-budget-and-expenses.md)
- [Milestone 7 Concept, Dynamic Re-planning & Safety Guide](docs/concepts/M7-replan-and-safety.md)
- [Milestone 8 Concept, PWA Offline Cache, Accessibility & Demo Mode](docs/concepts/M8-polish-pwa-and-demo.md)
- [Design System Specification](docs/DESIGN_SYSTEM.md)
- [Unified Place Schema & Data Dictionary](docs/SCHEMA.md)
- [Dependency Log](docs/DEPS.md)
- [Project Progress Tracker](PROGRESS.md)
