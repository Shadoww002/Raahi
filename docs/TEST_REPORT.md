# Raahi Automated Test Report, Audit Results & Future Work

---

## 1. Automated Test Suite Inventory (`68` Backend + `17` Frontend Tests)

All suites executed via a single command (`python scripts/manage.py all`) plus TypeScript (`npx tsc --noEmit`) and Next.js production build (`npm run build`), with **zero skipped or relaxed assertions**.

### 1.1 Data Pipeline & Schema Integrity (`data/`)
- **Pipeline Command:** `python scripts/clean_places.py --city jaipur && python scripts/validate_places.py --city jaipur`
- **Observed Result (`VALIDATION PASSED.`):**
  - Raw OpenStreetMap Overpass snapshot elements ingested: **`1,026`**
  - Clean, deduplicated unified places in [places.csv](file:///c:/Users/sanju/OneDrive/Desktop/Travel/data/places.csv): **`510`** (`205` attractions, `170` food venues, `135` stays; well above the `>= 150` gate)
  - Confidence distribution: `27` high, `113` medium, `370` low; `70` mapped OSM opening hours; `16` Wikidata links
  - Manual review prioritization list: **`60` top places** generated in [VERIFY_ME.md](file:///c:/Users/sanju/OneDrive/Desktop/Travel/data/VERIFY_ME.md) (`0` manually verified yet)

### 1.2 Backend Suite (`pytest` — **68 passed** across 11 files)

| Test File | Scope Verified | Cases |
|---|---|---|
| `tests/test_places_schema.py` | Unified `Place` invariants, bbox validation, hours/price flags & Commons media provenance | 4 passed |
| `tests/test_overpass_pipeline.py` | Offline Overpass fixture cleaning, deduplication, `VERIFY_ME.md` generation | 5 passed |
| `tests/test_profile_parser.py` | NL parser extraction accuracy on 10+ diverse trip descriptions (rule fallback + mocked LLM) | 12 passed |
| `tests/test_api_profiles.py` | SQLite profile CRUD & OpenAPI city stats endpoints | 3 passed |
| `tests/test_recommender.py` | Config weights sum-to-1.0, stay/food/attraction/tip scoring separation, factor explanations | 6 passed |
| `tests/test_planner.py` | Deterministic planner + 10-rule validator across **20 contrasting profiles** & stop swapper | 24 passed |
| `tests/test_route_corridor.py` | Local equirectangular corridor food-stop matching & `/api/plans/{id}/map-data` | 3 passed |
| `tests/test_transport.py` | 6-factor transport ranker, solo vs senior differentiation, weights override, REST API | 5 passed |
| `tests/test_budget.py` | Budget defaults, 5-cat baseline, M5 attachment, SQLite expense CRUD & variance alerts | 2 passed |
| `tests/test_replan_and_safety.py` | Closed/Rain/Late replanning invariants & curated safety endpoint provenance | 3 passed |
| `tests/test_demo.py` | One-click Demo bootstrap creating sample profile, 3-day plan & 3 seeded expenses | 1 passed |

### 1.3 Frontend Suite (`vitest` — **9 files / 17 tests passed**) + TypeScript + Next.js Build
- `__tests__/onboarding.test.tsx` (`2` tests): `Padharo!` hero render, NL parse + SQLite profile save
- `__tests__/explore.test.tsx` (`1` test): Category tabs + factor math drawer
- `__tests__/plan.test.tsx` (`1` test): Multi-day timeline, constraint badge, travel legs, day switching
- `__tests__/map.test.tsx` (`2` tests): Playback controls, Day Scrubber, corridor food stops, SVG non-WebGL fallback
- `__tests__/transport.test.tsx` (`1` test): Origin switching, match scores, official booking links
- `__tests__/budget.test.tsx` (`1` test): Pre-trip category bars, adding & deleting expenses live
- `__tests__/replan_safety.test.tsx` (`2` tests): Rain replanning & safety dial/scam cards
- `__tests__/demo_pwa.test.tsx` (`2` tests): Skip link, Service Worker registration, 1-click Demo Trip bootstrap
- `__tests__/ux_enhancements.test.tsx` (`5` tests): Mobile bottom nav, clean footer, Wikimedia image + attribution, mini factor bars, 3-step stepper, Budget Donut Chart + query pre-fill, Safety Copy button, Plan Day Theme + Quick Log link, Map Fullscreen + Route Sequence
- **TypeScript (`npx tsc --noEmit`):** Exit code `0`
- **Production Build (`npm run build`):** `11/11` static/dynamic Next.js App Router pages compiled cleanly (`next build` zero warnings/errors)

### 1.4 Headless Chrome Mobile Lighthouse Audit (`/`, Production Build M8)
- **Performance:** **`96 / 100`** (target `>= 85`)
- **Accessibility:** **`100 / 100`** (`color-contrast` = `1.0`)
- **Best Practices:** **`100 / 100`**
- **SEO:** **`100 / 100`**

---

## 2. Known Limitations & Future Work

1. **Unverified OSM & Curated Price/Hours Estimates (`0 / 510` verified):**
   - All seeded places, entry fees, hotel price bands, transport ranges, and safety helplines currently carry `verified: false` and explicit `EST` flags until confirmed using [VERIFY_ME.md](file:///c:/Users/sanju/OneDrive/Desktop/Travel/data/VERIFY_ME.md) and owner edits in `data/curated/`.
   - **Future work:** Build a lightweight reviewer web UI or admin CLI workflow (`scripts/verify_place.py`) that stamps `verified: true` and `last_verified_date` directly into `places.csv` cleanly.
2. **Rajasthan Multi-City Expansion (Udaipur, Jodhpur, Jaisalmer):**
   - Because Raahi separates all domain logic from `data/cities/<city_id>.json`, adding Udaipur or Jodhpur requires zero Python or UI code changes — only adding city manifests, Overpass scrapes, and curated tips/transport/safety JSONs, plus an inter-city multi-stop Rajasthan circuit router connecting cities.
3. **Live Travel, Traffic & Weather APIs:**
   - Curated intercity transport options (`5` corridors) use static ranges and external links (`IRCTC`, `Google Flights`, `RSRTC`), while city routing falls back cleanly from public OSRM to Haversine when offline or rate-limited.
   - **Future work:** Integrate open government transit feeds, Open-Meteo real-time forecast polling to suggest proactive M7 **Rain Swaps**, and live monument holiday calendars.
4. **Real Bookings & Multi-Traveler Expense Sync:**
   - Currently users click outbound deep links to complete bookings on official portals (`IRCTC`, `RSRTC`), and expense tracking is single-device SQLite backed.
   - **Future work:** Add user accounts, shared Splitwise-style group expense reconciliation, and booking confirmation PDF/SMS parsing to auto-populate `/budget`.
