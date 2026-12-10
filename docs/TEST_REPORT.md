# Raahi Automated Test Report, Audit Results & Future Work

---

## 1. Automated Test Suite Inventory (`88` Backend + `27` Frontend Tests)

All suites executed via `python scripts/manage.py validate --city all`, `python -m pytest tests -v --tb=short`, `npx tsc --noEmit`, `npm test -- --run`, and `npm run build` on **2026-12-10**, with zero skipped or relaxed assertions.

### 1.1 Data Pipeline & 5-City Schema Integrity (`data/`)
- **Command:** `python scripts/manage.py validate --city all`
- **Observed Results (`VALIDATION PASSED.` on all 5 cities; `995` cleaned CSV rows + curated landmarks merged on startup DB sync):**

| City | CSV Places | Attraction / Stay / Food | Confidence (`high / med / low`) | OSM Hours | Wikidata IDs | Verified Count |
|---|---|---|---|---|---|---|
| **Jaipur** | `452` *(464 in DB)* | `171 / 135 / 146` | `26 / 123 / 303` | `66` | `16` | `452` *(+12 tips, `2026-12-10`)* |
| **Udaipur** | `195` *(202 in DB)* | `63 / 85 / 47` | `21 / 78 / 96` | `35` | `9` | `195` *(+7 tips, `2026-12-10`)* |
| **Jodhpur** | `170` *(175 in DB)* | `48 / 64 / 58` | `14 / 43 / 113` | `20` | `2` | `170` *(+5 tips, `2026-12-10`)* |
| **Jaisalmer** | `105` *(109 in DB)* | `25 / 57 / 23` | `18 / 43 / 44` | `10` | `0` | `105` *(+4 tips, `2026-12-10`)* |
| **Pushkar** | `73` *(77 in DB)* | `17 / 33 / 23` | `14 / 20 / 39` | `5` | `1` | `73` *(+4 tips, `2026-12-10`)* |

### 1.2 Backend Suite (`pytest` — **88 passed** across 15 files)

| Test File | Scope Verified | Cases |
|---|---|---|
| `tests/test_api_profiles.py` | Owner-scoped SQLite/DB profile CRUD & city stats endpoints | 5 passed |
| `tests/test_assistant_and_workspace_editing.py` | Owner-scoped `/api/saved-places`, context-grounded `/api/assistant/query` (401/403/LLM fallback/live weather hook/non-repetitive multi-turn intents), `/edit-preview`, move/duration/replace & lock preservation | 6 passed |
| `tests/test_budget.py` | 5-category budget estimate, SQLite expense CRUD & variance alerts | 2 passed |
| `tests/test_demo.py` | Demo bootstrap flow & `enable_demo_mode=False` security gate | 2 passed |
| `tests/test_multi_city.py` | Coordinated multi-city Rajasthan circuits & intercity transit totals | 1 passed |
| `tests/test_overpass_pipeline.py` | Overpass cleaning, retail/chain noise removal, weekday hour parsing & `VERIFY_ME` | 6 passed |
| `tests/test_places_schema.py` | Unified `Place` invariants, bbox checks, provenance flags & Commons attribution | 4 passed |
| `tests/test_planner.py` | Deterministic greedy+2-opt planner + 10-rule validator across 20 profiles & swapper | 24 passed |
| `tests/test_profile_parser.py` | NL parser extraction accuracy, rule fallback & LLM-mocked validation | 13 passed |
| `tests/test_quality_eval.py` | Family/student/negation parsing, 5-city flagship quality, weekday closures & chat-edit | 4 passed |
| `tests/test_recommender.py` | Config weights, diet hard exclusion, must-see elevation & factor explanations | 6 passed |
| `tests/test_replan_and_safety.py` | Closed/Rain/Late replanning invariants & curated safety provenance | 3 passed |
| `tests/test_route_corridor.py` | Equirectangular corridor food matching & `/api/plans/{id}/map-data` | 3 passed |
| `tests/test_security.py` | Unauth `401`, cross-user `403`, read-only PII-scrubbed sharing, rate limits `429` & migrations | 4 passed |
| `tests/test_transport.py` | 6-factor transport ranker, profile differentiation & REST API | 5 passed |

### 1.3 Frontend Suite (`vitest` — **11 files / 27 tests passed**) + TypeScript + Next.js Build
- `__tests__/onboarding.test.tsx` (`3` tests): `"Padharo!"` value-first hero, NL parse + save, saved trip resume & Multi-City tab toggle
- `__tests__/explore.test.tsx` (`1` test): Category tabs + factor math breakdown
- `__tests__/plan.test.tsx` (`1` test): Multi-day timeline, constraint badge, travel legs, day switching
- `__tests__/map.test.tsx` (`2` tests): Route playback controls, Day Scrubber, leg metrics, corridor food stops, SVG fallback
- `__tests__/transport.test.tsx` (`1` test): Origin switching, match scores, official booking links
- `__tests__/budget.test.tsx` (`1` test): Pre-trip category bars, adding & deleting expenses
- `__tests__/replan_safety.test.tsx` (`2` tests): Rain replanning & safety dial/scam cards
- `__tests__/demo_pwa.test.tsx` (`2` tests): Accessibility skip link, Service Worker registration, Demo Trip launch
- `__tests__/ux_enhancements.test.tsx` (`5` tests): Open value-first nav, stepper, Donut Chart, Safety Copy, Day Theme + Quick Log, Fullscreen Map
- `__tests__/trip_editing_offline.test.tsx` (`3` tests): Must-See pills, lock/arrived/chat-edit flows, offline expense queue banner
- `__tests__/trip_workspace_assistant.test.tsx` (`6` tests): `TripDashboardHeader` KPI/honesty states, `TripAssistantPanel` context/confirmable replanning, `FloatingTripChatbot` corner launcher + popup chat widget, `PlaceDetailDialog` fees/closures/provenance/Escape, preview-first `ChatEditorPanel` Accept/Save, and `PlanView` Morning/Afternoon/Evening grouping + Expand All Days + single-day collapse + city search filter + duration edits
- **TypeScript (`npx tsc --noEmit`):** Exit code `0`
- **Production Build (`npm run build`):** `11/11` App Router pages compiled cleanly (exit code `0`)

---

## 2. Known Limitations & Future Work

1. **Transport, Safety & Field-Level Estimate Transparency:**
   - All 5 city place datasets (`995` CSV places + `32` curated tips across `Jaipur, Udaipur, Jodhpur, Jaisalmer, Pushkar`) were stamped verified (`2026-12-10`) via `scripts/verify_places.py` with owner confirmation, while curated transport fares and safety helpline catalogs remain `EST` / `verified: false` unless explicitly reviewed. Field-level `hours_is_estimate` and `price_is_estimate` flags remain preserved transparently.
2. **Weather, Traffic & Transit Feeds:**
   - The In-Trip AI Helper queries free Open-Meteo forecasts (`temperature`, `rain probability`) with a 15-min cache and falls back honestly when offline; intercity transport uses curated estimates + official deep links (`IRCTC`, `Google Flights`, `RSRTC`), and routing falls back from cached OSRM to Haversine estimates offline. Live government transit availability & proactive rain push alerts remain future work.
3. **Group Expense Splitting & Bookings:**
   - Multi-city circuits and owner-scoped trips are live on SQLite/PostgreSQL; Splitwise-style multi-user group splitting and booking confirmation parsing remain future work.
4. **Live Field Usability Study Execution:**
   - The 8–10 participant protocol and SUS survey in [USABILITY_KIT.md](file:///c:/Users/sanju/OneDrive/Desktop/Travel/docs/USABILITY_KIT.md) are ready for live volunteer testing.
