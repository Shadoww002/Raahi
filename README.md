<div align="center">

<img src="Logo.png" alt="Raahi — Rajasthan Travel Companion Logo" width="420" />

# Raahi — Rajasthan Travel Companion

**Discover Rajasthan. Plan Smarter. Travel Better.**  
*"Padharo! Welcome. Your trip, sorted."*

An AI-assisted, constraint-aware trip planning and in-trip companion for exploring **Jaipur, Udaipur, Jodhpur, Jaisalmer, and Pushkar** — built with deterministic itinerary optimization, transparent place recommendations, an animated MapLibre route explorer, planned-vs-actual budget tracking, and offline PWA support.

[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2015%20%7C%20React%2019-1B2440?style=flat-square&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Python%203.11%2B-C4512D?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/Database-SQLite%20%7C%20PostgreSQL-4479A1?style=flat-square&logo=postgresql&logoColor=white)](https://www.sqlalchemy.org/)
[![MapLibre GL JS](https://img.shields.io/badge/Maps-MapLibre%20GL%20JS%20%2B%20OSRM-2E7D5B?style=flat-square)](https://maplibre.org/)
[![Tests](https://img.shields.io/badge/Tests-91%20Pytest%20%7C%2029%20Vitest-2E7D5B?style=flat-square)](#testing)

[Live Web App](https://raahi-flame.vercel.app) · [API Swagger Docs](https://raahi-api-li9u.onrender.com/docs) · [Repository](https://github.com/Shadoww002/Raahi) · [User Guide](#user-guide-how-to-use-raahi) · [Local Setup](#installation-and-local-setup)

> **Visual Banner Note:** A compact social preview banner (`1280×640`) can optionally replace the wordmark above by adding `docs/screenshots/hero-banner.png`. Currently rendering the verified repository wordmark ([`Logo.png`](Logo.png)).

</div>

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Application Preview](#application-preview)
- [User Guide: How to Use Raahi](#user-guide-how-to-use-raahi)
- [Supported Destinations](#supported-destinations)
- [Technology Stack](#technology-stack)
- [System Architecture](#system-architecture)
- [Project Structure](#project-structure)
- [Installation and Local Setup](#installation-and-local-setup)
- [Environment Variables](#environment-variables)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security and Privacy](#security-and-privacy)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgements and Project Docs](#acknowledgements-and-contact)

---

## Project Overview

**Raahi** (meaning *fellow traveler*) is a full-stack web companion built to remove the guesswork and fragmented research involved in planning a trip across Rajasthan.

### The Problem It Solves
Independent travelers, students, and families visiting Rajasthan routinely juggle disconnected blogs, map pins, ticketing pages, and chat tools that:
- Miss weekday monument closures or schedule outdoor hill forts during peak summer afternoon heat.
- Confuse commercial shops or chain outlets with genuine cultural landmarks.
- Offer ungrounded cost guesses without tracking stay, food, transit, and monument entry fees against a real daily budget.
- Break or lose context in areas with weak mobile network connectivity.

### Why Raahi Is Different
Instead of letting an LLM invent opening hours, prices, or routes, **Raahi separates deterministic operations research from optional language understanding**:
1. **Verified & Provenance-Tagged Place Catalog:** Built from OpenStreetMap Overpass snapshots cleaned of commercial noise and enriched with curated landmark hours, visitor-tier ticket fees (`Indian` / `Student` / `Foreign`), and unique Wikimedia Commons imagery.
2. **Explainable Weighted Recommendations:** Every suggested attraction, stay, and restaurant surfaces plain-language factor contributions (`Vibe match`, `Budget fit`) from configurable weights rather than opaque black-box rankings.
3. **Hard-Constraint Deterministic Scheduling:** A greedy + 2-opt route planner verified by a 10-rule validator guarantees weekday closures, meal windows, mobility needs, and daily budgets are respected—and still produces identical results even with **zero API keys**.

---

## Key Features

| Feature | Status | Benefit to the Traveler |
|---|---|---|
| **Open Value-First Onboarding & Profile Parser** | `Implemented` | Starts directly with *"Padharo!"*—enter a natural-language description (e.g., family composition, student budget, vegan/Jain diet) or use guided controls without an upfront login wall. |
| **Single-City & Multi-City Circuits** | `Implemented` | Plan a focused deep-dive in one city or coordinate a multi-city Rajasthan route across cities with intercity travel allocation. |
| **Personalized Unified Discovery (`/explore`)** | `Implemented` | Browse attractions, stays, dining options, and curated local tips ranked by transparent preference weights with diet and chain filtering. |
| **Constraint-Based Itinerary Workspace (`/plan`)** | `Implemented` | View a central Trip Dashboard (`Upcoming` / `Ongoing` / `Completed`), Morning/Afternoon/Evening daily blocks, `Must-See` highlights, and schedule health indicators. |
| **Non-Destructive Itinerary Editing & Undo** | `Implemented` | Lock must-do stops, reorder stops via drag-and-drop or keyboard arrows, adjust durations, move stops across days, replace/add venues, preview conversational edits before saving, and undo edits. |
| **Animated Route Map (`/map`)** | `Implemented` | Watch day-by-day route playback on MapLibre GL JS with a Day Scrubber, per-leg time/distance metrics (OSRM + Haversine fallback), and curated food recommendations within an `850 m` corridor. |
| **Closed / Rain / Running-Late Re-Planner** | `Implemented` | Rebalance the remainder of a day automatically when an attraction closes unexpectedly, rain hits outdoor stops, or you start late—while keeping locked stops intact. |
| **Intercity Transport Comparison (`/transport`)** | `Implemented` *(Curated Est.)* | Compare trains, flights, buses, and highway cabs from major Indian origins with factor scores, explicit estimate badges, and booking deep links. |
| **5-Category Budget & Offline Expense Ledger (`/budget`)** | `Implemented` | Inspect pre-trip budget splits (`Stay`, `Food`, `Transport`, `Entries`, `Buffer`), interactive donut chart breakdowns, and log real expenses that queue offline and sync when back online. |
| **Floating Context-Aware In-Trip AI Helper** | `Implemented` *(LLM Optional)* | Persistent corner widget (*Ask Raahi*) aware of your active day, visited stops, remaining budget, and cached Open-Meteo weather; adds suggestions directly to a day or map. |
| **City Safety & Emergency Panel (`/safety`)** | `Implemented` | Quick-dial emergency links (`112`, `100`, `108`), neighborhood cautions, common tourist scam warnings, and saved-places bookmarks. |
| **PWA Caching, Offline Bundle & Read-Only Sharing** | `Implemented` | Export trip plans for offline viewing (`sw.js` + local bundles) and generate privacy-scrubbed read-only share links (`/plan?share=...`). |
| **Optional LLM Phrasing & Google Sign-In** | `Optional` | Works fully out of the box using rule-based parsing and automatic guest sessions; enhances NL flexibility or cross-session login only when `RAAHI_LLM_API_KEY` or `RAAHI_GOOGLE_CLIENT_ID` is provided. |

---

## Application Preview

Application screenshots are managed under [`docs/screenshots/`](docs/screenshots/README.md). Capture crisp views (`1440×900` desktop / `390×844` mobile) at the routes below to populate live visuals in this gallery without placeholder mockups:

| # | Preview Screen | Target Screenshot Path | Route | What to Highlight |
|---|---|---|---|---|
| 1 | **Home & Landing Page** | [`docs/screenshots/01-home-onboarding.png`](docs/screenshots/README.md) | `/` | *"Padharo!"* greeting, city pills, Single/Multi-City switch, and Sample Trip CTA |
| 2 | **Trip Creation & NL Parser** | [`docs/screenshots/02-trip-creation.png`](docs/screenshots/README.md) | `/#plan-builder` | Natural-language prompt box, traveler breakdown, dietary rules & budget caps |
| 3 | **Trip Workspace Dashboard** | [`docs/screenshots/03-trip-workspace.png`](docs/screenshots/README.md) | `/plan` | Overview KPIs (Est. Cost, Remaining Budget, Upcoming Activity), progress strip, and Saved Places |
| 4 | **Editable Daily Itinerary** | [`docs/screenshots/04-itinerary-editor.png`](docs/screenshots/README.md) | `/plan` | Morning/Afternoon/Evening slots, stop locking, drag/arrow reorder, and Preview-First Chat Editor |
| 5 | **Interactive Animated Map** | [`docs/screenshots/05-interactive-map.png`](docs/screenshots/README.md) | `/map` | MapLibre route polyline, 60fps playback control, Day Scrubber, and on-route corridor food stops |
| 6 | **Budget & Expense Tracker** | [`docs/screenshots/06-budget-tracker.png`](docs/screenshots/README.md) | `/budget` | Interactive `BudgetDonutChart`, 5-category variance bars, and offline queued ledger |
| 7 | **Floating AI Travel Assistant** | [`docs/screenshots/07-ai-travel-assistant.png`](docs/screenshots/README.md) | Corner Widget | Context-grounded Q&A (*Ask Raahi*) with weather note, follow-up chips, and `Add to Day` actions |
| 8 | **Attraction Details & Safety** | [`docs/screenshots/08-attraction-details-safety.png`](docs/screenshots/README.md) | `PlaceDetailDialog` & `/safety` | Weekday hours, Indian/Student/Foreign entry fees, Commons attribution, and `tel:` helplines |

---

## User Guide: How to Use Raahi

1. **Open Raahi:** Visit [raahi-flame.vercel.app](https://raahi-flame.vercel.app) (or `http://localhost:3000` locally). You are welcomed with *"Padharo!"* and automatically assigned a private guest session in the background—no mandatory sign-up wall. *(You can optionally save your guest name/origin city or sign in with Google if enabled.)*
2. **Choose Single City or Multi-City Circuit:** Select a primary destination (**Jaipur**, **Udaipur**, **Jodhpur**, **Jaisalmer**, or **Pushkar**) or switch to a coordinated multi-city Rajasthan route. Want a quick preview first? Tap **Try 3-Day Sample** on the home screen.
3. **Describe Your Trip or Use Controls:** Type preferences naturally (e.g., *"Family of 4 with 1 senior, 4 days in Udaipur, mid-budget, vegetarian, heritage & lakes"*) and click parse, or refine dates, traveler counts, fee category (`Indian` / `Student` / `Foreign`), vibes, pace, and dietary requirements directly.
4. **Compare Getting There (`/transport`):** Review ranked trains, flights, buses, and highway cabs from your origin city along with deep links to external booking portals.
5. **Explore Top Matches (`/explore`):** Inspect ranked attractions, stays, restaurants, and curated etiquette tips—tap any card to open full visitor details, weekday hours, fees, and save bookmarks.
6. **Review & Customize Your Trip Workspace (`/plan`):**
   - Review overview KPIs and day-by-day Morning, Afternoon, and Evening stops.
   - **Lock** must-see stops, **drag or click arrows** to reorder, change stop durations, or move stops between days.
   - Use **Chat Edit** with **Preview first** checked to inspect exact time and cost diffs before applying changes, or use **Adapt Day** when a spot is closed, it rains, or you are running late.
7. **Animate Your Route (`/map`):** Press **Play** to trace each day along the road path, switch days with the **Day Scrubber**, and inspect vegetarian/curated food stops along the active corridor.
8. **Track Spending Offline (`/budget`) & Stay Safe (`/safety`):** Log real expenses per category (stored locally if offline and automatically synced once reconnected), download an offline copy of your trip, or share a read-only link (`/plan?share=...`).
9. **Ask Raahi Anytime:** Click the bottom-right **Ask Raahi** floating icon from any page to ask *"I have 2 hours free today"* or *"What should I visit next?"* without leaving your workspace.

---

## Supported Destinations

Raahi uses city-agnostic JSON manifests under `data/cities/*.json` combining cleaned OpenStreetMap Overpass exports with curated local landmarks, tips, transport corridors, safety guides, and Wikimedia Commons photos:

| City | Epithet & Focus | CSV Places | Attractions / Stays / Food | Curated Tips | Total DB Records | Wikimedia Landmark Photos |
|---|---|---:|---:|---:|---:|---:|
| **Jaipur** | Pink City · Forts, palaces & bazaars | `452` | `171 / 135 / 146` | `12` | **`464`** | `33` unique |
| **Udaipur** | City of Lakes · Ghats, palaces & cafes | `195` | `63 / 85 / 47` | `7` | **`202`** | `20` unique |
| **Jodhpur** | Blue City · Mehrangarh, stepwells & spices | `170` | `48 / 64 / 58` | `5` | **`175`** | `10` unique |
| **Jaisalmer** | Golden City · Living fort, havelis & dunes | `105` | `25 / 57 / 23` | `4` | **`109`** | `11` unique |
| **Pushkar** | Sacred Lake · Ghats, Brahma Temple & hills | `73` | `17 / 33 / 23` | `4` | **`77`** | `6` unique |
| **Total** | **5 Destinations** | **`995`** | **`324 / 374 / 297`** | **`32`** | **`1,027`** | **`80` unique** |

> **Transparency Note:** Place CSV records carry owner-stamped review metadata (`verified=true`, `last_verified_date=2026-12-10`), while fields derived from heuristics (such as estimated visit cost tiers or missing venue hours) remain tagged via `price_is_estimate` and `hours_is_estimate`. Intercity transport fares and local helpline packs are maintained in editable curated JSONs marked with explicit estimate/confidence flags and are not live ticketing feeds.

---

## Technology Stack

| Layer | Technologies Used | Role in Raahi |
|---|---|---|
| **Frontend** | Next.js `15.3`, React `19`, TypeScript `5.7`, Tailwind CSS `3.4`, Lucide Icons, Framer Motion `12` | Responsive PWA workspace (`11` App Router routes), design tokens, accessible UI, and animated transitions |
| **Backend** | Python `3.11+`, FastAPI `>=0.115`, Uvicorn `>=0.32`, Pydantic `>=2.9`, HTTPX `>=0.27` | `12` modular REST routers, request validation, middleware logging, and OpenAPI schema generation |
| **Database** | SQLAlchemy `>=2.0`, SQLite (`data/raahi.db` dev default), PostgreSQL (`psycopg` in prod) | Relational ORM across `8` tables with startup versioned schema migrations (`0001`–`0004`) |
| **AI & Optimization** | Optional OpenAI-compatible Chat API, rule-based regex NLP parser, Greedy + 2-Opt Planner, 7-factor Recommender | NL profile extraction, deterministic scheduling, 10-rule feasibility checks, quality eval, and context assistant |
| **Maps, Routing & Weather** | MapLibre GL JS `5.3`, OpenStreetMap raster tiles, OSRM Public API + Haversine fallback, Open-Meteo API | 60fps route animation, corridor food matching (`850 m`), and cached `2.0s`-timeout live weather checks |
| **Authentication & Security** | HMAC-SHA256 HttpOnly cookie + Bearer tokens, Google Identity Services (`tokeninfo`), sliding-window rate limiter | Owner-isolated private data, per-route rate caps (`429 Retry-After`), and read-only `shr_*` share tokens |
| **Deployment & Offline** | Vercel (Frontend), Render Free Blueprint / HF Spaces Docker (Backend), Service Worker `sw.js` + `LocalStorage` | Cloud hosting with `/api/*` proxy rewrites, cold-start retries, and offline trip/expense caching |
| **Testing** | Pytest, FastAPI `TestClient`, Vitest `3`, React Testing Library, `jsdom`, TypeScript `tsc` | `91` backend tests across `15` suites, `29` frontend tests across `11` suites, and dataset validators |

---

## System Architecture

```mermaid
flowchart LR
    U["Traveler Browser / Mobile PWA"] -->|"HTTPS / Service Worker sw.js + Offline Queue"| FE["Next.js 15 App Router UI (TypeScript + ActiveTripProvider)"]
    FE -->|"OSM Raster Tiles + 60fps Canvas"| MAP["MapLibre GL JS"]
    FE -->|"REST JSON /api/* (Cookie + Bearer Auth)"| API["FastAPI Gateway (Auth, Rate Limiter, X-Request-ID)"]

    subgraph Core ["Deterministic Engines & Optional AI"]
        AI["NL Parser, In-Trip Helper & Chat-Edit Preview (Optional LLM + Rule Fallback)"]
        REC["Unified 7-Factor Place Recommender & 6-Factor Transport Ranker"]
        PLN["Greedy + 2-Opt Route Planner, Multi-City Engine, Diff Editor & 10-Rule Validator"]
        REP["Closed / Rain / Late Re-Planner & 5-Category Budget Ledger"]
    end

    API -->|"assert_owner Ownership Guards"| Core
    API -->|"Inter-stop Geometry + Haversine Fallback"| OSRM["OSRM Public Router"]
    AI -->|"15-min Cached Forecast (2s Timeout)"| METEO["Open-Meteo Weather API"]
    Core -->|"City Manifests (data/cities/*.json)"| DB["SQLite / PostgreSQL (SQLAlchemy 2.0)"]
    PIPE["Overpass Seed + Clean + Curated JSONs + Wikimedia Media"] -->|"Startup Idempotent Sync"| DB
```

### How a Request Flows
1. **Session & Context Bootstrap:** On page load, `frontend/lib/api.ts` ensures a valid signed guest cookie/Bearer token via `POST /api/auth/guest` (or links Google Sign-In via `POST /api/auth/google`), scoping subsequent queries to `owner_id`.
2. **Preference Normalization:** Free-text descriptions hit `POST /api/profiles/parse` (`profile_parser.py`), falling back deterministically to regex rules if no LLM key is configured and clamping bounds (`1–14` days, `1–20` travelers).
3. **Deterministic Generation & Validation:** `POST /api/plans/generate` (or `/circuit`) scores city places via `recommender/engine.py`, constructs feasible daily stops + lunch/dinner slots + heat guards via `planner/engine.py`, validates 10 hard rules in `validator.py`, and stores the plan with version/undo history in `trip_plans` + `plan_stops`.
4. **Interactive Workspace Sync:** Edits (`/edit-preview`, `/edit`, `/chat-edit`), in-trip assistant suggestions (`/api/assistant/query`), and expenses (`/api/budget/expenses`) mutate only caller-owned rows and update `ActiveTripProvider` state cleanly across all tabs.

---

## Project Structure

```text
Raahi/
├── backend/app/
│   ├── main.py                 # FastAPI app factory, lifespan DB sync, request-ID & CORS middleware
│   ├── dependencies.py         # DB session, CallerIdentity resolution & assert_owner guards
│   ├── config/                 # City manifest loader, runtime settings & weighted scoring JSON configs
│   ├── core/                   # Structured request-ID logging & sliding-window IP rate limiter
│   ├── models/                 # Pydantic v2 schemas, SQLAlchemy 2.0 ORM models & migrations (0001–0004)
│   ├── llm/                    # NL profile parser, chat-edit command mapper, explainer & in-trip assistant
│   ├── planner/                # Greedy + 2-opt planner, 10-rule validator, quality evaluator, editor, replanner & multi-city
│   ├── recommender/            # Unified Place recommender (attraction / stay / food / tip)
│   ├── routers/                # 12 FastAPI route modules (/auth, /profiles, /plans, /assistant, /budget, etc.)
│   └── services/               # Auth signing, Overpass cleaning, routing/OSRM, corridor food, budget & safety
├── frontend/
│   ├── app/                    # Next.js App Router pages (/, /transport, /plan, /explore, /map, /budget, /safety, /design-system)
│   ├── components/             # AppShell, onboarding, trip workspace dashboard, plan editors, MapLibre map, budget charts & chatbot
│   ├── lib/                    # API client (401/5xx retry + 422 flattening), ActiveTripProvider, city & offline helpers
│   ├── public/                 # PWA manifest, logos, icons & Service Worker (sw.js v13)
│   └── __tests__/              # 11 Vitest + React Testing Library test files
├── data/
│   ├── cities/*.json           # Manifests for jaipur, udaipur, jodhpur, jaisalmer, pushkar
│   ├── curated/*.json          # Curated landmarks, tips, transport packs, safety advisories & Wikimedia media
│   ├── raw/*_overpass.json     # Captured OpenStreetMap Overpass snapshots
│   ├── *places.csv             # Cleaned city CSV datasets (places.csv for Jaipur + 4 Rajasthan cities)
│   └── VERIFY_ME*.md           # Owner review checklists per city
├── scripts/                    # CLI utilities (manage.py, seed_overpass, clean_places, fetch_wikimedia_images, verify_places, validate_places)
├── tests/                      # 15 Pytest modules (security, planner, quality eval, multi-city, schema, assistant)
├── docs/                       # Architecture diagrams, schema, test report, deploy guide, demo/usability kits & screenshots/
├── .env.example                # Safe environment variable template
├── Dockerfile.backend          # Container image for FastAPI + data (HF Spaces / Docker)
├── render.yaml                 # Render Blueprint definition
├── Makefile                    # Cross-task targets (setup, validate-all, test, dev, start)
└── Logo.png                    # Project wordmark asset
```

---

## Installation and Local Setup

### Prerequisites
- **Python** `3.11+` *(verified on Python `3.14`)*
- **Node.js** `20+` and `npm`
- **Git**
- **Database:** None required locally — SQLite (`data/raahi.db`) initializes and syncs automatically on startup.
- **API Keys:** None required — deterministic rule-based NLP parsing, local Haversine routing, and factor-grounded explanations work out of the box.

### 1. Clone the Repository
```bash
git clone https://github.com/Shadoww002/Raahi.git
cd Raahi
```

### 2. One-Command Setup (Recommended)
Installs both Python backend dependencies and Node.js frontend dependencies:

```bash
python scripts/manage.py setup
# Or using Make:
make setup
```

<details>
<summary><strong>Manual Backend & Frontend Setup Commands (Step-by-Step)</strong></summary>

#### Backend Setup
```bash
# 1. Create and activate a virtual environment (recommended)
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

# 2. Install Python dependencies
pip install -r backend/requirements.txt

# 3. Copy optional environment config
cp .env.example .env

# 4. Run database migrations & place dataset sync automatically when starting Uvicorn
# (SQLite file defaults cleanly to data/raahi.db)
PYTHONPATH=backend uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

#### Frontend Setup
```bash
cd frontend
npm install

# Development server (hot reload; proxies /api/* to http://127.0.0.1:8000)
npm run dev
```

</details>

### 3. Run Both Servers Together
```bash
# Development mode (FastAPI --reload + Next.js dev server):
python scripts/manage.py dev

# Production-like local mode (builds Next.js bundle first, then runs FastAPI + next start):
python scripts/manage.py start
```

Open **`http://localhost:3000`** for the web app and **`http://127.0.0.1:8000/docs`** for FastAPI Swagger UI.

---

## Environment Variables

Inspect [`.env.example`](.env.example) and [`backend/app/config/settings.py`](backend/app/config/settings.py) for defaults. Never commit `.env` or `.env.local` files containing real secrets.

| Variable | Purpose | Required? | Default / Example |
|---|---|---|---|
| `RAAHI_ENV` | Runtime mode (`development` or `production`) | Optional | `development` |
| `RAAHI_SESSION_SECRET` | HMAC-SHA256 signing secret for user session tokens | **Yes in Prod** *(auto-generated in dev)* | Random 32+ char URL-safe string |
| `RAAHI_DB_URL` | Persistent DB URL (`postgres://` or `postgresql://` normalized to `postgresql+psycopg://`) | **Recommended in Prod** | Defaults to `sqlite:///data/raahi.db` |
| `RAAHI_CORS_ORIGINS` | Comma-separated allowed browser origins | Optional | `http://localhost:3000,http://127.0.0.1:3000` |
| `RAAHI_CORS_ORIGIN_REGEX` | Regex matching Vercel preview/prod frontend origins | **Recommended in Prod** | `^https://raahi(-[a-z0-9-]+)?\.vercel\.app$` |
| `RAAHI_DEFAULT_CITY` | Default destination manifest ID under `data/cities/` | Optional | `jaipur` |
| `RAAHI_ENABLE_DEMO_MODE` | Enables/disables `POST /api/demo/bootstrap` endpoint | Optional | `true` |
| `RAAHI_RATE_LIMIT_ENABLED` | Enables sliding-window rate limits per client IP | Optional | `true` |
| `RAAHI_LLM_API_KEY` | OpenAI-compatible API key for NL parsing & assistant phrasing | Optional | Empty *(uses deterministic fallback)* |
| `RAAHI_LLM_BASE_URL` | Base URL for OpenAI-compatible chat completions endpoint | Optional | `https://api.openai.com/v1` |
| `RAAHI_LLM_MODEL` | Model identifier when `RAAHI_LLM_API_KEY` is set | Optional | `gpt-4o-mini` |
| `RAAHI_ALLOW_LLM_PHRASING` | Allows optional LLM phrasing on explanations | Optional | `false` *(true if key set)* |
| `RAAHI_GOOGLE_CLIENT_ID` | Google OAuth 2.0 Web Client ID for backend ID-token verification | Optional | Empty *(guest mode remains active)* |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | Exposes Google OAuth Web Client ID to Next.js client sign-in button | Optional | Empty *(falls back cleanly)* |
| `RAAHI_BACKEND_URL` | Server-side Next.js `/api/*` rewrite destination (`next.config.ts`) | Local / Vercel | `http://127.0.0.1:8000` |
| `NEXT_PUBLIC_API_URL` | Browser-side API origin override for cross-origin Vercel -> Render requests | **Yes on Vercel** | `https://<your-render-service>.onrender.com` |

> **Where to obtain optional keys:** OpenAI-compatible API keys come from your LLM provider dashboard; Google OAuth Web Client IDs come from **Google Cloud Console -> APIs & Services -> Credentials** (be sure to authorize both `http://localhost:3000` and your deployed `https://*.vercel.app` origin).

---

## API Documentation

FastAPI exposes interactive **OpenAPI / Swagger** documentation at `http://127.0.0.1:8000/docs` (or [live docs](https://raahi-api-li9u.onrender.com/docs)). Private profile, plan, saved-place, assistant, and expense endpoints require a signed session (`HttpOnly` cookie or `Authorization: Bearer` token issued automatically via `POST /api/auth/guest` or `POST /api/auth/google`) and enforce strict `owner_id` isolation.

| Group | Method & Endpoint | Auth Required | Purpose |
|---|---|---|---|
| **Health & Cities** | `GET /api/health` | Public | Startup readiness, city list & DB loaded place count |
| | `GET /api/cities`, `GET /api/cities/{city_id}` | Public | Destination metadata, zones, bounding box & center coordinates |
| | `GET /api/places/preview` | Public | Lightweight place preview cards by city/category |
| **Auth & Session** | `GET /api/auth/config` | Public | Returns Google Sign-In enablement & Client ID |
| | `POST /api/auth/guest` | Public | Issues signed guest identity (`usr_guest_*`) & cookie/Bearer token |
| | `POST /api/auth/google` | Public | Verifies Google ID token via `tokeninfo` & links account |
| | `GET /api/auth/me`, `POST /api/auth/logout` | Session | Returns current caller identity or clears session cookie |
| **Profiles** | `POST /api/profiles/parse` | Rate-limited | Parses NL trip text into validated `TripProfileInput` bounds |
| | `POST /api/profiles`, `GET /api/profiles` | Session / Owner | Create or list caller-owned trip profiles |
| | `GET/PUT/DELETE /api/profiles/{profile_id}` | Owner | Read, update, or remove a caller-owned profile |
| **Recommendations** | `GET /api/recommendations/anchors` | Public | Returns key landmark/zone anchor points for a city |
| | `GET` / `POST /api/recommendations` | Optional | Config-weighted attractions, stays, dining & tips with score factors |
| **Plans & Editing** | `GET /api/plans`, `GET /api/plans/{plan_id}`, `GET /api/plans/by-profile/{profile_id}` | Owner | Retrieve caller-owned trip plans |
| | `POST /api/plans/generate`, `POST /api/plans/circuit` | Owner | Deterministically build single-city or multi-city itineraries |
| | `POST /api/plans/{plan_id}/edit`, `POST /api/plans/{plan_id}/edit-preview` | Owner | Lock, reorder, add/remove/replace, change duration, move days, or preview diff |
| | `POST /api/plans/{plan_id}/chat-edit`, `POST /api/plans/{plan_id}/undo`, `POST /api/plans/{plan_id}/swap` | Owner | Natural-language mapped edit, version rollback, or stop swap |
| | `POST /api/plans/{plan_id}/replan`, `GET /api/plans/{plan_id}/map-data` | Owner / Share | Closed/rain/late repair & route polyline + corridor food data |
| | `POST /api/plans/{plan_id}/share`, `GET /api/plans/shared/{share_token}` | Owner / Public Token | Issue opaque `shr_*` read-only link or fetch PII-scrubbed plan |
| **Assistant & Saved** | `POST /api/assistant/query` | Owner | Context-scoped In-Trip Helper with budget, weather & nearby stops |
| | `GET/POST/DELETE /api/saved-places` | Owner | Bookmark, list, or delete saved destination places |
| **Transport, Budget, Safety, Demo** | `GET /api/transport/origins`, `GET` / `POST /api/transport/rank` | Public | Ranked rail/air/bus/cab options from origin city |
| | `GET /api/budget/{plan_id}`, `POST /api/budget/expenses`, `DELETE /api/budget/expenses/{expense_id}` | Owner | 5-category planned-vs-actual estimate & owner-scoped expenses |
| | `GET /api/safety`, `POST /api/demo/bootstrap` | Public / Session | City emergency contacts & scam advisories; pre-built sample trip |

---

## Testing

All automated tests, dataset integrity validations, TypeScript checks, and production build checks below were executed directly against this codebase:

```bash
# Run complete automated validation (5 city validators + pytest + tsc + vitest):
python scripts/manage.py all

# Run individual automated suites:
python scripts/manage.py validate --city all
python -m pytest
cd frontend && npx tsc --noEmit && npm test
cd frontend && npm run build
```

| Verification Suite | Scope | Verified Result |
|---|---|---|
| **Dataset Schema Validator** (`scripts/validate_places.py`) | Required fields, bounding-box coordinates, confidence/provenance flags & photo uniqueness across all 5 cities | **5/5 cities passed** (`452 + 195 + 170 + 105 + 73 = 995` CSV places) |
| **Backend Automated Suite** (`pytest`) | Ownership isolation (`401`/`403`), rate limits, NL parser bounds, 20+ planner constraint tests, multi-city circuits, quality eval, replanning & assistant fallbacks | **91 passed** across `15` test files |
| **TypeScript Static Check** (`tsc --noEmit`) | Strict frontend component, API client & state typing | **Exit code `0`** (`0` errors) |
| **Frontend Component & Flow Tests** (`vitest` + React Testing Library) | Onboarding, Explore, Plan Dashboard/Editor, Map animations, Transport, Budget offline queue, Safety, Floating Chatbot & Detail Modal | **29 passed** across `11` test files |
| **Production App Build** (`next build`) | Next.js App Router compilation & static/dynamic optimization | **11/11 routes compiled** (Exit code `0`) |

> **Automated vs. Manual Testing:** Automated suites run headless (`TestClient`, `jsdom`, mocked network/browser APIs). End-to-end live-browser walkthroughs and human System Usability Scale (SUS) sessions are separated cleanly in the [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) and [`docs/USABILITY_KIT.md`](docs/USABILITY_KIT.md) kits.

---

## Deployment

Raahi uses a split architecture documented in [`docs/DEPLOY.md`](docs/DEPLOY.md):

1. **Backend on Render (configured via [`render.yaml`](render.yaml)):**
   - Connect `Shadoww002/Raahi` on branch `main` with **Root Directory left blank** (so both `backend/` and `data/` are mounted).
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check:** `/api/health`
   - **Persistence:** Configure `RAAHI_DB_URL` with a PostgreSQL URL (Neon, Supabase, or Render Postgres) and `RAAHI_SESSION_SECRET`; without `RAAHI_DB_URL`, the container falls back to ephemeral local SQLite.
   - *(Docker Alternative)* [`Dockerfile.backend`](Dockerfile.backend) packages `backend/` + `data/` on port `7860` for Hugging Face Spaces or container hosts.
2. **Frontend on Vercel:**
   - Import the repository with **Root Directory** set to `frontend`.
   - Set `NEXT_PUBLIC_API_URL` and `RAAHI_BACKEND_URL` to your deployed backend origin (e.g. `https://raahi-api-li9u.onrender.com`).

---

## Security and Privacy

- **Automatic Session Signing:** Every visitor receives a server-signed `HttpOnly` cookie and Bearer token (`usr_guest_*`) via HMAC-SHA256 (`RAAHI_SESSION_SECRET`), optionally linked to a verified Google ID token (`POST /api/auth/google`).
- **Server-Side Ownership Enforcement:** Every profile, itinerary plan, stop modification, saved place, and expense ledger mutation passes through `assert_owner`, rejecting cross-user reads or writes with HTTP `403`.
- **PII-Scrubbed Trip Sharing:** Public share links use opaque `shr_*` tokens serving read-only itinerary snapshots with account identifiers stripped.
- **Rate Limiting & Input Validation:** Sliding-window IP rate limiters protect auth (`30/min`), writes (`45/min`), NL parsing (`25/min`), and demo bootstrap (`12/min`) endpoints with `429 Retry-After` responses, while Pydantic v2 schemas validate bounds on every payload.
- **Credential Hygiene:** API keys, database URLs, and session secrets live strictly in `.env` / platform environment settings and are excluded via `.gitignore`.

---

## Known Limitations

- **Curated Estimates vs. Live Booking APIs:** Intercity rail, flight, bus, and cab options use editable curated fare/duration estimates and outbound deep links (`IRCTC`, `RSRTC`, `Google Flights`) rather than live seat inventory or ticket checkout.
- **Map Tiles & Weather Connectivity:** Animated map playback uses local coordinates and route sequences offline, while OpenStreetMap raster tiles and Open-Meteo forecasts (`15-min` cache, `2.0s` timeout) require active network connectivity to refresh.
- **Venue Hours & Tariffs:** Monument entry fees and opening hours can shift seasonally or during festivals; Raahi preserves estimate indicators rather than claiming real-time municipal updates.
- **Group Expense Splitting:** Multi-traveler group counts scale estimates cleanly, while Splitwise-style multi-user shared settlement is outside current scope.
- **Human Usability Trials Pending Execution:** The 8–10 participant usability protocol and SUS survey ([`docs/USABILITY_KIT.md`](docs/USABILITY_KIT.md)) are prepared for field sessions with live volunteers.

---

## Roadmap

- **Completed:**
  - Unified `Place` schema, Overpass cleaning pipeline & 5-city verified catalog (`1,027` DB records, `80` unique Commons photos).
  - Guest + optional Google session auth, owner isolation (`401`/`403`), rate limiting, SQLite/PostgreSQL migrations (`0001`–`0004`).
  - Deterministic recommender, greedy + 2-opt planner, 10-rule validator, quality evaluator, lock/move/duration/chat-diff editor & multi-city circuit planner.
  - Trip Workspace Dashboard, floating Context AI Helper (*Ask Raahi*), 60fps MapLibre route playback with `850 m` food corridors, offline budget ledger, safety panel, and Vercel + Render deployment.
- **Ready for Owner Review / Execution:**
  - Capture live UI screenshots into [`docs/screenshots/`](docs/screenshots/README.md).
  - Conduct moderated 8–10 participant System Usability Scale (SUS) trials using [`docs/USABILITY_KIT.md`](docs/USABILITY_KIT.md).
- **Planned (Future Extensions):**
  - Additional Rajasthan destinations (**Bikaner**, **Mount Abu**, **Chittorgarh**, **Ranthambore**) via new `data/cities/*.json` manifests with zero planner code changes.
  - Multi-user shared group expense splitting & optional live transit/ticketing feeds.
  - Continuous municipal tariff & festival-closure refresh workflows.

---

## Contributing

Contributions to improve dataset accuracy, add new Rajasthan city manifests, or refine tests are welcome:

1. Fork the repository (`https://github.com/Shadoww002/Raahi`).
2. Create a feature branch (`git checkout -b feat/your-improvement`).
3. Keep city data additions provenance-tagged (`source`, `verified`, `last_verified_date`, `confidence`).
4. Verify everything passes locally before opening a pull request:
   ```bash
   python scripts/manage.py all
   ```
5. Open a clear pull request describing what changed and how it was verified.

---

## License

No `LICENSE` file is currently included in this repository. Before redistributing, forking for commercial use, or publishing derivative packages, please add or confirm the repository's open-source license with the project maintainer.

---

## Acknowledgements and Contact

### Built With Open Data & Open-Source Tooling
- **Geographic Data & Attribution:** [OpenStreetMap](https://www.openstreetmap.org/) & Overpass API contributors, [Wikimedia Commons](https://commons.wikimedia.org/), [Project OSRM](https://project-osrm.org/), and [Open-Meteo](https://open-meteo.com/).
- **Core Frameworks:** Next.js, React, Tailwind CSS, MapLibre GL JS, FastAPI, Pydantic, SQLAlchemy, Pytest, and Vitest.

### Maintainer & Extended Documentation
- **Maintainer:** [@Shadoww002](https://github.com/Shadoww002) · B.E. AI & Data Science Minor Project ([GitHub Repository](https://github.com/Shadoww002/Raahi))

<details>
<summary><strong>Browse All Project Documentation (<code>docs/</code>)</strong></summary>

- [System Architecture Diagrams & Capture Checklist](docs/ARCHITECTURE.md)
- [Automated Test Report & Known Limitations](docs/TEST_REPORT.md)
- [Unified Place Schema & Data Dictionary](docs/SCHEMA.md)
- [Design System Specification](docs/DESIGN_SYSTEM.md)
- [Cloud Deployment Guide (Render + Vercel + Docker)](docs/DEPLOY.md)
- [3-Minute Live Demo Script & Viva Q&A](docs/DEMO_SCRIPT.md)
- [Usability Test Kit & SUS Questionnaire](docs/USABILITY_KIT.md)
- [Dependency Log](docs/DEPS.md)
- [Milestone Concept Walkthroughs (`M0`–`M9`)](docs/concepts/M0-data-foundation.md)

</details>
