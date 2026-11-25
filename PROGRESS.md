# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 0 — Data Foundation** (COMPLETE — awaiting user review & approval before starting Milestone 1)
- **Last Updated:** 2026-11-26

---

## Milestone 0 Summary

### Done
- Initialized repository skeleton matching `AGENTS.md`:
  - `/data` (`cities/jaipur.json`, `raw/jaipur_overpass.json`, `places.csv`, `VERIFY_ME.md`)
  - `/backend/app/{models,services,routers,planner,recommender,llm,config}`
  - `/frontend/{app,components,lib}` (Milestone 1+ placeholders)
  - `/docs` (`concepts/M0-data-foundation.md`, `SCHEMA.md`, `DEPS.md`)
  - `/scripts` (`seed_overpass.py`, `clean_places.py`, `validate_places.py`, `manage.py`)
  - `/tests` (`test_places_schema.py`, `test_overpass_pipeline.py`)
- Wrote Milestone 0 concept & step-by-step math doc: [`docs/concepts/M0-data-foundation.md`](docs/concepts/M0-data-foundation.md).
- Wrote schema & data dictionary: [`docs/SCHEMA.md`](docs/SCHEMA.md).
- Documented all dependencies in [`docs/DEPS.md`](docs/DEPS.md).
- Implemented city-agnostic config loader (`backend/app/config/city_loader.py`), unified `Place` model with strict provenance invariants (`backend/app/models/place.py`), Haversine & zone helpers (`backend/app/services/geo.py`), and CSV loader (`backend/app/services/place_loader.py`).
- Implemented Overpass seed, cleaning, Haversine+token deduplication, `VERIFY_ME.md` generator, and dataset validator (`backend/app/services/overpass_pipeline.py`).
- Seeded live Jaipur OSM data (`1,026` raw elements -> `510` deduplicated places: `205` attractions, `135` stays, `170` food) and generated top-60 checklist [`data/VERIFY_ME.md`](data/VERIFY_ME.md).
- Added one-command setup/test tooling (`Makefile` + cross-platform `scripts/manage.py`) and quick-start `README.md`.
- Verified `validate_places.py` passes and all `9` `pytest` tests pass.

### Not Done (Upcoming Milestones)
- **M1:** Design system + FastAPI/SQLite app shell + Next.js onboarding flow (form + NL parser).
- **M2:** Transparent weighted Recommender + "why this" explanations + stay/food/attraction/tip views.
- **M3:** Deterministic constraint-based itinerary planner + validator + plan view UI.
- **M4:** HERO animated route map (MapLibre GL JS).
- **M5:** Curated transport module with deep links.
- **M6:** Budget estimate + planned-vs-actual expense tracker.
- **M7:** Re-planning (closed/rain/late) + safety panel.
- **M8:** Performance, PWA offline cache, accessibility, demo mode.
- **M9:** Usability kit, SUS questionnaire, 3-minute demo script, report diagrams.

---

## Brutal Honesty & Known Data Issues (M0 Audit)
1. **Unverified facts & thin OSM fees/hours:** Out of `510` seeded places, `0` are verified (`verified=false` by rule), only `70` have verbatim OSM `opening_hours`, `16` have `wikidata` IDs, and OSM almost never maps INR entry fees (`VERIFY FEE` in `VERIFY_ME.md`). Stay and food prices are category-level INR estimates (`price_is_estimate=true`), not live property quotes.
2. **OSM typos & anomalies preserved verbatim:**
   - OSM maps Jaigarh Fort as `"Jaighar Fort"` and Nahargarh Fort as `"Nahargah Fort"`.
   - `"Nahargarh Biological Park"` has a raw OSM typo `opening_hours="Mo-Su 09:00-5:00"` (our parser rejects `close <= open` and falls back to an estimated daytime window while keeping the raw OSM tag visible).
   - Several famous Jaipur shopping markets (e.g., *Johari Bazaar*, *Tripolia Bazaar*) are mapped as streets/neighborhoods rather than `shop`/`marketplace` nodes in OSM, so only *Bapu Bazaar* (mapped as `shop=clothes`) appeared via Overpass. Curated bazaar/tip additions or owner review during `VERIFY_ME.md` will fill this gap cleanly.
3. **Confidence distribution:** `27` high, `113` medium, `370` low (many Jaipur cafes/hotels only have a name + amenity/tourism tag in OSM).
4. **Greater Jaipur bucket:** `~100+` outlying places fall outside the 9 inner-city zone circles and land in `"Greater Jaipur"`. That is truthful and works fine, though zone radii in `data/cities/jaipur.json` can be tuned if desired.
5. **Global Python 3.14 `langsmith` warning:** A pre-installed user-site `langsmith` pytest plugin emits a harmless `DeprecationWarning` on Python 3.14 during `pytest`; project tests themselves have zero warnings.

---

## Key Decisions Made & Why
1. **Master data in `data/places.csv` + `data/cities/<city_id>.json`:** Human-readable, spreadsheet-editable for verifying `VERIFY_ME.md`, diffable in Git, and 100% city-agnostic (adding a city requires zero code edits).
2. **Cached raw snapshot (`data/raw/jaipur_overpass.json`):** Allows `clean_places.py`, `validate_places.py`, and `pytest` to run deterministically offline without hitting Overpass rate limits, while `seed_overpass.py` refreshes live OSM data anytime.
3. **`overpass.openstreetmap.fr` prioritized first in mirror list:** During probing, `overpass-api.de` returned `502`, `kumi.systems` and `private.coffee` timed out on bbox queries, while `overpass.openstreetmap.fr` served 1,026 Jaipur elements in ~3 seconds.
4. **Separate `opening_hours_osm` from `typical_open_time` + `hours_is_estimate`:** Allows Milestone 3's planner to operate on time windows without ever disguising planning estimates as observed facts.
5. **Preserve Latin `name` when `name:en` is an alternate translation:** Keeps `"Jal Mahal"` instead of `"Lake Palace"`, while using `name:en` (`"Albert Hall"`) when `name` is in Devanagari script.
