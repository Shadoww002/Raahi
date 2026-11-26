# Milestone 6 — Pre-Trip Budget Estimate & Expense Tracker (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain how Raahi constructs a 5-category pre-trip budget baseline (`stay`, `food`, `transport`, `entry`, `buffer`) directly from a deterministic itinerary and compares live recorded spend against it (`planned vs actual`).

---

## 1. Concept & Intuition

Travelers rarely overspend because of one huge ticket — they overspend on small unbudgeted expenses (extra autos, cafés, bottleneck entry tickets, snacks) because their pre-trip estimate stayed disconnected from daily reality.

Milestone 6 connects the planner (`M3`), intercity transport ranker (`M5`), and real trip expenses into one live ledger:
1. **Bottom-Up Pre-Trip Baseline:** Instead of guessing a flat number, Raahi sums every day's stay, meal slots, monument entry fees, and local route leg costs directly from the saved `TripPlan`, optionally adds an `M5` intercity round-trip selection, and adds an explicit **contingency buffer** (default $10\%$).
2. **Unified 5-Category Model:** Pre-trip estimates and post-expense tracking share the exact same 5 buckets: `stay`, `food`, `transport`, `entry`, and `buffer`. Any unexpected or miscellaneous purchase (`water`, `sim card`, `emergency cab`) logs cleanly against `buffer`, keeping variance math transparent.
3. **Live Planned-vs-Actual Telemetry:** Every expense added or removed in SQLite immediately recomputes category utilization, signed variance, daily spend comparison, and plain-English alerts.

---

## 2. Step-by-Step Math

Given a saved `TripPlan` with $D$ days ($d = 1, \dots, D$), a configurable buffer rate $\beta \in [0, 0.30]$ (default $\beta = 0.10$ from `budget_config.json`), an optional intercity transport selection cost $T_{\text{intercity}} \ge 0$, and persisted expenses $E = \{e_1, \dots, e_n\}$:

### Step 1 — Pre-Trip Core Category Estimates
Sum directly across the scheduled itinerary days:

$$
P_{\text{stay}} = \sum_{d=1}^{D} \text{day}_d.\text{stay\_cost\_inr}
$$

$$
P_{\text{food}} = \sum_{d=1}^{D} \text{day}_d.\text{food\_cost\_inr}
$$

$$
P_{\text{entry}} = \sum_{d=1}^{D} \text{day}_d.\text{entry\_cost\_inr}
$$

$$
P_{\text{transport}} = \left(\sum_{d=1}^{D} \text{day}_d.\text{transport\_cost\_inr}\right) + T_{\text{intercity}}
$$

Core planned subtotal before reserve:

$$
P_{\text{core}} = P_{\text{stay}} + P_{\text{food}} + P_{\text{entry}} + P_{\text{transport}}
$$

### Step 2 — Contingency Buffer & Total Planned Budget
Compute the contingency buffer rounded to nearest INR:

$$
P_{\text{buffer}} = \operatorname{round}(\beta \cdot P_{\text{core}})
$$

$$
P_{\text{total}} = P_{\text{core}} + P_{\text{buffer}}
$$

Note: We also compare $P_{\text{total}}$ against the user's stated **Trip Budget Cap**:

$$
B_{\text{cap}} = \text{profile.total\_budget\_inr} \;\text{ or }\; (\text{profile.daily\_budget\_inr} \times D)
$$

Headroom: $H = B_{\text{cap}} - P_{\text{total}}$ (positive means the itinerary + buffer stays inside the traveler's cap).

### Step 3 — Actual Spend, Signed Variance & Utilization
For each category $c \in \{\text{stay}, \text{food}, \text{transport}, \text{entry}, \text{buffer}\}$:

$$
A_c = \sum_{\substack{e \in E \\ e.\text{category} = c}} e.\text{amount\_inr}
$$

Signed variance ($\Delta_c < 0$ means under budget; $\Delta_c > 0$ means overspent):

$$
\Delta_c = A_c - P_c
$$

Utilization percentage (guarding $P_c = 0$ cleanly):

$$
U_c = \begin{cases}
\dfrac{A_c}{P_c} \times 100 & \text{if } P_c > 0 \\
100.0 & \text{if } P_c = 0 \text{ and } A_c > 0 \\
0.0 & \text{if } P_c = 0 \text{ and } A_c = 0
\end{cases}
$$

### Step 4 — Status Classification Thresholds
Using configured warning threshold $\tau = 0.85$ ($85\%$):

$$
\text{status}(A_c, P_c) = \begin{cases}
\text{over\_budget} & \text{if } A_c > P_c \\
\text{near\_limit} & \text{else if } P_c > 0 \text{ and } \dfrac{A_c}{P_c} \ge \tau \\
\text{on\_track} & \text{otherwise}
\end{cases}
$$

The same rules apply to overall trip spend ($A_{\text{total}} = \sum_c A_c$ vs. $P_{\text{total}}$) and per-day tracking ($A_d$ vs. $P_d$, where day total excludes shared intercity transit and buffer).

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Buffer shares the 5th category slot (`buffer`) with miscellaneous expenses** | Separate `misc` category without a pre-trip budget | Ensures every planned rupee and every logged expense reconciles to `total_planned - total_actual = remaining` cleanly without unbudgeted orphan rows. | Travelers must log unexpected/non-core purchases under `Buffer / Misc`. |
| **Zero-dependency responsive SVG/CSS comparison bars** | Installing Recharts / Chart.js | Keeps bundle size small, preserves instant SSR hydration, and eliminates chart library version churn (`AGENTS.md` minimal deps). | Fewer built-in chart hover animations, offset by clear inline variance numbers and utilization badges. |
| **Optional M5 intercity attachment at query time** | Hard-baking intercity flights into daily `PlanDay` totals | Keeps `PlanDay` purely focused on in-city Jaipur spend while letting travelers include Delhi/Mumbai/Bengaluru round-trip transit in their total trip budget. | Selection is toggleable per view unless persisted inside profile preferences later. |
