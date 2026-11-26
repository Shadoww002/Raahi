# Raahi — 3-Minute Live Demo Script & Viva Defense Guide

> **Target Runtime:** **2 min 45 sec** (leaves 15 s buffer inside a strict 3-minute evaluation slot).
> **Before you step on stage / share screen:**
> 1. Run `python scripts/manage.py dev` (verify `http://127.0.0.1:8000/api/health` returns `{"status": "ok"}`).
> 2. Open `http://localhost:3000` in Chrome (optionally enable Device Toolbar `Pixel 7` mobile view for a crisp mobile-first demo, or standard desktop).
> 3. Clear any leftover custom profile via **Exit Demo Mode** / **Start a new profile** so `"Padharo!"` starts clean.

---

## Timed Walkthrough Script (< 3 Minutes)

### 0:00 – 0:25 | Onboarding & Honest Data Promise (`/`)
- **Action:** Point to the **"Padharo!"** greeting and the **`510 Jaipur spots mapped (OSM)`** badge.
- **Click:** **Launch Pre-Loaded Demo Trip (3-Day Jaipur)** *(or paste: `"3 days in Jaipur with parents, love heritage forts and veg street food, relaxed mid budget"` → **Understand My Trip** → **Save Profile**)*.
- **Say:** *"Raahi greets travelers with 'Padharo!' and turns plain-English preferences into a validated JSON trip profile — working 100% locally via our deterministic parser even with zero LLM API keys. Notice every unverified place clearly surfaces honest `EST` / Unverified badges."*

### 0:25 – 0:55 | Transport Ranking & Explainability (`/transport`)
- **Action:** Click **Transport** in the top nav (show **Delhi NCR**, toggle **Bengaluru** briefly, click **Inspect 6-factor score breakdown**).
- **Say:** *"Getting to Jaipur compares rail, flight, highway cab, and bus across 6 weighted factors from config — Budget, Comfort, Door-to-Door Time, Season Weather, Safety, and Preference. Because Bengaluru is 1,980 km away, 3-day trips favor a direct flight; from Delhi, express rail and expressway cab rank top, with outbound IRCTC/Flights deep links instead of fake scraped fares."*

### 0:55 – 1:30 | Constraint-Based Itinerary & Live Rain Re-Plan (`/plan`)
- **Action:** Click **Itinerary** (`/plan`). Highlight the green **`10/10 Constraints Verified`** badge, Day tabs, and **Adapt Day 1 for Surprises** → click **Switch to Rain-Safe** (or **Shift Day Schedule +2 hours**).
- **Say:** *"Instead of unverified text itineraries, our greedy + 2-opt planner guarantees every day satisfies 10 hard constraints: opening hours, Haversine/OSRM travel time, lunch and dinner slots, veg diet safety, mobility limits, and daily budget. And if rain hits or you wake up late, deterministic re-planning swaps outdoor sites indoors and re-runs the 10-rule validator before saving."*

### 1:30 – 2:10 | HERO: 60fps Animated Route Map (`/map`)
- **Action:** Click **Animate Route Map** (jumps to `/map`). Press **Play Route** (`2×` speed), watch the animated marker move smoothly leg-by-leg, and scrub the **Day Scrubber** + switch to **Day 2** while pointing out **Food Along This Route**.
- **Say:** *"Here is Raahi's hero animated route map powered by MapLibre GL JS and OpenStreetMap. As our traveler moves leg by leg at 60fps, travel time updates smoothly and local geometric corridor projection highlights top-rated vegetarian food stops within 0.85 km right as you pass them."*

### 2:10 – 2:45 | Live Budget Tracker, Safety Panel & Architecture Close (`/budget`, `/safety`)
- **Action:** Click **Budget** (`/budget`), add a quick chip expense (`+ ...` -> **Add Expense**) so **Actual Spent** and the **Food & Chai** bar jump live; then click **Safety** (`/safety`) highlighting emergency `Dial 112` cards & **"Monument Closed" Scam Warnings**.
- **Say:** *"Finally, travelers track real receipts against their 5-category pre-trip baseline — stay, food, transport, monument entries, and 10% contingency buffer — and check neighborhood cautions, emergency dial cards, and scam warnings offline via our PWA Service Worker. Adding another Rajasthan city like Udaipur only needs a city JSON manifest and CSV/curated files with zero code changes. Thank you — happy to answer questions!"*

---

## Top 5 Likely Viva Questions & Crisp Answers

1. **Q: Where is AI / Data Science actually used vs deterministic rules?**
   - **A:** Natural-language preference extraction uses an optional LLM with a regex/NLP rule fallback (`backend/app/llm/`). Place and transport ranking use multi-factor weighted linear scoring (`score = 100 * sum(w_k * f_k)`) over engineered features (budget quantile fit, spatial decay, dietary/accessibility filters, seasonality), plus combinatorial optimization (**greedy construction + 2-opt local swap refinement**) and geometric corridor projection (`route_progress` onto polylines) for itineraries and maps.
2. **Q: How do you ensure recommendations aren't black-box hallucinations?**
   - **A:** Every score returns all factor contributions (`ScoreFactorContribution`), and `"Why this"` explanations are grounded directly in the top numeric point contributions (e.g. `"+23.0 pts"`). All unverified Overpass/curated records carry `verified: false`, `confidence`, and `EST` badges.
3. **Q: Does your app break if the LLM key is missing or OSRM demo server is offline?**
   - **A:** No — tested in CI (`pytest` runs with `llm_api_key=""` and `use_osrm=false`). Missing LLM keys seamlessly use rule-based NL parsing + factor templates; unavailable OSRM cleanly falls back to `haversine_km * 1.35 / 22 km/h` labeled as an estimate; offline PWA clients read cached itineraries, safety helplines, and budgets from `sw.js`.
4. **Q: Why SQLite instead of Postgres or Firebase?**
   - **A:** SQLite requires zero external DB setup for examiners (`make dev` runs end-to-end in under 10 minutes), still runs through full typed SQLAlchemy 2.0 ORM tables (`places`, `trip_profiles`, `trip_plans`, `trip_expenses`), and can switch to Postgres via a single `DATABASE_URL` env variable.
5. **Q: How easily can Raahi expand to Udaipur or Jodhpur?**
   - **A:** Zero Python or TypeScript code changes. Adding `data/cities/udaipur.json` (bounding box, zones, file paths), running `scripts/manage.py seed/clean/validate --city udaipur`, and adding `curated/udaipur_*.json` automatically serves the new city across every API endpoint.
