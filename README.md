# Raahi — Jaipur Travel Companion

> **"Padharo! Welcome. Your trip, sorted."**

Raahi is an AI-powered, end-to-end Jaipur travel companion built as a complete product experience for a B.E. AI & Data Science minor project.

**Current Status:** Milestone 0 (Data Foundation)

---

## Quick Start (Under 10 Minutes)

### Prerequisites
- Python **3.11+** (tested on Python 3.14)
- Git
- Internet access only if refreshing raw OpenStreetMap data (`seed`); cleaning, validation, and tests run 100% offline against the cached raw snapshot.

### 1. Install Dependencies
```bash
# Using Make (Linux / macOS / Git Bash with make)
make setup

# Or cross-platform / Windows PowerShell:
python scripts/manage.py setup
```

### 2. Clean, Validate, and Test the Data Foundation
```bash
# Using Make:
make clean
make validate
make test

# Or run all offline M0 checks in one command on any OS:
python scripts/manage.py all
```

### 3. Refresh OpenStreetMap Data (Optional)
To re-query OpenStreetMap via the public Overpass API and regenerate `data/raw/jaipur_overpass.json`, `data/places.csv`, and `data/VERIFY_ME.md`:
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
│   ├── raw/jaipur_overpass.json    # Raw Overpass API snapshot (reproducible offline)
│   ├── places.csv                  # Cleaned, deduplicated Place records
│   └── VERIFY_ME.md                # Top ~60 places prioritized for manual verification
├── backend/app/
│   ├── config/                     # City-agnostic manifest loader
│   ├── models/                     # Unified Place Pydantic model & invariants
│   ├── services/                   # Geo math, Overpass pipeline, CSV loader
│   ├── recommender/                # Weighted scoring engine (Milestone 2)
│   ├── planner/                    # Constraint-based itinerary planner (Milestone 3)
│   ├── llm/                        # NL parser & phrasing with rule fallback (M1-M2)
│   └── routers/                    # FastAPI routes (Milestone 1+)
├── frontend/                       # Next.js App Router UI (Milestone 1+)
├── scripts/                        # CLI entry points (seed, clean, validate, manage)
├── tests/                          # Automated pytest suite
└── docs/
    ├── concepts/M0-data-foundation.md
    ├── SCHEMA.md
    └── DEPS.md
```

---

## Data Honesty Rules

1. **Observed facts only from OpenStreetMap (Overpass API) or verified owner edits.** Coordinates, names, verbatim `opening_hours_osm`, `phone`, `website`, `wikidata_id`, and `wikimedia_commons` tags are never invented.
2. **Explicit provenance on every record:** `source`, `verified` (defaults to `false`), `last_verified_date`, and `confidence` (`high | medium | low`).
3. **Estimates are always flagged:** Planning heuristics (`typical_hours`, `price_range`, `duration`, `crowd_level`) are explicitly listed in `estimated_fields` alongside `hours_is_estimate` and `price_is_estimate`.
4. **Owner verification workflow:** Confirm the ~60 top-ranked stops in [`data/VERIFY_ME.md`](data/VERIFY_ME.md) before demo day.

---

## Documentation
- [Milestone 0 Concept & Math Walkthrough](docs/concepts/M0-data-foundation.md)
- [Unified Place Schema & Data Dictionary](docs/SCHEMA.md)
- [Dependency Log](docs/DEPS.md)
- [Project Progress Tracker](PROGRESS.md)
