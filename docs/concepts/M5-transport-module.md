# Milestone 5 — Transport to Jaipur Module (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain how Raahi ranks intercity travel modes to Jaipur across 6 transparent factors using owner-editable curated estimates and outbound deep links without paid live-booking APIs.

---

## 1. Concept & Intuition

Getting to Jaipur is the very first decision of any trip. A 2-day weekend traveler flying from Bengaluru needs a completely different recommendation than a family of four driving from Delhi or a solo student taking an overnight sleeper train from Ahmedabad.

Because free live flight/IRCTC pricing APIs do not exist without commercial keys or scraping, Raahi uses:
1. **Owner-editable curated corridor estimates** (`data/curated/jaipur_transport.json`), where every price range, door-to-door duration, safety score, and seasonal note carries explicit `source`, `verified`, and `confidence` tags.
2. **A transparent 6-factor weighted ranker** configured via `backend/app/config/transport_weights.json`:
   `budget_fit`, `comfort_score`, `duration_efficiency`, `season_weather_fit`, `safety_rating`, and `preference_match`.
3. **Outbound deep links** straight to official/public portals (`IRCTC`, `RSRTC`, `RedBus`, `Google Flights`, `OpenStreetMap Directions`) so users stay in control and verify live fares before booking.

---

## 2. Step-by-Step Ranking Math

Given an origin corridor $O$ (e.g. `delhi`, `mumbai`, `bengaluru`, `ahmedabad`, `udaipur`), a curated transport option $m$, a traveler profile $u$ (`group_size`, `duration_days`, `budget_tier`, `daily_budget_inr`, `has_seniors`, `has_kids`, `mobility`, `season`), and optional preferred mode $p_{\text{mode}} \in \{\text{any}, \text{train}, \text{flight}, \text{bus}, \text{car}\}$:

$$
S_{\text{transport}}(m, u) = 100 \sum_{k=1}^{6} w_k \cdot f_k(m, u)
$$

Default weights from `transport_weights.json` (summing to $1.00$):

| Factor $k$ | Config Key | Weight $w_k$ | What It Measures |
|---|---|---|---|
| $1$ | `budget_fit` | $0.25$ | Group transport spend vs traveler budget tier |
| $2$ | `comfort_score` | $0.20$ | Seating/cabin comfort adjusted for seniors, kids & accessibility |
| $3$ | `duration_efficiency` | $0.20$ | Door-to-door travel hours relative to fastest option & trip length |
| $4$ | `season_weather_fit` | $0.15$ | Winter fog, summer heat, and monsoon reliability |
| $5$ | `safety_rating` | $0.10$ | Curated safety rating (daytime rail/air vs overnight highway) |
| $6$ | `preference_match` | $0.10$ | Alignment with user's explicit preferred travel mode |

### Exact Factor Formulas ($f_k \in [0, 1]$)

#### 1. `budget_fit` ($w_1 = 0.25$)
First compute the **estimated one-way group cost** $C_{\text{group}}$ using budget quantile $q \in \{0.25\text{ (budget)},\ 0.50\text{ (mid)},\ 0.75\text{ (luxury)}\}$:
- For per-person tickets (`train`, `bus`, `flight`):
  $$C_{\text{group}} = G \cdot \left(c_{\min} + q (c_{\max} - c_{\min})\right)$$
- For per-vehicle modes (`car_highway`):
  $$C_{\text{group}} = \left\lceil \frac{G}{4} \right\rceil \cdot \left(c_{\min} + q (c_{\max} - c_{\min})\right)$$

Compare against the traveler's total trip budget benchmark $B_{\text{trip}} = \text{total\_budget\_inr}$ (or $\text{daily\_budget\_inr} \times \text{duration\_days}$), checking round-trip share $r = \frac{2 \cdot C_{\text{group}}}{\max(1000,\ B_{\text{trip}})}$:
- Base affordability score:
  $$s_{\text{aff}} = \operatorname{clamp}\!\left(1.15 - r,\ 0.05,\ 1.0\right)$$
- Tier alignment score $s_{\text{tier}}$ on $\{budget=1,\ mid=2,\ luxury=3\}$ with distance $d_T = |T(m) - T(u)|$:
  $1.0$ if $d_T = 0$, $0.60$ if $d_T = 1$, $0.15$ if $d_T = 2$.
- Combined:
  $$f_1 = 0.55 \cdot s_{\text{aff}} + 0.45 \cdot s_{\text{tier}}$$

#### 2. `comfort_score` ($w_2 = 0.20$)
Start from normalized curated comfort rating $c_0 = \text{comfort\_rating} / 5.0 \in [0.2, 1.0]$.
If `has_seniors`, `has_kids`, or `mobility == "accessible"`:
- Subtract $0.30$ if $m.\text{mode} = \text{bus}$ and $h_{\text{door}} > 8\text{ h}$ (long overnight highway ride).
- Subtract $0.25$ if $m.\text{sub\_mode} = \text{train\_budget}$ (unreserved/non-AC sleeper).
- Clamp to $[0.05, 1.0]$.

#### 3. `duration_efficiency` ($w_3 = 0.20$)
Let $h_{\text{door}}(m)$ be door-to-door hours (including airport security/check-in buffer for flights) and $h_{\min} = \min_{m' \in O} h_{\text{door}}(m')$ be the fastest option on corridor $O$:
- Relative speed factor:
  $$s_{\text{rel}} = \left(\frac{h_{\min}}{h_{\text{door}}(m)}\right)^{0.65}$$
- Trip-length burden penalty (discourages 30h+ trains on short 2–3 day trips):
  $$p_{\text{trip}} = 1.0 - \min\!\left(0.65,\ \frac{h_{\text{door}}(m)}{14.0 \cdot \text{duration\_days}}\right)$$
- Combined:
  $$f_3 = \max(0.05,\ s_{\text{rel}} \cdot p_{\text{trip}})$$

#### 4. `season_weather_fit` ($w_4 = 0.15$)
Direct lookup from curated `season_scores[profile.season]` (e.g., `winter`, `summer`, `monsoon`, `post_monsoon`, `any`), normalized in $[0, 1]$.

#### 5. `safety_rating` ($w_5 = 0.10$)
$$f_5 = \frac{\text{safety\_rating}}{5.0}$$
(If `group_type == "solo"` and `mode == "bus"` with overnight > 8h duration, subtract $0.10$ safety caution for late-night highway transfers.)

#### 6. `preference_match` ($w_6 = 0.10$)
- `1.0` if `preferred_mode == "any"` or `preferred_mode == m.mode`
- `0.25` otherwise.

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Curated JSON corridor tables + deep links** | Live flight/train scraping or paid RapidAPI/Amadeus keys | Zero paid keys, zero scraping fragility, deterministic offline testing, and 100% honest `EST` labeling (`AGENTS.md`). | Price ranges and durations are indicative estimates; traveler checks live fares on official linked portals. |
| **Door-to-door hours instead of flight air-time alone** | Compare 1h flight vs 4.5h train unfairly | Adding 2h check-in/security/airport transfer makes Delhi→Jaipur flight (~3.25h door-to-door) vs Vande Bharat train (~4.5h city-center to city-center) a realistic comparison. | Airport transfer variance depends on traveler's starting neighborhood. |
| **Per-vehicle vs per-person cost scaling** | Flat per-person pricing for every mode | Automatically models why solo travelers prefer trains/buses while groups of 4–5 get great per-head value from highway cabs. | Assumes up to 4 travelers per standard sedan/SUV. |
