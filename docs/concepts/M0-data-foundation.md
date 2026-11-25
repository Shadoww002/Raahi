# Milestone 0 — Data Foundation (Concept, Logic & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain the data foundation of Raahi in plain language with every formula and rule shown step by step so anyone can inspect, verify, and defend it in a viva.

---

## 1. Concept & Intuition

A travel planner is only as trustworthy as its underlying place data. If an itinerary tells a visitor to visit a fort at 21:00 when it closes at 17:30, or estimates ₹200 for a heritage hotel that costs ₹12,000, the entire product fails — no matter how fancy the UI or AI looks.

At the same time, we do not have paid commercial APIs (like Google Places or TripAdvisor), and scraping proprietary sites violates terms of service and produces brittle, unattributable facts.

Raahi solves this with a **three-layer truth architecture**:

1. **Observed open-map facts (OpenStreetMap via Overpass API):**
   Coordinates (`lat`, `lon`), official names, OSM category tags (`tourism`, `historic`, `amenity`, `shop`), and any verbatim `opening_hours`, `phone`, `website`, `wikidata`, or `wikimedia_commons` tags actually mapped by contributors.
2. **Explicitly marked estimates (never disguised as facts):**
   Where OpenStreetMap does not record a field needed for planning (for example, typical visit duration in minutes or a rough budget bracket), our cleaning script may compute a category-based planning default — **only** if it sets boolean flags (`hours_is_estimate`, `price_is_estimate`) and records the field name inside `estimated_fields`.
3. **Human ground-truth verification (`VERIFY_ME.md`):**
   Every seeded place starts with `verified = false`. The pipeline generates a prioritized checklist (`data/VERIFY_ME.md`) of the ~60 most important places so the project owner can manually verify opening hours, entry fees, and price ranges before demos.

### One Unified Model, City-Agnostic Design

Instead of separate tables and separate recommenders for hotels, restaurants, sights, and travel tips, Raahi models everything as one unified `Place` record with `category ∈ {stay, food, attraction, tip}`.

Furthermore, no Python module hardcodes Jaipur's name, bounding box, or neighborhoods. Every city lives in `data/cities/<city_id>.json`. Adding Udaipur or Jodhpur later only requires adding a new city config JSON and data CSV — zero Python code changes.

---

## 2. Step-by-Step Logic & Mathematics

### Step 1: Overpass Bounding-Box Query & Geometric Centroids

OpenStreetMap stores geographic features in three types:
- **Node:** A single point with `(lat, lon)`.
- **Way:** An ordered list of nodes forming a street or building footprint (polygon).
- **Relation:** A complex multi-polygon (such as a large fort complex like Amer Fort or City Palace).

Because `way` and `relation` objects do not carry a single `lat`/`lon` at top level, our Overpass QL query uses:
```
out center tags;
```
For every `way` and `relation`, Overpass computes the bounding-box centroid `(center.lat, center.lon)` on the server and returns all `tags`.

Every query is constrained to the city's geographic bounding box loaded from `data/cities/<city>.json`:
$$\text{Jaipur BBox} = [\phi_{\min}=26.75,\ \lambda_{\min}=75.68,\ \phi_{\max}=27.05,\ \lambda_{\max}=75.95]$$
covering Amer & Nahargarh in the north to Sanganer in the south, and Vaishali/Bani Park in the west to Galtaji/Sisodia in the east.

---

### Step 2: Deterministic OSM Tag -> Raahi Category Mapping

Each raw OSM element has a dictionary of `tags`. We apply a strict ordered rule table (first match wins) so every element maps deterministically:

1. **Stay (`category = "stay"`):**
   - `tourism = hostel` -> `subcategory = "hostel"`, `stay_tier = "hostel"`
   - `tourism = guest_house` or `homestay` -> `subcategory = "guesthouse"`, `stay_tier = "budget"` (unless `heritage` in name -> `"heritage_haveli"`)
   - `tourism = hotel` or `resort` or `motel`:
     - If `"haveli"` or `"palace"` or `"heritage"` in lowercase name -> `stay_tier = "heritage_haveli"`
     - Else if OSM `stars` >= 4 -> `stay_tier = "luxury"`
     - Else if OSM `stars` == 3 -> `stay_tier = "mid"`
     - Else -> `stay_tier = "budget"` (or `"mid"` if `resort`)
2. **Attraction (`category = "attraction"`):**
   - `historic ∈ {fort, castle, palace, monument, memorial, archaeological_site, ruins, heritage, stepwell}` -> `fort_palace` or `monument`
   - `tourism ∈ {attraction, museum, viewpoint, gallery, zoo, theme_park}` -> `museum`, `viewpoint`, `landmark`, etc.
   - `amenity = place_of_worship` (filtered to notable ones: has `wikidata`/`wikipedia`, or `tourism`, or `historic`, or famous temple/mosque keyword so small roadside shrines do not drown the dataset) -> `temple_spiritual`
   - `leisure ∈ {park, garden}` or `natural = peak` (when named & notable) -> `park_garden`
   - `shop ∈ {bazaar, market, handicraft, jewelry, textiles}` or `amenity = marketplace` (named & notable) -> `bazaar_shopping`
3. **Food (`category = "food"`):**
   - `amenity = restaurant` -> `casual_dining` (or `fine_dining` if fine-dining/rooftop/palace dining indicators)
   - `amenity = cafe` -> `cafe`
   - `amenity ∈ {fast_food, street_food, food_court, ice_cream}` -> `street_food`
   - `shop ∈ {bakery, confectionery, pastry}` (popular sweet/lassi/mithai spots) -> `sweets_snacks`
4. **Tip (`category = "tip"`):**
   - Loaded from curated city tip data (etiquette, common scams, safety advisories, festival closures) with `source = "curated:raahi"` and explicit `confidence`.

Any unnamed element (missing both `name` and `name:en`) is dropped because travelers cannot navigate to unnamed pins.

---

### Step 3: Haversine Distance & Duplicate Merging

In OpenStreetMap, famous Jaipur sites frequently appear **twice**: once as a `node` pin and once as a `way` or `relation` building outline (e.g., *Hawa Mahal*). Keeping both would create duplicate stops on an itinerary!

We compute the **great-circle distance** $d$ between two coordinates $(\phi_1, \lambda_1)$ and $(\phi_2, \lambda_2)$ in radians using the Haversine formula:

1. Convert degrees to radians:
   $$\phi_i = \text{lat}_i \times \frac{\pi}{180}, \qquad \lambda_i = \text{lon}_i \times \frac{\pi}{180}$$
2. Compute coordinate differences:
   $$\Delta\phi = \phi_2 - \phi_1, \qquad \Delta\lambda = \lambda_2 - \lambda_1$$
3. Compute half-chord length squared $a$:
   $$a = \sin^2\!\left(\frac{\Delta\phi}{2}\right) + \cos(\phi_1)\cos(\phi_2)\sin^2\!\left(\frac{\Delta\lambda}{2}\right)$$
4. Compute angular distance $c$ and physical distance $d$ using Earth's mean radius $R = 6{,}371{,}000\text{ m}$:
   $$c = 2 \cdot \operatorname{atan2}\!\left(\sqrt{a},\ \sqrt{1 - a}\right)$$
   $$d = R \cdot c$$

We also compute normalized name similarity using token Jaccard overlap after lowercasing and stripping punctuation:
$$J(A, B) = \frac{|T(A) \cap T(B)|}{|T(A) \cup T(B)|}$$
where $T(\cdot)$ is the set of alphanumeric words (with common stop-suffixes like `"jaipur"` removed).

**Merge Rule:** Two places $p_1, p_2$ with the same `category` are duplicates if:
- Exact normalized name match AND $d \le 500\text{ m}$ (covers large fort/palace compounds), **OR**
- $J(A, B) \ge 0.80$ AND $d \le 150\text{ m}$, **OR**
- Overlap coefficient $\frac{|T(A) \cap T(B)|}{\min(|T(A)|, |T(B)|)} \ge 0.99$ with $\ge 2$ shared words AND $d \le 60\text{ m}$ (e.g., *Albert Hall* + *Albert Hall Museum*).

When merging, we keep the candidate with the higher OSM tag richness score $S_{\text{rich}}$, and copy any missing tags (such as `opening_hours`, `phone`, `website`, `wikidata_id`, `wikimedia_commons`) from the secondary duplicate so zero data is lost.

---

### Step 4: Zone / Neighborhood Assignment

To support "distance to key places" and "area vibe", every place needs a neighborhood `area`.
OSM `addr:suburb` is often empty in India. Therefore:

1. If OSM provides `addr:suburb` or `addr:neighbourhood` matching a known zone alias in `data/cities/<city>.json`, use that canonical zone.
2. Otherwise, compute the Haversine distance $d(p, z_k)$ from the place to each configured zone anchor $z_k = (\text{lat}_k, \text{lon}_k, r_k)$ in `data/cities/<city>.json`.
3. Pick the zone minimizing $d(p, z_k)$, provided $d(p, z_k) \le r_k$; if outside all zone radii, assign `"Greater Jaipur"` (or the city config's `default_area`).

---

### Step 5: Tag Richness Score, Confidence Bucket & `VERIFY_ME.md` Ranking

We compute a transparent, deterministic richness score $S_{\text{rich}} \in [0, 100]$ strictly from observable OSM metadata (never random numbers):

$$
S_{\text{rich}} = \min\!\left(100,\ w_{\text{wiki}} + w_{\text{whc}} + w_{\text{hours}} + w_{\text{web}} + w_{\text{phone}} + w_{\text{media}} + w_{\text{addr}} + w_{\text{meta}} + w_{\text{cat}}\right)
$$

Where every term is exact:
- $w_{\text{wiki}} = 25$ if `wikidata` or `wikipedia` tag is present, else $0$
- $w_{\text{whc}} = 15$ if UNESCO World Heritage tags (`heritage:operator=whc` or `ref:whc`) are present, else $0$
- $w_{\text{hours}} = 15$ if `opening_hours` tag is present, else $0$
- $w_{\text{web}} = 10$ if `website`, `contact:website`, `url`, or `heritage:website` is present, else $0$
- $w_{\text{phone}} = 10$ if `phone` or `contact:phone` is present, else $0$
- $w_{\text{media}} = 10$ if `wikimedia_commons` (or Wikimedia `image`) is present, else $0$
- $w_{\text{addr}} = 10$ if `addr:street` or `addr:full` is present, else $0$
- $w_{\text{meta}} = \min(10,\ 5 \times k)$ where $k$ is the count of present secondary tags from `{name:en, cuisine, fee, wheelchair, stars}`
- $w_{\text{cat}} = 15$ if the place is a primary civic/heritage category (`fort_palace`, `monument`, `museum`, `heritage_haveli`, `landmark`), $5$ if `temple_spiritual` / `viewpoint` / `bazaar_shopping` / `stepwell` / `heritage_site`, else $0$. Total capped at $100$.

From $S_{\text{rich}}$, we assign **data confidence** (which measures completeness of OSM metadata, independent of manual verification):
- `high`: $S_{\text{rich}} \ge 45$
- `medium`: $20 \le S_{\text{rich}} < 45$
- `low`: $S_{\text{rich}} < 20$

To build `data/VERIFY_ME.md` with the **~60 highest-ranked places** across categories (so the owner verifies attractions, stays, AND food spots rather than 60 attractions only):
- Select top **30** `attraction` places by $(S_{\text{rich}}, \text{name})$
- Select top **15** `food` places by $(S_{\text{rich}}, \text{name})$
- Select top **15** `stay` places by $(S_{\text{rich}}, \text{name})$
- Total = **60** places in a clean Markdown checklist table showing every field needing confirmation (`opening_hours`, `price_min_inr`/`price_max_inr`, `entry_fee_inr`).

---

### Step 6: Automated Validation Gates

`scripts/validate_places.py` runs as an automated gate before Milestone 0 passes:
1. All rows parse cleanly into the Pydantic `Place` schema without type errors.
2. Every `place_id` is unique and non-empty.
3. All `(lat, lon)` fall strictly inside the city bounding box from `data/cities/<city>.json`.
4. Every record carries `source`, `verified` (bool), `last_verified_date`, and `confidence ∈ {high, medium, low}`.
5. Logical consistency: if `verified == False`, `last_verified_date` must be empty; if `verified == True`, `last_verified_date` must be a valid `YYYY-MM-DD` date.
6. If any estimated planning field (`price_min_inr`, `price_max_inr`, `typical_open_time`, `typical_close_time`, `estimated_duration_min`) is populated when raw OSM lacked it, the corresponding flag (`price_is_estimate`, `hours_is_estimate`) and `estimated_fields` list must explicitly say so.
7. Dataset volume gate: $\ge 150$ total valid places loaded, with minimum coverage in each core category (`stay`, `food`, `attraction`).

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Master data in `data/places.csv` + `data/cities/<city>.json`** | Seed straight into SQLite `.db` binary | CSV & JSON are human-readable, editable in spreadsheet tools, easy to diff in Git, and easy to inspect in a viva. SQLite will import from CSV in M1. | Slightly slower bulk lookup than indexed SQL (negligible for ~200–1,000 rows). |
| **Save raw Overpass JSON snapshot (`data/raw/jaipur_overpass.json`)** | Call Overpass API live on every clean/test run | Overpass public endpoints have rate limits and occasional timeouts; a cached raw snapshot makes cleaning & CI tests deterministic and offline-safe while keeping `seed_overpass.py` runnable anytime to refresh. | Snapshot reflects map state on the pull date (`last_synced`), requiring re-seed to pick up newer OSM edits. |
| **Separate `opening_hours_osm` from `typical_open_time` + `hours_is_estimate`** | Leave hours blank everywhere or pretend typical hours are facts | Planner (M3) needs numeric time windows to check feasibility, while Data Rules forbid inventing facts. Separate columns + boolean flag satisfy both cleanly. | Planner must warn users when using estimated hours. |
| **Unified `Place` model (`stay \| food \| attraction \| tip`)** | Separate tables (`Hotel`, `Restaurant`, `Sight`) | Enforces one shared recommender and one card/detail pattern with zero duplicated scoring logic (`AGENTS.md` architecture rule). | A few fields (`stay_tier`, `diet_tags`, `entry_fee_inr`) are optional/empty for categories where they don't apply. |
| **City-agnostic city manifests (`data/cities/<city>.json`)** | Hardcode Jaipur bbox & neighborhoods in Python | Adding another Rajasthan city (e.g., Udaipur) later needs zero Python edits — just one new JSON config + seed run. | Slightly more initial scaffolding in M0. |
