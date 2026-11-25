# Milestone 2 — Transparent Weighted Recommender & Views (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain Raahi's single unified scoring engine, every weighted factor formula, explanation generation, and demo-mode trust handling step by step so anyone can verify and defend it in a viva.

---

## 1. Concept & Intuition

Travel apps often hide opaque "magic AI scores" or maintain four separate ranking scripts for hotels, restaurants, sights, and travel tips. That breaks consistency and makes recommendations impossible to explain.

Raahi uses **one unified `Place` model** (`stay | food | attraction | tip`) and **one transparent weighted recommender**:
1. **Weights live in config** ([`recommender_weights.json`](../../backend/app/config/recommender_weights.json)), not hardcoded inside Python functions.
2. **Every score breaks down into 7 normalized factors** $f_1, \dots, f_7 \in [0, 1]$, each multiplied by its configured weight $w_k$ (with $\sum_{k=1}^7 w_k = 1$).
3. **Every recommendation generates a `"why this"` explanation directly from its real top-contributing numbers** — never invented prose.
4. **Different UI tabs (Attractions, Stays, Food, Don't-Miss Tips) are simply filtered views over this same engine**, with optional spatial anchoring (e.g., *"Food near Amber Fort"*).

---

## 2. Step-by-Step Scoring Math

Given a traveler profile $u$ (`TripProfileInput`) and a candidate place $p$ (`Place`), plus an optional spatial anchor $(a_{\text{lat}}, a_{\text{lon}})$ (defaulting to the city center from `data/cities/<city>.json`):

### Total Score Formula

$$
S_{\text{base}}(p, u) = 100 \sum_{k=1}^{7} w_k \cdot f_k(p, u)
$$

Where the default weights in `recommender_weights.json` are:

| Factor $k$ | Config Key | Weight $w_k$ | Intuition |
|---|---|---|---|
| $1$ | `vibe_match` | $0.30$ | Does this place match what the traveler wants to feel/do? |
| $2$ | `budget_fit` | $0.20$ | Does the cost/stay tier fit their wallet? |
| $3$ | `group_and_mobility` | $0.15$ | Is it safe/suitable for their age mix, group, and stair comfort? |
| $4$ | `diet_and_style` | $0.10$ | Diet tags for food, exact stay tier for stays, pace/season fit for sights/tips |
| $5$ | `location_proximity` | $0.10$ | How close is it to the city core or selected stop? |
| $6$ | `prominence_richness` | $0.10$ | OpenStreetMap notability / metadata completeness ($S_{\text{rich}} / 100$) |
| $7$ | `data_trust` | $0.05$ | Confidence & verification signal |
| **Sum** | | **$1.00$** | Maximum base score = **$100.0$** |

If `demo_mode = true` and `p.verified == false`, we subtract a configurable penalty $\delta_{\text{demo}} = 12.0$ points (clamped at $0$) so human-verified places visibly rank ahead of unverified OpenStreetMap pins:
$$
S_{\text{final}}(p, u) = \max\!\left(0.0,\ S_{\text{base}}(p, u) - \mathbb{I}[\text{demo\_mode} \land \neg p.\text{verified}] \cdot \delta_{\text{demo}}\right)
$$

---

### Exact Factor Definitions ($f_k \in [0, 1]$)

#### Factor 1: `vibe_match` ($w_1 = 0.30$)
Let $V_u$ be the user's selected vibes and $V_p$ be the place's vibes, with $m = |V_u \cap V_p|$:
$$
f_1(p, u) =
\begin{cases}
0.50 & \text{if } m = 0 \land p.\text{category} = \text{stay} \land p.\text{stay\_tier} = u.\text{stay\_tier} \\
0.0 & \text{if } m = 0 \text{ otherwise} \\
0.5 + 0.5 \cdot \dfrac{m}{\min(|V_u|, \max(1, |V_p|))} & \text{if } m > 0
\end{cases}
$$
*Worked example:* If the traveler selected $\{\text{heritage}, \text{food}\}$ ($|V_u| = 2$) and Amber Fort has $\{\text{heritage}, \text{photography}\}$ ($|V_p| = 2$), then $m = 1$:
$$f_1 = 0.5 + 0.5 \cdot \frac{1}{\min(2, 2)} = 0.75 \implies \text{contribution} = 100 \times 0.30 \times 0.75 = 22.5\text{ pts.}$$
If a stop matches *both* heritage and food, $f_1 = 1.00 \implies 30.0\text{ pts.}$

#### Factor 2: `budget_fit` ($w_2 = 0.20$)
Map budget tiers onto an ordinal scale $T(\text{budget}) = 1,\ T(\text{mid}) = 2,\ T(\text{luxury}) = 3$:
- For **stays** with `stay_tier`:
  - Affordability guard: if `p.price_min_inr` $> 1.2 \times u.\text{daily\_budget\_inr}$ $\to f_2 = 0.0$ (stay exceeds total daily budget).
  - Map `hostel` $\to 1$, `budget` $\to 1.2$, `mid` $\to 2$, `heritage_haveli` $\to 2.5$, `luxury` $\to 3$:
  - Exact `stay_tier == u.stay_tier` $\to f_2 = 1.0$
  - Distance $d_T = |T_{\text{stay}}(p) - T_{\text{stay}}(u)|$: $f_2 = \max(0.05,\ 1.0 - 0.45 \cdot d_T)$
  - Special safety rule: a `luxury` hotel for a `budget` profile scores $0.05$; a `hostel` for a `luxury` profile scores $0.10$.
- For **attractions, food, and tips**:
  - If $p.\text{budget\_tier} = \text{free}$: $f_2 = 1.0$ for `budget`, $0.85$ for `mid`, $0.75$ for `luxury`.
  - If $p.\text{budget\_tier} = \text{unknown}$: $f_2 = 0.50$.
  - Otherwise, with $d_T = |T(p.\text{budget\_tier}) - T(u.\text{budget\_tier})|$:
    $$f_2 = \begin{cases} 1.00 & d_T = 0 \\ 0.55 & d_T = 1 \\ 0.10 & d_T = 2 \end{cases}$$

#### Factor 3: `group_and_mobility` ($w_3 = 0.15$)
Split evenly into group suitability $g$ and mobility comfort $a$:
$$
f_3(p, u) = 0.5 \cdot g(p, u) + 0.5 \cdot a(p, u)
$$
- **Group fit $g$:**
  - `1.0` if `u.group_type` $\in p.\text{suitable\_groups}$, else `0.20`.
  - Penalty guard: if `p.subcategory == "hostel"` and (`u.group_type == "family"` or `u.has_seniors` or `u.has_kids`), $g = 0.05$.
- **Mobility/age fit $a$:**
  - If `u.mobility == "accessible"` or `u.has_seniors` or `u.has_kids`:
    `easy` $\to 1.0$, `unknown` $\to 0.55$, `moderate_stairs` $\to 0.25$, `steep_climb` $\to 0.05$.
  - If `u.mobility == "moderate"`:
    `easy` $\to 1.0$, `moderate_stairs` $\to 0.80$, `unknown` $\to 0.70$, `steep_climb` $\to 0.50$.
  - If `u.mobility == "active"`:
    `steep_climb` $\to 1.0$, `moderate_stairs` $\to 1.0$, `easy` $\to 0.85$, `unknown` $\to 0.70$.

#### Factor 4: `diet_and_style` ($w_4 = 0.10$)
Category-appropriate fine preference check:
- **Food:** Check `u.diet` against `p.diet_tags` (e.g., `jain` matches `jain_friendly` $= 1.0$, `veg`/`sweets` $= 0.65$, meat $= 0.0$; `veg` matches `veg`/`jain_friendly`/`sweets`/`cafe` $= 1.0$, neutral $= 0.55$; `non_veg` favors `casual_dining`/`rajasthani`/`non_veg` $= 1.0$).
- **Stay:** Exact `p.stay_tier == u.stay_tier` $= 1.0$, adjacent $= 0.60$, mismatch $= 0.15$.
- **Attraction / Tip:**
  - `relaxed` pace prefers lower-crowd / $\le 90$ min stops ($0.90$ vs $0.65$); `packed` pace favors flagship landmarks (`popularity_rank_score >= 40` $\to 1.0$).
  - `summer` season favors indoor/morning/evening over midday outdoor ($0.95$ vs $0.50$).

#### Factor 5: `location_proximity` ($w_5 = 0.10$)
Using Haversine distance $d_{\text{km}}$ between $(p.\text{lat}, p.\text{lon})$ and anchor $(a_{\text{lat}}, a_{\text{lon}})$ with half-decay scale $d_0 = 5.0\text{ km}$:
$$
f_5(p, u) = \frac{1}{1 + (d_{\text{km}} / 5.0)^2}
$$
*Worked example:* At $d = 0\text{ km} \to 1.00$; at $d = 2.5\text{ km} \to \frac{1}{1 + 0.25} = 0.80$; at $d = 5.0\text{ km} \to 0.50$; at $d = 10.0\text{ km} \to 0.20$.

#### Factor 6: `prominence_richness` ($w_6 = 0.10$)
$$
f_6(p) = \frac{p.\text{popularity\_rank\_score}}{100}
$$
For curated `tip` items without OSM tags, `popularity_rank_score` reflects editorial importance ($65$–$90$).

#### Factor 7: `data_trust` ($w_7 = 0.05$)
$$
f_7(p) =
\begin{cases}
1.00 & \text{if } p.\text{verified} = \text{true} \\
0.75 & \text{if } p.\text{confidence} = \text{high} \\
0.50 & \text{if } p.\text{confidence} = \text{medium} \\
0.25 & \text{if } p.\text{confidence} = \text{low}
\end{cases}
$$

---

## 3. Explanation Phrasing ("Why This")

Every scored place carries `factors: list[ScoreFactorContribution]` sorted descending by `contribution`.
1. **Rule-based template fallback (always available, zero API key):**
   Picks the top 2–3 factors with positive contributions (plus distance in km when relevant) and formats a single grounded sentence citing the real point values (e.g., *"Matches your heritage & food vibes (+22.5 pts), fits your mid budget (+20.0 pts), and sits 1.2 km from the city anchor."*).
2. **Optional LLM phrasing (`RAAHI_LLM_API_KEY` set):**
   Passes only the place name, zone, and computed factor table to the LLM to polish into warm human language, while rejecting empty/invalid output and falling back automatically to the template explainer.

---

## 4. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **External JSON weights config** | Hardcoded scoring multipliers in Python | Satisfies `AGENTS.md`, enables tuning weights without touching code, and makes viva inspection trivial. | Requires keeping schema keys synchronized with `RecommenderWeights`. |
| **Linear weighted sum over 7 normalized factors** | Black-box ML / collaborative filtering | Needs zero training clicks, works cold-start for any user, and yields exact additive point attributions. | Cannot capture non-linear feature interactions unless explicitly modeled in factor rules. |
| **Curated `jaipur_tips.json` unified into `Place(category="tip")`** | Separate hardcoded React strings for scams/etiquette | Keeps `tip` items scorable by vibe, group, season, and zone inside the ONE recommender, while keeping owner-editable JSON provenance. | Tips start `verified=false` until owner confirms them. |
| **Additive demo-mode penalty ($\delta_{\text{demo}} = 12$)** | Hard-hiding unverified places | When `0/510` OSM places are verified initially, hard-hiding would show an empty screen; de-prioritizing + badging keeps the product usable while visibly rewarding verified records. | Demo mode relies on owner verifying top items in `VERIFY_ME.md` for full contrast. |
