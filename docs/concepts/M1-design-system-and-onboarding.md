# Milestone 1 — Design System, App Shell & Onboarding Flow (Concept, Logic & Design Decisions)

> **Project:** Raahi — *"Padharo! Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain the architecture, deterministic NL profile parsing logic, validation guarantees, SQLite storage, and design-system decisions in plain language for viva defense.

---

## 1. Concept & Intuition

When travelers start planning a trip, forcing them to fill 12 dropdowns immediately feels cold and robotic. On the other hand, relying purely on a chat box leaves the traveler unsure what the system actually understood or how to tweak a single preference (like changing pace from `moderate` to `relaxed`).

Raahi uses a **Dual-Mode Hybrid Onboarding Flow**:
1. **Speak naturally first (optional):** The traveler types a plain sentence, such as *"3 days in Jaipur with parents, love forts and street food, relaxed pace, ₹18,000 total"*.
2. **Transparent structured control second:** Every parsed field populates clean interactive controls (day stepper, group chips, budget tier, vibe tags, pace, mobility, diet, stay tier). The traveler sees **exactly** what was detected vs defaulted, and can edit any field before saving.

### Role of the LLM vs Rule-Based Fallback

Per Raahi's architecture rules, an LLM (if configured via `RAAHI_LLM_API_KEY`) is **never** allowed to invent monument prices, opening hours, or free-form plans. In Milestone 1, its only job is **structured slot extraction**: translating natural-language prose into a strict Pydantic-validated `TripProfile` JSON object.

Because a minor project must work reliably offline, during demos without paid API credits, and in automated CI tests, Raahi implements a **complete deterministic rule-based parser** as a first-class fallback:
- If `RAAHI_LLM_API_KEY` is empty -> immediately run `parse_profile_rule_based`.
- If `RAAHI_LLM_API_KEY` is set -> request JSON from the model, validate it strictly against `TripProfileDraft`, and if the API times out, returns invalid JSON, or fails schema validation -> automatically fall back to `parse_profile_rule_based`.

---

## 2. Step-by-Step Logic & Math

### Step 1: Text Normalization

Given raw natural-language input $x$:
1. Lowercase and collapse repeated whitespace: $x' = \text{collapse\_spaces}(x.\text{lower}())$.
2. Normalize number words (`one` $\to 1$, `two` $\to 2$, ..., `ten` $\to 10$, `couple of` $\to 2$) only when adjacent to duration or group nouns (`days`, `nights`, `people`, `friends`, `adults`).
3. Normalize shorthand Indian/currency amounts:
   - Strip commas inside numbers (`15,000` $\to$ `15000`).
   - Expand `lakh`/`lac` suffix (`1.2 lakh` $\to 1.2 \times 100{,}000 = 120000$).
   - Expand `k` suffix (`15k` $\to 15 \times 1000 = 15000$, `2.5k` $\to 2500$).

---

### Step 2: Deterministic Slot Extraction Rules

Each field of `TripProfile` is extracted independently in a transparent order:

#### A. Trip Duration (`duration_days`, bounds $[1, 14]$, default $3$)
1. Match explicit day count: `(\d+)\s*(?:days?|d\b)` $\to d$.
2. Else match night count: `(\d+)\s*nights?` $\to n + 1$ (since a $n$-night trip typically spans $n+1$ daytime calendar days).
3. Else match phrase `"weekend"` / `"short trip"` $\to 2$ days; `"week"` / `"one week"` $\to 7$ days.
4. Clamp to $[1, 14]$. If no pattern matched, record `"duration_days"` in `defaulted_fields`.

#### B. Group Type, Size & Age Mix (`group_type`, `group_size`, `has_seniors`, `has_kids`)
Checked in specificity order:
1. If `solo` / `alone` / `by myself` / `backpacker`: `group_type = "solo"`, `group_size = 1`.
2. Else if `parents` / `mom` / `dad` / `elderly` / `senior` / `grandparents` / `family` / `kids` / `children`:
   - `group_type = "family"`
   - `has_seniors = True` if `parents|elderly|senior|grandparent|old` present
   - `has_kids = True` if `kids|child|children|toddler` present
   - `group_size`: explicit `(\d+)\s*(?:people|members|persons|adults)` if present, else `4` if both kids/parents or `family`, else `3`.
3. Else if `couple` / `honeymoon` / `wife` / `husband` / `partner` / `girlfriend` / `boyfriend`:
   - `group_type = "couple"`, `group_size = 2`.
4. Else if `friends` / `group` / `squad` / `gang` / `colleagues`:
   - `group_type = "group"`, `group_size` from explicit count or `4`.
5. Else check standalone `(\d+)\s*(?:people|travelers|travellers|persons|pax)`: if $1 \to$ `solo`, $2 \to$ `couple`, $\ge 3 \to$ `group`.

#### C. Budget Parsing & Daily Normalization (`budget_tier`, `total_budget_inr`, `daily_budget_inr`)
Suppose an explicit INR amount $A$ appears (`(?:rs\.?|inr|₹)\s*(\d+)` or `(\d+)\s*(?:rs|inr|rupees)` or `under\s*(\d+)` or `budget\s*(?:of|around|is)?\s*(\d+)`):
1. Check if the amount is per-day (`per day`, `/day`, `daily`, `a day`) or total trip budget (`total`, `overall`, or unqualified):
   - If per-day: $\text{daily\_budget\_inr} = A$, and $\text{total\_budget\_inr} = A \times \text{duration\_days}$.
   - If total: $\text{total\_budget\_inr} = A$, and $\text{daily\_budget\_inr} = \operatorname{round}(A / \text{duration\_days})$.
2. Compute per-person-per-day spending power $B_{\text{ppd}}$:
   $$B_{\text{ppd}} = \frac{\text{daily\_budget\_inr}}{\max(1,\ \text{group\_size})}$$
   (Note: if the user wrote `"per person"`, do not divide by `group_size` again.)
3. Map $B_{\text{ppd}}$ to `budget_tier`:
   - `budget` if $B_{\text{ppd}} < 2{,}500$
   - `mid` if $2{,}500 \le B_{\text{ppd}} < 6{,}000$
   - `luxury` if $B_{\text{ppd}} \ge 6{,}000$
4. If no numeric amount is present, match keywords in specificity order (`luxury` before `mid`/`comfortable` before standalone `budget`, so `"mid budget"` maps cleanly to `mid`), and assign default representative `daily_budget_inr` ($1{,}500 \times \text{group\_size}$ for budget, $3{,}500 \times \text{group\_size}$ for mid, $9{,}000 \times \text{group\_size}$ for luxury).

#### D. Vibes Multi-Label Matching (`vibes`)
Scan normalized text against controlled synonym buckets:
- `heritage`: `heritage, fort, forts, palace, palaces, monument, monuments, history, historical, architecture, haveli, museum, royal`
- `spiritual`: `spiritual, temple, temples, mandir, religious, darshan, peaceful, pilgrim, gurudwara, mosque`
- `food`: `food, street food, eat, dining, cuisine, kachori, lassi, thali, cafe, cafes, coffee, mithai, sweets, foodie`
- `shopping`: `shop, shopping, bazaar, bazar, market, markets, handicrafts, textile, jewelry, jewellery, souvenirs, block print`
- `nature`: `nature, park, garden, gardens, hill, hills, lake, sunrise, sunset, trek, view, viewpoint, wildlife, zoo`
- `nightlife`: `nightlife, bar, bars, pub, pubs, club, rooftop, party, evening drinks, cocktails`
- `photography`: `photo, photography, photos, instagram, aesthetic, sunrise view, scenic`
- `art_culture`: `art, culture, cultural, gallery, museum, craft, folk, dance, music, puppet`

If zero keywords match, default to `["heritage", "food"]` and list `"vibes"` in `defaulted_fields`.

#### E. Pace, Mobility, Diet, Stay Tier, Season
- **Pace:**
  - `relaxed`: `relaxed, slow, chill, easy, leisure, unhurried, take it easy` OR (`has_seniors == True` and no `packed` keyword)
  - `packed`: `packed, fast, hectic, cover everything, maximize, tight schedule, whirlwind`
  - Default: `moderate`
- **Mobility:**
  - `accessible`: `wheelchair, accessible, no stairs, knee pain, limited walking, elderly, seniors, mobility`
  - `active`: `hike, hiking, trek, steep, climb, walking tour, lots of walking`
  - Default: `moderate`
- **Diet:**
  - Priority: `jain` > `vegan` > `veg` (`pure veg, vegetarian, veg only`) > `non_veg` (`non-veg, non veg, meat, chicken, mutton, laal maas`) > `any`.
- **Stay Tier:**
  - Explicit match (`hostel`, `heritage_haveli` from `haveli|heritage hotel|palace stay`, `luxury`, `budget`, `mid`), else derived directly from `budget_tier` (`budget -> budget`, `mid -> mid`, `luxury -> luxury`, or `hostel` if `solo` + `budget`).
- **Season:**
  - `winter` (`dec, jan, feb, winter, cold`), `summer` (`apr, may, jun, summer, hot`), `monsoon` (`jul, aug, sep, monsoon, rain`), `post_monsoon` (`oct, nov, mar, diwali, spring, autumn`), else `any`.

---

### Step 3: Parse Confidence & Provenance

We track $6$ primary preference dimensions:
$$\mathcal{D} = \{\text{duration\_days},\ \text{group\_type},\ \text{budget},\ \text{vibes},\ \text{pace},\ \text{diet\_or\_stay\_or\_mobility}\}$$
Let $m \in \{0, \dots, 6\}$ be the number of dimensions explicitly matched from the user's text (where the 6th dimension counts as matched if any of `diet`, `stay_tier`, `mobility`, or `season` was explicitly detected). Then:
$$C_{\text{parse}} = \operatorname{round}\!\left(\frac{m}{6},\ 2\right)$$
Every response returns:
- `matched_fields`: exact list of dimensions detected from the text
- `defaulted_fields`: dimensions filled with safe defaults
- `parser_mode`: `"llm"` or `"rule_based"`

---

## 3. SQLite Persistence Design

We persist saved traveler profiles in SQLite (`data/raahi.db` by default) via SQLAlchemy 2.0 ORM:
- `trip_profiles`: stores queryable metadata columns (`id`, `city_id`, `traveler_name`, `duration_days`, `group_type`, `budget_tier`, `parser_mode`, `created_at`, `updated_at`) alongside the full validated JSON payload (`profile_json`) and optional `source_text`.
- `places`: synced idempotently at backend startup from `data/places.csv` (the single source of truth from Milestone 0) so API routes can query verified/estimated place metadata cleanly from SQLite in M1–M8 without re-parsing CSV on every HTTP request.

---

## 4. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Dual NL box + interactive form** | Chat-only wizard or form-only | NL box delights on first demo ("30-second wow"), while the live form guarantees user control (`AGENTS.md`) and prevents silent parser mistakes. | Slightly denser initial screen; solved cleanly via two-step visual hierarchy. |
| **Rule-based parser first-class, LLM optional** | Require OpenAI/Gemini key to run | Zero-cost, deterministic, works offline in viva, and passes 10+ automated test inputs with zero flakiness. | Rule-based parser relies on synonym dictionaries; exotic phrasing defaults cleanly and invites user edit. |
| **Warm Jaipur Sandstone/Terracotta/Indigo palette + CSS tokens** | Generic blue/gray SaaS template | Gives Raahi unmistakable local hospitality ("Padharo!") and lets light/dark mode switch via a single root class. | Requires careful WCAG contrast verification on terracotta/gold accents. |
| **Sync `data/places.csv` into SQLite on startup** | Keep CSV-only in memory or duplicate data manually | Satisfies FastAPI + SQLite stack cleanly while keeping `data/places.csv` as the single human-editable truth for `VERIFY_ME.md`. | Adds ~20ms startup sync check for 510 rows (negligible). |
