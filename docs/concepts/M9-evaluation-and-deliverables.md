# Milestone 9 — Evaluation Kit, SUS Math & Final Deliverables (Concept, Math & Design Decisions)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Explain how Raahi evaluates real traveler usability via task-based moderated testing and the System Usability Scale (SUS), and how the final project artifacts tie together for assessment.

---

## 1. Concept & Intuition

Software metrics (pytest passes, Lighthouse scores, build health) prove **engineering correctness**, but a travel companion must also pass **human usability**:
- Can a first-time traveler go from onboarding to an animated map and budget ledger without getting stuck?
- Do `"Why this"` explanations and `EST` badges actually inspire clarity rather than overwhelm?

Milestone 9 packages everything needed to evaluate **8–10 real users**, run a flawless **under-3-minute demo**, and hand in clean project report documentation.

---

## 2. System Usability Scale (SUS) Scoring Math (Step-by-Step)

Brooke's System Usability Scale asks 10 alternating positive/negative Likert statements scored $q_1, \dots, q_{10} \in \{1, 2, 3, 4, 5\}$ (`1 = Strongly Disagree`, `5 = Strongly Agree`):

1. **Odd items ($i \in \{1, 3, 5, 7, 9\}$ — positively worded):**
   $$c_i = q_i - 1 \quad \in [0, 4]$$
2. **Even items ($i \in \{2, 4, 6, 8, 10\}$ — negatively worded):**
   $$c_i = 5 - q_i \quad \in [0, 4]$$
3. **Participant SUS Score ($[0, 100]$ scale):**
   $$\text{SUS}_p = 2.5 \sum_{i=1}^{10} c_i$$
4. **Cohort Mean & Interpretation Across $N \in [8, 10]$ Users:**
   $$\overline{\text{SUS}} = \frac{1}{N} \sum_{p=1}^{N} \text{SUS}_p$$
   - $\ge 80.3$: Grade A (Excellent usability)
   - $68.0 – 80.2$: Grade B/C (Above-average / Good usability; `68` is global benchmark average)
   - $51.0 – 67.9$: Marginal / needs UX iteration
   - $< 51.0$: Poor usability

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Moderated 5-task script + SUS (`N = 8–10`)** | Unstructured survey or anonymous link | Direct observation catches navigation hiccups (e.g., forgetting to click Factor Breakdown or Scrubber) that raw Likert stars hide. | Requires ~10 minutes per volunteer session. |
| **Tight <3-min narrative demo script + pre-loaded Demo Mode fallback** | Ad-hoc live typing across all forms | Keeps examiner focus on personalization math, 60fps MapLibre route animation, budget variance, and live disruption repair cleanly within 3 minutes. | Follows one primary scenario (with alternative personas available on click). |
