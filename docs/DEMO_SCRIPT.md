# Raahi — 3-Minute Live Demo Script & Viva Defense Guide

> **Target Runtime:** **2 min 45 sec** (leaves 15 s buffer inside a strict 3-minute evaluation slot).
> **Before you step on stage / share screen:**
> 1. Run `python scripts/manage.py start` (or `dev`) and verify `http://127.0.0.1:8000/api/health` returns `"status": "ok"` and all 5 cities (`jaipur`, `udaipur`, `jodhpur`, `jaisalmer`, `pushkar`).
> 2. Open `http://localhost:3000` in Chrome (optionally enable Device Toolbar `Pixel 7` mobile view for mobile-first evaluation).
> 3. Clear any stale profile via **Start a new profile** / **Exit Demo Mode** so `"Padharo!"` starts fresh.

---

## Timed Walkthrough Script (< 3 Minutes)

### 0:00 – 0:25 | Value-First Multi-City Onboarding & Honest Data Promise (`/`)
- **Action:** Point to the **"Padharo!"** open homepage, 5 Rajasthan city pills (**Jaipur, Udaipur, Jodhpur, Jaisalmer, Pushkar**), and the **Single-City / Multi-City Circuit** switcher.
- **Click:** **Launch Pre-Loaded Demo Trip** *(or type: `"I am a student planning a 3-day Jaipur trip with a budget of ₹6,000, forts and street food"` → **Understand My Trip** → **Save Profile**)*.
- **Say:** *"Raahi opens directly with value — no forced login wall, while automatically provisioning an isolated backend guest session behind the scenes. Plain-English preferences parse cleanly into structured constraints (like exact adult/child/senior counts and student budget tiers) without needing any paid LLM key, while card layouts stay clean and focused on what matters to travelers."*

### 0:25 – 0:55 | Transport Ranking & Explainability (`/transport`)
- **Action:** Click **Transport** in the workspace bar (show **Delhi NCR** -> selected city, toggle **Bengaluru**, click **Inspect 6-factor score breakdown**).
- **Say:** *"Getting there ranks rail, flights, highway cabs, and buses across 6 config-weighted factors — Budget, Comfort, Door-to-Door Time, Weather Suitability, Safety, and Preference — with honest `EST` badges and official IRCTC/Flights deep links instead of scraped prices."*

### 0:55 – 1:35 | Editable Itinerary, Chat Edits & In-Trip Companion (`/plan`)
- **Action:** Click **Itinerary** (`/plan`). Point out the **`Constraints Verified`** badge, lock one favorite fort (**Lock**), use the **Chat Editor** (*"Make Day 2 lighter"* or *"Adapt Day 1 for rain"*), and highlight Live **"What Should I Do Next?"** (`Arrived` / `Skip` / `Directions`), **Share Read-Only**, and **Download Offline**.
- **Say:** *"Unlike static LLM text lists, our greedy + 2-opt deterministic planner guarantees opening hours, weekday closures, summer heat windows, meal slots, and daily budget. Travelers can lock favorite stops, ask plain-English edits backed by validated planner tools, share a read-only link with family, or download everything offline."*

### 1:35 – 2:15 | HERO: 60fps Animated Route Map (`/map`)
- **Action:** Click **Map** (`/map`). Press **Play Route**, watch the animated traveler pin move leg by leg, scrub the **Day Scrubber**, and point out **Food Along This Route**.
- **Say:** *"Here is Raahi's hero animated route map built with MapLibre GL JS and OpenStreetMap. As you play through the day at 60fps, cached OSRM / Haversine fallback leg timings update smoothly and corridor geometry surfaces diet-safe food options right along your route."*

### 2:15 – 2:45 | Offline Budget Queue, Safety & Architecture Close (`/budget`, `/safety`)
- **Action:** Click **Budget** (`/budget`), log a quick expense showing live **Donut Chart** + **Planned-vs-Actual** bars (mention offline queueing), then click **Safety** (`/safety`) showing emergency `Dial 112 / 100 / 108` cards and scam warnings.
- **Say:** *"Travelers track actual spending against the 5-category pre-trip budget even offline via queued local sync, and have emergency helplines and neighborhood scam cautions ready offline. All 5 Rajasthan cities share one unified model and city-agnostic manifest architecture. Thank you!"*

---

## Top 5 Likely Viva Questions & Crisp Answers

1. **Q: Where is AI / Data Science actually used vs deterministic rules?**
   - **A:** Natural-language parsing (`backend/app/llm/profile_parser.py`) and conversational edit intent extraction (`chat_editor.py`) use an optional LLM with full regex/rule fallbacks. Recommendation ranking uses weighted linear factor scoring, planning uses **greedy construction + 2-opt swap optimization** plus an explicit **quality evaluation layer**, and map food matching uses geometric **polyline corridor projection**.
2. **Q: How do you prevent data hallucination and track dataset verification?**
   - **A:** All seeded Overpass records start as `verified: false` until owner verification via `data/VERIFY_ME*.md` and [verify_places.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/scripts/verify_places.py) stamps `verified: true`, `verification_status: verified`, and `last_verified_date` cleanly across the 5 cities (`995` CSV records + `32` curated tips). Field-level estimate flags and missing LLM/OSRM fallbacks remain tracked deterministically in schemas without cluttering traveler cards with technical verification pills.
3. **Q: How is user data isolated if guest mode has no login screen?**
   - **A:** The first interactive request auto-provisions an isolated guest user via `POST /api/auth/guest` with an `HttpOnly` signed cookie and Bearer token. All profiles, plans, and expenses verify server-side `owner_id`, blocking cross-user access (`401`/`403`) while `?share=` links strip PII and enforce read-only access.
4. **Q: Does Raahi support PostgreSQL or offline usage?**
   - **A:** Yes. SQLAlchemy + idempotent migrations (`backend/app/models/migrations.py`) run cleanly on SQLite locally and PostgreSQL (`RAAHI_DB_URL`) in production. On weak travel networks, **Download Offline** persists itineraries, safety contacts, and budget snapshots locally, while offline expenses queue automatically and sync once online.
5. **Q: How are multi-city Rajasthan trips planned?**
   - **A:** `POST /api/plans/circuit` ([multi_city.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/planner/multi_city.py)) coordinates per-city day allocations, runs the deterministic single-city planner + validator for each city, inserts curated intercity transit legs between consecutive cities, and totals local + intercity budgets transparently.
