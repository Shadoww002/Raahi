# Milestone 7 — Dynamic Re-Planning & Safety Panel (Concept, Logic & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain how Raahi deterministically adapts a validated multi-day itinerary when real-world disruptions hit (**closed monument**, **rain**, or **running late**) and how Jaipur emergency numbers, area cautions, and scam warnings are surfaced safely.

---

## 1. Concept & Intuition

Even a constraint-perfect itinerary meets surprises on the ground: an unexpected gate closure for VIP movement, an afternoon monsoon downpour on an open hilltop fort, or waking up 90 minutes behind schedule.

Rather than forcing the traveler back to a blank screen (or trusting an LLM to hallucinate replacements that break opening hours), Milestone 7 treats re-planning as a **constrained local-repair search**:
1. Keep the user's base stay, unaffected days, meal slots, diet rules, mobility bounds, and daily budget intact.
2. Repair **only** the impacted day using the unified `recommend_places()` scorer and `_simulate_day_schedule()` timeline simulator.
3. Run the full 10-rule `validate_plan()` gate on the repaired plan before returning or persisting it.

---

## 2. Step-by-Step Re-Planning Logic

Let the target day $d$ have ordered attraction stops $A_{\text{morning}}, A_{\text{afternoon}}$, meals $(L, D)$, stay anchor $S$, and pace start/end window $[t_{\text{start}}, t_{\text{end}}]$.

### Mode A: Place Unexpectedly Closed (`reason = "closed"`)
1. Locate the closed stop $p_{\text{closed}}$ in day $d$.
2. Build unused feasible replacements from SQLite places excluding all already-scheduled places trip-wide plus $p_{\text{closed}}$.
3. Rank replacements using `recommend_places(profile)` weighted by closeness to neighboring stops on day $d$.
4. Try inserting each candidate $p'$ in place of $p_{\text{closed}}$ and run `_simulate_day_schedule(...)` followed by `validate_plan(...)`.
5. Pick the highest-scoring feasible candidate. If no candidate fits opening hours/budget without breach, drop $p_{\text{closed}}$ cleanly so the rest of day $d$ remains valid.

### Mode B: Rainy Weather (`reason = "rain"`)
1. Inspect every `attraction` stop $s$ on day $d$ where `s.place.indoor_outdoor == "outdoor"`.
2. Partition candidate replacements into:
   - Tier 1 (strictly preferred): `indoor_outdoor == "indoor"` (museums, covered palaces, indoor craft galleries).
   - Tier 2 (fallback if no indoor fit remains): `indoor_outdoor == "mixed"`.
3. Iteratively swap each vulnerable outdoor stop with the best feasible Tier-1/Tier-2 replacement that satisfies `_simulate_day_schedule(...)` and `validate_plan(...)`. Keep already-sheltered stops and meal slots intact.

### Mode C: Running Late (`reason = "late"`, delay $\delta \in [15, 360]$ minutes)
1. Compute shifted start time:
   $$t'_{\text{start}} = t_{\text{start}} + \delta$$
2. Attempt `_simulate_day_schedule(..., day_start_override_min = t'_{\text{start}})`.
3. If tight closing times (`dep > close_m` or `dep > max_day_end`) or missed meal windows cause infeasibility:
   - Iteratively prune the **lowest-scoring attraction** (preferring attractions over meals so `LUNCH` and `DINNER` constraints stay satisfied) until `_simulate_day_schedule(..., day_start_override_min = t'_{\text{start}})` succeeds cleanly.
   - Move dropped stops into `day.alternatives` so the traveler sees exactly what was deferred.
4. Recompute `total_estimated_cost_inr`, `total_distance_km`, and validate via `validate_plan(...)`.

---

## 3. Curated Safety Knowledge Model

Following `AGENTS.md` strict data rules, helpline numbers, area cautions, and scam warnings live in an owner-editable curated file (`data/curated/jaipur_safety.json` referenced via `city_cfg.curated_safety_json`):
- **Emergency Numbers:** Explicitly tagged `verified: false`, `source: "curated:raahi"`, `confidence`, and `dial_tel` links for quick mobile access.
- **Area Cautions:** Tagged by Jaipur neighborhood zone (`area` matching `jaipur.json`), severity (`low | moderate | high`), and time-of-day context.
- **Scam Warnings:** Structured as *Watch Out For* + *How to Stay Safe*, covering commission gem detours, "fort closed" claims, unmetered auto pricing, and hilltop twilight transport.

---

## 4. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Reuse `_simulate_day_schedule()` + `validate_plan()` inside repair** | Ad-hoc time shifting in frontend JS | Guarantees repaired plans uphold every opening-hour, energy, diet, and budget invariant deterministically. | Heavy 3–4h late delays may gracefully trim an attraction to preserve closing windows. |
| **Zone-aligned `jaipur_safety.json` separate from code** | Hardcoded safety banner in React | Preserves city-agnostic architecture (adding Udaipur = adding its JSON manifest) and lets owner mark verified helplines easily. | Curated cautions stay static until updated or marked verified by the owner. |
