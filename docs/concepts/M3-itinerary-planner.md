# Milestone 3 — Deterministic Constraint-Based Itinerary Planner (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain how Raahi turns ranked recommendations into a time-feasible, budget-respecting, reproducible day-by-day itinerary using greedy construction + local search + an independent constraint validator.

---

## 1. Concept & Intuition

Ranking places independently (Milestone 2) is not an itinerary. A naive top-5 list might schedule Amber Fort (north, closes 17:30) right after Patrika Gate (south, 22 km away) and put three heavy monuments back-to-back with no lunch break.

Raahi treats itinerary planning as a **Constrained Vehicle/Tourist Routing Problem with Time Windows (TD-VRPTW)** solved deterministically in two transparent stages:
1. **Greedy Construction:** Build each day chronologically from morning to night, anchoring Lunch around midday and Dinner in the evening, while checking opening hours, travel time, energy cap, mobility rules, and budget at every step.
2. **Local-Search Improvement:** Apply deterministic 2-opt intra-day swaps and cross-day swaps to cut unnecessary backtracking across Jaipur (e.g., grouping Amer/Jal Mahal north stops together and Walled City stops together) without breaking any constraint.
3. **Independent Plan Validator:** Verify every generated plan against 10 explicit hard invariants before returning it to the user.

Same input profile + same dataset = **byte-identical deterministic plan** every single run.

---

## 2. Step-by-Step Math & Logic

### Step 1: Travel Time & Distance Estimation (`routing.py`)

Given two coordinates $(p_1.\text{lat}, p_1.\text{lon})$ and $(p_2.\text{lat}, p_2.\text{lon})$:
1. Compute straight-line great-circle Haversine distance $d_{\text{hav}}$ in km.
2. Because city roads wind around walled lanes, lakes, and hills, multiply by road tortuosity factor $\rho = 1.35$:
   $$d_{\text{road}} = d_{\text{hav}} \times 1.35$$
3. Using Jaipur's conservative average urban speed $\bar{v} = 22.0\text{ km/h}$:
   $$\Delta t_{\text{est}} = \max\!\left(5,\ \left\lceil \frac{d_{\text{road}}}{22.0} \times 60 \right\rceil\right)\text{ minutes}$$
   (Always flagged `travel_is_estimate = true`, `travel_source = "haversine_estimate"`.)
4. **Optional OSRM Road Geometry Enrichment:** When `use_osrm = true`, Raahi queries the free OSRM public demo (`router.project-osrm.org/route/v1/driving/...`) to fetch real road distance, driving duration, and GeoJSON polyline coordinates for map animation (Milestone 4). If OSRM times out or fails, it falls back seamlessly to $\Delta t_{\text{est}}$.

---

### Step 2: Pace & Energy Limits (`planner_config.json`)

Every pace profile maps to explicit daily boundaries:

| Pace | Day Window | Max Attractions / Day | Max Active Min / Day | Buffer Between Stops |
|---|---|---|---|---|
| `relaxed` | `09:00` – `20:00` | $3$ | $420$ (7.0 h) | $20\text{ min}$ |
| `moderate` | `08:30` – `21:00` | $4$ | $520$ (8.7 h) | $15\text{ min}$ |
| `packed` | `08:00` – `21:45` | $5$ | $620$ (10.3 h) | $10\text{ min}$ |

*Note:* Active minutes include stop visit duration + meal duration + intra-day travel time. If `nightlife` is in the traveler's vibes, `day_end` extends to `22:15` to accommodate evening rooftops/lounges.

---

### Step 3: Time-Window & Opening-Hour Feasibility

Represent times as integer minutes since midnight (`09:00` $\to 540$, `17:30` $\to 1050$).
Suppose the traveler leaves previous stop $u$ at $t_{\text{dep}}(u)$ and travels $\Delta t(u, v)$ minutes (plus buffer $b$) to candidate stop $v$ with opening window $[O_v, C_v]$ and visit duration $D_v$:
1. Raw arrival time: $t_{\text{raw}} = t_{\text{dep}}(u) + \Delta t(u, v) + b$.
2. Effective arrival time (waiting if slightly early):
   $$t_{\text{arr}}(v) = \max(t_{\text{raw}},\ O_v)$$
3. Waiting time penalty check: if $O_v - t_{\text{raw}} > 35\text{ min}$, candidate $v$ is rejected for this slot so the traveler never waits over 35 minutes outside locked gates.
4. Departure time: $t_{\text{dep}}(v) = t_{\text{arr}}(v) + D_v$.
5. **Hard Opening-Hours Constraint:**
   $$t_{\text{dep}}(v) \le C_v \quad \text{and} \quad t_{\text{dep}}(v) \le \text{day\_end}$$

---

### Step 4: Group Daily Cost Accounting

To verify the daily budget constraint honestly for group size $G = \text{profile.group\_size}$, we map `profile.budget_tier` onto price-range quantile $q \in \{0.25\text{ (budget)},\ 0.50\text{ (mid)},\ 0.55\text{ (luxury)}\}$ so cost estimates reflect how each tier spends within `[price_min_inr, price_max_inr]`:
- **Stay nightly estimate:**
  - Let $p_{\text{unit}} = \text{price\_min} + q \cdot (\text{price\_max} - \text{price\_min})$.
  - If `stay_tier == "hostel"`: $G$ beds $\times p_{\text{unit}}$.
  - Otherwise: $\lceil G / 2 \rceil$ double-occupancy rooms $\times p_{\text{unit}}$.
- **Meal cost estimate:** $G \times p_{\text{unit}}$.
- **Attraction entry fee:** `entry_fee_inr` if known, $0$ if `budget_tier == "free"`, else conservative category estimate (`₹100` for monuments/museums/zoos, flagged `is_estimate=true`), multiplied by $G$.
- **Local transport estimate:** $\operatorname{round}(d_{\text{day\_km}} \times 20\text{ INR/km})$ per vehicle group.

Every day ensures:
$$\text{day\_cost}(d) \le \text{profile.daily\_budget\_inr} \times (1 + \tau)$$
with tolerance $\tau = 0.15$ (15% cushion, or hard-selecting free/street-food stops when budget is tight).

---

### Step 5: Two-Stage Optimization

#### Stage A — Greedy Construction
For each day $d = 1 \dots D$:
1. Initialize cursor at the chosen Base Stay at `day_start`.
2. **Morning attractions** (up to midday): score each unused feasible attraction $p$ with:
   $$U(p \mid \text{curr}, t) = S_{\text{M2}}(p) + 0.15 \cdot S_{\text{rich}}(p) - 0.35 \cdot \Delta t(\text{curr}, p) + 8.0 \cdot \mathbb{I}[\text{best\_time\_match}(p, t)] - 16.0 \cdot r_{\text{day}}(p) - 6.0 \cdot r_{\text{trip}}(p)$$
   where $r_{\text{day}}(p)$ and $r_{\text{trip}}(p)$ count same-subcategory repeats today and across the trip (preventing 5 temples in one day). Pick the highest $U$ (tie-breaking deterministically by `place_id`).
3. **Lunch slot** ($12:00 \le t_{\text{arr}} \le 14:45$): choose the highest-scoring unused `food` place compatible with `profile.diet`, balancing M2 food score and detour distance from the current stop:
   $$U_{\text{meal}}(m \mid \text{curr}) = S_{\text{M2}}(m) - 1.5 \cdot \Delta t(\text{curr}, m)$$
4. **Afternoon / Evening attractions:** continue adding feasible attractions up to `max_attractions_per_day` and `max_active_minutes`.
5. **Dinner slot** ($18:00 \le t_{\text{arr}} \le 21:15$): pick the best unused diet-compatible `food` place minimizing detour between the final attraction and Base Stay.

#### Stage B — Deterministic Local Search
1. **Within-day 2-opt swaps:** For each day $d$, test every pair $(i, j)$ of attraction stops in the day's attraction sequence (re-computing exact arrival/departure times, meal anchoring, and opening-hour validity). Accept a swap whenever the full day remains valid and total route distance decreases by $> 0.15\text{ km}$.
2. **Cross-day swaps:** For pairs of days $(d_1, d_2)$, test swapping an attraction $a \in d_1$ with $b \in d_2$. Accept whenever both days stay valid under all constraints and total trip distance decreases by $> 0.30\text{ km}$.

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Greedy + deterministic local search** | Exact integer linear programming (MILP) or random simulated annealing | Runs in `< 20 ms`, needs zero external solver dependencies, produces identical plans every run, and is simple to trace in a viva. | Not guaranteed mathematically global-optimal on 200+ nodes, though 2-opt removes major geographical zig-zags. |
| **Optimize with deterministic Haversine travel times; optional OSRM enrichment post-layout** | Call live OSRM distance matrix for $N^2$ pairs | OSRM demo limits matrix size/rate and can fluctuate or go offline; decoupling keeps the core optimizer 100% deterministic & offline-safe. | Travel-time estimates ($\pm 15\%$) may differ slightly from live Jaipur rush-hour traffic. |
| **Anchor Lunch/Dinner chronologically around stops** | Treat restaurants identically to attractions in one flat pool | Guarantees realistic meal cadence (no 10:00 AM lunch or 3 consecutive meals). | Slightly more state transitions inside the day-builder. |
| **Hard mobility & diet safety guards** | Soft score penalties only | Prevents a family with seniors from ever getting a steep hill climb or a Jain traveler getting a meat restaurant inside a generated itinerary. | Shrinks candidate pool slightly for strict profiles. |
