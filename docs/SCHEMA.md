# Raahi Data Schema & Data Dictionary (`docs/SCHEMA.md`)

> **Architecture Rule:** Raahi uses **one unified `Place` model** (`stay | food | attraction | tip`) and **city-agnostic config files** (`data/cities/<city>.json`). Adding a new city means adding data files — zero code changes.

---

## 1. City Config Manifest (`data/cities/<city_id>.json`)

Every supported city has a JSON manifest defining its geographic bounds, zones, Overpass tags, and file paths.

| Field | Type | Description |
|---|---|---|
| `city_id` | `string` | Lowercase slug (e.g., `"jaipur"`). |
| `display_name` | `string` | Human-readable city name (e.g., `"Jaipur"`). |
| `state` | `string` | State/region (e.g., `"Rajasthan"`). |
| `country` | `string` | Country code/name (e.g., `"India"`). |
| `currency` | `string` | ISO currency code (e.g., `"INR"`). |
| `center` | `{lat, lon}` | Default map center coordinates. |
| `bbox` | `{south, west, north, east}` | Strict geographic bounding box used for Overpass queries and coordinate validation. |
| `places_csv` | `string` | Path relative to repo root for cleaned places CSV (e.g., `"data/places.csv"`). |
| `raw_overpass_json` | `string` | Path relative to repo root for raw Overpass API snapshot. |
| `verify_md` | `string` | Path relative to repo root for owner verification checklist (`"data/VERIFY_ME.md"`). |
| `curated_tips_json` | `string` | Optional path to curated tips/scams/etiquette JSON for `tip` places. |
| `curated_transport_json` | `string` | Optional path to owner-editable intercity transport corridors JSON (M5). |
| `curated_safety_json` | `string` | Optional path to curated emergency helplines, area cautions, and scam warnings JSON (M7). |
| `curated_media_json` | `string` | Optional path to verified Wikimedia Commons thumbnails & attributions JSON resolved from OSM `wikidata_id` tags. |
| `default_area` | `string` | Fallback zone label if a point is outside all defined zone radii. |
| `zones` | `list[ZoneConfig]` | List of `{name, lat, lon, radius_km, aliases, vibe_note}` used for neighborhood assignment. |

---

## 2. Unified `Place` Schema (`data/places.csv` & `backend/app/models/place.py`)

In CSV files, list-valued fields (`vibes`, `suitable_groups`, `diet_tags`, `estimated_fields`) are pipe-separated strings (e.g., `heritage|photography`) and booleans are `true` / `false`. Empty optional numeric or string fields are `""`.

### 2.1 Identity & Location

| Column | Type | Required | Source / Rule | Description |
|---|---|---|---|---|
| `place_id` | `string` | Yes | Deterministic | Globally unique slug: `<city>-<category>-<name_slug>-<osm_ref>`. |
| `city` | `string` | Yes | City config | City identifier matching `city_id` (e.g., `jaipur`). |
| `name` | `string` | Yes | OSM `name:en` / `name` | Primary display name. Records without a name are excluded. |
| `name_local` | `string` | No | OSM `name:hi` / `name` | Local script or alternate name if distinct from `name`. |
| `category` | `enum` | Yes | Mapped | One of: `stay`, `food`, `attraction`, `tip`. |
| `subcategory` | `string` | Yes | Mapped | Controlled subtype (e.g., `fort_palace`, `temple_spiritual`, `heritage_haveli`, `street_food`, `scam_warning`). |
| `lat` | `float` | Yes | OSM `lat` / `center.lat` | WGS84 latitude; must lie within city `bbox`. |
| `lon` | `float` | Yes | OSM `lon` / `center.lon` | WGS84 longitude; must lie within city `bbox`. |
| `area` | `string` | Yes | Zone matcher | Neighborhood/zone from city config (OSM `addr:suburb` match or nearest zone centroid). |
| `address` | `string` | No | OSM `addr:*` | Street/postcode assembled strictly from OSM address tags (`""` if unmapped). |

### 2.2 Personalization & Planning Attributes

| Column | Type | Required | Source / Rule | Description |
|---|---|---|---|---|
| `vibes` | `list[str]` | Yes | Derived from tags | Pipe-separated tags from `{heritage, spiritual, food, shopping, nature, nightlife, photography, hidden_gem, art_culture, wellness}`. |
| `suitable_groups` | `list[str]` | Yes | Derived from category | Pipe-separated tags from `{solo, couple, family, group, kids, seniors}`. |
| `stay_tier` | `string` | No | Derived for `stay` | One of `hostel`, `budget`, `mid`, `luxury`, `heritage_haveli`, or `""` for non-stays. |
| `diet_tags` | `list[str]` | No | Derived for `food` | Pipe-separated tags from `{veg, vegan, non_veg, jain_friendly, street_food, rajasthani, cafe, sweets}` or `""`. |
| `budget_tier` | `enum` | Yes | Derived / Estimate | One of `free`, `budget`, `mid`, `luxury`, `unknown`. |
| `price_min_inr` | `int?` | No | Estimate / Verified | Typical minimum cost in INR (per night for `stay`, per person for `food`, or `""` if unknown). |
| `price_max_inr` | `int?` | No | Estimate / Verified | Typical maximum cost in INR (`""` if unknown). |
| `entry_fee_inr` | `int?` | No | OSM `fee` / Verified | Entry fee in INR (`0` only when OSM explicitly marks `fee=no` or verified free; otherwise `""` until verified). |
| `price_is_estimate` | `bool` | Yes | Provenance flag | `true` whenever prices/fees are heuristic estimates or unverified; `false` only if verified or explicitly `fee=no` in OSM. |
| `opening_hours_osm` | `string` | No | OSM `opening_hours` | **Verbatim** OSM tag. Empty `""` if absent in OSM — never fabricated. |
| `typical_open_time` | `string` | No | Parsed or Estimate | `HH:MM` 24h planning start. Parsed from `opening_hours_osm` when valid, else category planning estimate (`""` for `tip`). |
| `typical_close_time` | `string` | No | Parsed or Estimate | `HH:MM` 24h planning end. |
| `hours_is_estimate` | `bool` | Yes | Provenance flag | `true` if `typical_open_time`/`typical_close_time` were not parsed from a verbatim OSM `opening_hours` tag. |
| `best_time_of_day` | `enum` | Yes | Category heuristic | One of `morning`, `afternoon`, `evening`, `night`, `any`. |
| `estimated_duration_min` | `int` | Yes | Planning estimate | Typical visit/meal duration in minutes (`0` for `stay` and `tip`). Marked in `estimated_fields`. |
| `mobility_access` | `enum` | Yes | OSM `wheelchair` / Rule | One of `easy`, `moderate_stairs`, `steep_climb`, `unknown`. |
| `crowd_level` | `enum` | Yes | Heuristic | One of `low`, `medium`, `high`, `unknown`. |
| `indoor_outdoor` | `enum` | Yes | Category heuristic | One of `indoor`, `outdoor`, `mixed` (used for rain re-planning in M7). |

### 2.3 Contact, Attribution & Provenance (Hard Data Rules)

| Column | Type | Required | Source / Rule | Description |
|---|---|---|---|---|
| `phone` | `string` | No | OSM `phone` / `contact:phone` | Verbatim phone from OSM (`""` if unmapped). |
| `website` | `string` | No | OSM `website` / `contact:website` | Verbatim URL from OSM (`""` if unmapped). |
| `wikidata_id` | `string` | No | OSM `wikidata` | Verbatim Wikidata Q-ID (`""` if unmapped). |
| `wikimedia_commons` | `string` | No | OSM `wikimedia_commons` | Verbatim Wikimedia Commons reference (`""` if unmapped). |
| `image_attribution` | `string` | No | Derived | Attribution note for Wikimedia Commons asset (`""` if none). Never hotlinks random URLs. |
| `osm_type` | `enum` | Yes | OSM metadata | One of `node`, `way`, `relation`, `curated`. |
| `osm_id` | `int?` | No | OSM metadata | Numeric OpenStreetMap ID (`""` when `curated`). |
| `osm_tags_summary` | `string` | Yes | OSM tags JSON | Compact JSON string of key observed OSM tags (`tourism`, `historic`, `amenity`, `shop`, `cuisine`, `stars`, `wheelchair`, `fee`, `wikipedia`). |
| `short_description` | `string` | Yes | Factual template | Concise factual summary built strictly from category, `area`, and observed OSM tags (no invented claims). |
| `estimated_fields` | `list[str]` | Yes | Provenance audit | Pipe-separated list of field names that are estimates rather than direct OSM facts. |
| `popularity_rank_score` | `int` | Yes | Deterministic `[0..100]` | OSM tag-richness score $S_{\text{rich}}$ used to prioritize `VERIFY_ME.md`. |
| `source` | `string` | Yes | Provenance | Origin string (e.g., `osm:overpass`, `curated:raahi`). |
| `verified` | `bool` | Yes | Provenance | `false` by default on all seeded records; set `true` only after human verification. |
| `last_verified_date` | `string` | No | Provenance | ISO date `YYYY-MM-DD`; **must be empty** when `verified == false` and valid date when `verified == true`. |
| `confidence` | `enum` | Yes | Computed from $S_{\text{rich}}$ | One of `high` ($S_{\text{rich}} \ge 45$), `medium` ($20 \le S_{\text{rich}} < 45$), `low` ($S_{\text{rich}} < 20$). |

---

## 3. Data Quality & Honesty Invariants

Enforced automatically by `scripts/validate_places.py` and `tests/test_places_schema.py`:
1. Zero duplicate `place_id` values.
2. Zero coordinates outside the configured city bounding box.
3. Zero `verified=true` records without `last_verified_date`, and zero `verified=false` records with a fake `last_verified_date`.
4. Zero empty `opening_hours_osm` values disguised with `hours_is_estimate=false`.
5. At least 150 validated places loaded for the primary city (`jaipur`), covering `stay`, `food`, and `attraction` categories.
