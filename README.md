# Raahi — Rajasthan Travel Companion

> **"Padharo! Welcome. Your trip, sorted."**

Raahi is an AI-powered, end-to-end Rajasthan travel companion covering **Jaipur, Udaipur, Jodhpur, Jaisalmer, and Pushkar**, built as a complete product experience for a B.E. AI & Data Science minor project.

**Project Status:** **Complete (Milestones M0–M9 + Multi-City Rajasthan & Google Sign-In)** — Google Identity Services Auth (with Guest fallback), Searchable Rajasthan Destination Picker, Intercity Transport, Unified Recommender, Deterministic Constraint Planner, HERO Animated Route Map, Planned-vs-Actual Budget Tracker, Live Re-Planning & Safety Panel, Offline PWA Polish, and Evaluation Kit.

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
# Development mode (hot reload):
python scripts/manage.py dev

# Optimized Production mode (recommended for mobile USB testing & live demo):
python scripts/manage.py start
```
- **Onboarding, Sign-In & 1-Click Demo Mode:** `http://localhost:3000` (Google Sign-In / Guest gate → searchable **Jaipur, Udaipur, Jodhpur, Jaisalmer & Pushkar** picker, preferences & **Launch Pre-Loaded Demo Trip**)
- **Getting There (Transport):** `http://localhost:3000/transport` (Ranked trains, flights, buses & highway cabs + `EST` badges + booking links)
- **Explore Personalized Picks:** `http://localhost:3000/explore` (Attractions, Stays, Food, Don't-Miss Tips + Demo Mode)
- **Day-by-Day Itinerary & Live Re-planner:** `http://localhost:3000/plan` (Deterministic timeline, stop swapper, in-view city switcher, Closed/Rain/Running-Late re-planner)
- **HERO Animated Route Map:** `http://localhost:3000/map` (60fps MapLibre GL JS route playback, day scrubber, leg travel times, food stops along route)
- **Budget & Expense Tracker:** `http://localhost:3000/budget` (Pre-trip 5-category estimate, contingency buffer, SQLite expense ledger, planned-vs-actual bars)
- **Rajasthan Safety Panel:** `http://localhost:3000/safety` (City-specific emergency helplines with `tel:` dial links, area cautions, common scam warnings)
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
    ├── concepts/                   # Viva-ready concept & math walkthroughs (M0–M9)
    ├── ARCHITECTURE.md             # Mermaid architecture diagrams & report screenshots list
    ├── TEST_REPORT.md              # Verified test/Lighthouse results + Limitations & Future Work
    ├── DEMO_SCRIPT.md              # <3-minute live demo script & viva Q&A
    ├── USABILITY_KIT.md            # 8–10 participant test script & SUS questionnaire
    ├── DESIGN_SYSTEM.md            # Jaipur color palette, typography, spacing & motion rules
    ├── SCHEMA.md                   # Data dictionary & invariants
    └── DEPS.md                     # Logged dependencies and rationale
```

---

## Project Deliverables & Documentation
- [System Architecture Diagrams & Screenshots List](docs/ARCHITECTURE.md)
- [Automated Test Report, Lighthouse Audit & Known Limitations / Future Work](docs/TEST_REPORT.md)
- [3-Minute Live Demo Script & Viva Q&A](docs/DEMO_SCRIPT.md)
- [Usability Test Kit & SUS Questionnaire](docs/USABILITY_KIT.md)
- [Design System Specification](docs/DESIGN_SYSTEM.md)
- [Unified Place Schema & Data Dictionary](docs/SCHEMA.md)
- [Dependency Log](docs/DEPS.md)
- [Cloud Deployment Guide (Render + Vercel)](docs/DEPLOY.md)
- [Project Progress Tracker](PROGRESS.md)
- Concept Walkthroughs: [M0](docs/concepts/M0-data-foundation.md) · [M1](docs/concepts/M1-design-system-and-onboarding.md) · [M2](docs/concepts/M2-recommender-and-views.md) · [M3](docs/concepts/M3-itinerary-planner.md) · [M4](docs/concepts/M4-animated-route-map.md) · [M5](docs/concepts/M5-transport-module.md) · [M6](docs/concepts/M6-budget-and-expenses.md) · [M7](docs/concepts/M7-replan-and-safety.md) · [M8](docs/concepts/M8-polish-pwa-and-demo.md) · [M9](docs/concepts/M9-evaluation-and-deliverables.md)
