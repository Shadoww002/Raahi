# Raahi Data Schema & Data Dictionary (`docs/SCHEMA.md`)

> **Architecture Rule:** Raahi uses **one unified `Place` model** (`stay | food | attraction | tip`) and **city-agnostic config files** (`data/cities/<city>.json`). Adding a new city means adding data files — zero code changes.

---

## 1. City Config Manifest (`data/cities/<city_id>.json`)

Supported cities (`jaipur`, `udaipur`, `jodhpur`, `jaisalmer`, `pushkar`) each define geographic bounds, zones, and data paths:

| Field | Type | Description |
|---|---|---|
| `city_id` | `string` | Lowercase slug (`"jaipur"`, `"udaipur"`, `"jodhpur"`, `"jaisalmer"`, `"pushkar"`). |
| `display_name` | `string` | Human-readable city name. |
| `tagline` | `string` | Short subtitle displayed in city picker cards. |
| `state`, `country`, `currency` | `string` | Region metadata (`"Rajasthan"`, `"India"`, `"INR"`). |
| `center` | `{lat, lon}` | Default map center coordinates. |
| `bbox` | `{south, west, north, east}` | Strict geographic bounding box for Overpass queries and coordinate checks. |
| `places_csv` | `string` | Path relative to repo root for cleaned places CSV (e.g., `"data/places.csv"`, `"data/udaipur_places.csv"`). |
| `raw_overpass_json` | `string` | Path to raw Overpass API snapshot. |
| `verify_md` | `string` | Path to owner verification checklist (`data/VERIFY_ME*.md`). |
| `curated_landmarks_json` | `string` | Path to curated flagship monuments, evening spots, fees, weekday schedules & safety advisories (`data/curated/<city>_landmarks.json`). |
| `curated_tips_json` | `string` | Path to curated tips/scams/etiquette JSON for `tip` places. |
| `curated_transport_json` | `string` | Path to curated intercity transport corridors JSON. |
| `curated_safety_json` | `string` | Path to curated emergency helplines, area cautions, and scam warnings JSON. |
| `curated_media_json` | `string` | Path to Wikimedia Commons thumbnails & attributions resolved from OSM `wikidata_id` tags. |
| `default_area` | `string` | Fallback zone label outside configured radii. |
| `min_places_threshold` | `int` | Validator gate (`150` for major cities; `100` Jaisalmer; `70` Pushkar). |
| `zones` | `list[ZoneConfig]` | Neighborhood centroids (`{name, lat, lon, radius_km, aliases, vibe_note}`). |

---

## 2. Unified `Place` Schema (`data/*places.csv` & [place.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/models/place.py))

In CSV files, list-valued fields (`vibes`, `suitable_groups`, `diet_tags`, `estimated_fields`, `closed_weekdays`) are pipe-separated strings and booleans are `true` / `false`. Empty optional numeric or string fields are `""`.

### 2.1 Identity & Location

| Column | Type | Required | Source / Rule | Description |
|---|---|---|---|---|
| `place_id` | `string` | Yes | Deterministic | Unique slug: `<city>-<category>-<name_slug>-<osm_or_curated_ref>`. |
| `city` | `string` | Yes | City config | City identifier matching `city_id`. |
| `name` | `string` | Yes | OSM / Curated | Primary display name (noise shops, generic shrines, and Western QSR chains excluded during cleaning). |
| `name_local` | `string` | No | OSM `name:hi` | Local/Hindi script name if distinct. |
| `category` | `enum` | Yes | Mapped | One of: `stay`, `food`, `attraction`, `tip`. |
| `subcategory` | `string` | Yes | Mapped | Controlled subtype (e.g., `fort_palace`, `temple_spiritual`, `heritage_haveli`, `street_food`, `cafe`, `scam_warning`). |
| `lat`, `lon` | `float` | Yes | OSM / Curated | WGS84 coordinates strictly inside city `bbox`. |
| `area` | `string` | Yes | Zone matcher | Neighborhood/zone from city config. |
| `address` | `string` | No | OSM `addr:*` | Street/postcode assembled from OSM tags (`""` if unmapped). |

### 2.2 Personalization, Visitor Fees & Scheduling Attributes

| Column | Type | Required | Source / Rule | Description |
|---|---|---|---|---|
| `vibes` | `list[str]` | Yes | Derived from tags | Pipe-separated tags (`heritage`, `spiritual`, `food`, `shopping`, `nature`, `nightlife`, `photography`, `hidden_gem`, `art_culture`, `wellness`). |
| `suitable_groups` | `list[str]` | Yes | Derived / Curated | Tags from `{solo, couple, family, group, kids, seniors}`. |
| `stay_tier` | `string` | No | Derived for `stay` | `hostel`, `budget`, `mid`, `luxury`, `heritage_haveli`, or `""`. |
| `diet_tags` | `list[str]` | No | Derived for `food` | Tags (`veg`, `vegan`, `non_veg`, `jain_friendly`, `street_food`, `rajasthani`, `cafe`, `sweets`) used for strict dietary exclusion. |
| `budget_tier` | `enum` | Yes | Derived / Estimate | `free`, `budget`, `mid`, `luxury`, `unknown`. |
| `price_min_inr`, `price_max_inr` | `int?` | No | Estimate / Verified | Typical INR range (`""` if unknown). |
| `entry_fee_inr` | `int?` | No | OSM / Estimate | Base entry fee in INR (`""` if unknown). |
| `entry_fee_indian_inr`, `entry_fee_student_inr`, `entry_fee_foreign_inr` | `int?` | No | Curated / Verified | Visitor-category ticket tiers used when `profile.visitor_type` is `indian`, `student`, or `foreign`. |
| `price_is_estimate` | `bool` | Yes | Provenance flag | `true` whenever costs/fees are estimates; `false` only if confirmed or explicitly `fee=no`. |
| `opening_hours_osm` | `string` | No | OSM `opening_hours` | **Verbatim** OSM opening hours tag (`""` if absent). |
| `opening_hours_by_day` | `dict/JSON` | No | Parsed `Mo..Su` | Structured per-weekday windows (e.g. `{"mon": "09:00-17:30", "tue": "closed"}`). |
| `closed_weekdays` | `list[int]` | No | Parsed OSM | Weekday indices `0` (Mon)–`6` (Sun) when attraction is closed; enforced by planner & validator. |
| `typical_open_time`, `typical_close_time` | `string` | No | Parsed or Estimate | `HH:MM` 24h planning bounds (`hours_is_estimate=true` when not directly from OSM). |
| `hours_is_estimate` | `bool` | Yes | Provenance flag | `true` if hours are category planning estimates rather than verbatim OSM/verified hours. |
| `best_time_of_day` | `enum` | Yes | Heuristic / Curated | `morning`, `afternoon`, `evening`, `night`, `any`. |
| `estimated_duration_min` | `int` | Yes | Planning estimate | Typical visit duration in minutes (`0` for `stay`/`tip`). |
| `mobility_access` | `enum` | Yes | OSM / Curated | `easy`, `moderate_stairs`, `steep_climb`, `unknown`. |
| `crowd_level` | `enum` | Yes | Heuristic | `low`, `medium`, `high`, `unknown`. |
| `indoor_outdoor` | `enum` | Yes | Category heuristic | `indoor`, `outdoor`, `mixed` (drives rain & heat-aware scheduling). |
| `is_must_see` | `bool` | No | Curated landmarks | Elevates iconic flagship sites in ranking and stops truncation. |
| `is_evening_experience` | `bool` | No | Curated / Subcategory | Identifies twilight ghats, markets, cultural shows, and rooftop dinners. |
| `is_chain` | `bool` | No | Pipeline detector | Flags QSR/chain restaurants for de-prioritization in favor of local experiences. |
| `safety_note` | `string` | No | Curated advisories | Contextual caution displayed on stop cards / detail dialogs (e.g., evening lighting or touts). |

### 2.3 Provenance, Verification Tiers & Honesty Rules

| Column | Type | Required | Description |
|---|---|---|---|
| `verification_status` | `enum` | Yes | Explicit 3-way trust state surfaced on UI badges: `verified`, `estimated`, or `unknown`. |
| `verified` | `bool` | Yes | `false` by default on all seeded records; set `true` only after human verification. |
| `last_verified_date` | `string` | No | `YYYY-MM-DD`; **must be empty** when `verified == false`. |
| `confidence` | `enum` | Yes | `high`, `medium`, or `low` computed from heritage significance & tag richness (never inflated solely by raw OSM key count). |
| `source`, `short_description`, `estimated_fields`, `popularity_rank_score` | mixed | Yes | Origin string, factual summary, audited estimated fields, and rank score `[0..100]`. |
| `phone`, `website`, `wikidata_id`, `wikimedia_commons`, `image_attribution`, `osm_type`, `osm_id`, `osm_tags_summary` | mixed | No | Verbatim OSM contacts, attribution metadata, and compact OSM tag summary. |

---

## 3. Relational Persistence Tables ([db_models.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/models/db_models.py) & [migrations.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/backend/app/models/migrations.py))

Idempotent migrations (`0001_base_tables`, `0002_ownership_and_revisions`, `0003_plan_stops_and_accounts`, `0004_saved_places`) manage schema creation and upgrades across both SQLite (`data/raahi.db`) and PostgreSQL (`RAAHI_DB_URL`):

- `schema_migrations`: tracks applied migration version IDs.
- `user_accounts`: scoped guest and optional Google-authenticated traveler identities.
- `trip_profiles`: owner-scoped (`owner_id`) traveler profiles including `start_date`, `end_date`, `adults_count`, `children_count`, `seniors_count`, `visitor_type`, `safety_priority`.
- `places`: synced per-city mirror of cleaned CSV + curated landmark attributes.
- `trip_plans`: owner-scoped saved plans with optimistic revision `version`, undo snapshot `history_json`, `is_demo`, and optional opaque read-only `share_token` (`shr_*`).
- `plan_stops`: normalized indexed stop rows (`plan_id`, `day_number`, `order_index`, `place_id`, `locked`, `status`).
- `trip_expenses`: owner-scoped expense entries linked to `plan_id`.
- `saved_places`: owner-scoped bookmarked places (`id`, `owner_id`, `city_id`, `place_id`, `note`, `created_at`) exposed via `GET/POST/DELETE /api/saved-places`.

---

## 4. Automated Validation Invariants

Enforced by [validate_places.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/scripts/validate_places.py) and [test_places_schema.py](file:///c:/Users/sanju/OneDrive/Desktop/Travel/tests/test_places_schema.py):
1. Zero duplicate `place_id` values.
2. Zero coordinates outside the configured city `bbox`.
3. Zero `verified=true` records without `last_verified_date`, and zero `verified=false` records with a fake `last_verified_date`.
4. Zero empty `opening_hours_osm` records claiming `hours_is_estimate=false`.
5. Each city dataset meets its configured `min_places_threshold` across `stay`, `food`, and `attraction`.
