# Raahi Usability Test Kit & SUS Questionnaire (8–10 Participants)

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose:** Structured 10-minute moderated usability evaluation protocol for **8–10 test participants** (college peers, faculty evaluators, and casual travelers) with **System Usability Scale (SUS)** scoring.

---

## 1. Study Setup & Facilitator Guidelines

- **Sample size:** **8–10 participants** (mix of Android mobile users and laptop users, ideally spanning both solo/student and family scenarios across Jaipur/Udaipur/Jodhpur).
- **Environment:** Pre-start Raahi (`python scripts/manage.py start`), clear browser `localStorage`, and reset to `http://localhost:3000`.
- **Golden rules for the facilitator:**
  1. Ask the participant to **"think aloud"** (*"Tell me what you expect when looking at this button"*).
  2. Never point at the right button or explain why a ranking happened unless the participant is completely blocked after 90 seconds.
  3. Record raw completion (`Pass` / `Pass with Help` / `Fail`), duration (`seconds`), and exact hesitation points.

### 1-Minute Participant Briefing Script
> *"Hi! Today you're testing **Raahi**, a prototype Jaipur trip companion. We are testing the app, not you — anything confusing is something we want to fix. Please explore naturally on your phone/browser and say out loud whatever crosses your mind. I'll give you 5 quick real-world scenarios."*

---

## 2. Five Moderated Core Tasks (~8 Minutes Total)

| Task # | Prompt Given to Participant | Expected Completion Criterion | Max Target Time |
|---|---|---|---|
| **T1 — Profile Setup** | *"Imagine you're planning a 3-day Jaipur trip with your parents — you love heritage forts, vegetarian food, and want a relaxed mid-budget pace. Set up and save your trip."* | Uses natural-language box OR structured controls on `/` and saves profile cleanly (`Trip profile saved!`). | ≤ 90 s |
| **T2 — Getting to Jaipur** | *"You're starting from **Delhi NCR**. Compare your travel options to reach Jaipur, find out **why** the #1 choice won, and locate where you'd book a ticket."* | Opens `/transport`, picks Delhi NCR, expands the 6-factor breakdown (or reads `"Why this"`), and spots official IRCTC/Flights/RSRTC deep link. | ≤ 60 s |
| **T3 — Adapt Itinerary & Safety** | *"Check your Day 1 plan. Suppose heavy **rain** starts right now — adapt Day 1 indoors, and also find the police/tourist emergency helpline numbers."* | Opens `/plan`, triggers **Switch to Rain-Safe** (`DayReplanPanel`), sees confirmation banner (`Constraints Verified`), and visits `/safety` (`112`/`100`/`1363`). | ≤ 90 s |
| **T4 — HERO Animated Route Map** | *"Visualize how Day 1 moves across Jaipur. Play the route animation and find a popular veg food stop along the way."* | Opens `/map`, clicks **Play Route**, observes stop progression and **Food Along This Route** cards (bonus: switches to Day 2). | ≤ 60 s |
| **T5 — Live Expense Tracking** | *"You just spent **₹450** on pyaz kachori and lassi on Day 1. Log it and check whether food is still inside budget."* | Opens `/budget`, logs ₹450 under **Food**, sees **Actual Spent** and the **Food & Chai** comparison bar update immediately. | ≤ 60 s |

---

## 3. Facilitator Observation Log Sheet (Print / Spreadsheet Copy)

| Participant ID | Device (`Mobile` / `Desktop`) | T1 (s / Result) | T2 (s / Result) | T3 (s / Result) | T4 (s / Result) | T5 (s / Result) | SUS Score (0–100) | Top Friction / Quote |
|---|---|---|---|---|---|---|---|---|
| `P01` | | | | | | | | |
| `P02` | | | | | | | | |
| `P03` | | | | | | | | |
| `P04` | | | | | | | | |
| `P05` | | | | | | | | |
| `P06` | | | | | | | | |
| `P07` | | | | | | | | |
| `P08` | | | | | | | | |
| `P09` | | | | | | | | |
| `P10` | | | | | | | | |

---

## 4. System Usability Scale (SUS) Questionnaire

Ask immediately after Task 5 (`1 = Strongly Disagree`, `2 = Disagree`, `3 = Neutral`, `4 = Agree`, `5 = Strongly Agree`):

| # | Statement | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| **Q1** | I think that I would like to use Raahi frequently when planning a trip. | ○ | ○ | ○ | ○ | ○ |
| **Q2** | I found Raahi unnecessarily complex. | ○ | ○ | ○ | ○ | ○ |
| **Q3** | I thought Raahi was easy to use. | ○ | ○ | ○ | ○ | ○ |
| **Q4** | I think that I would need the support of a technical person to use Raahi. | ○ | ○ | ○ | ○ | ○ |
| **Q5** | I found the various features in Raahi (map, itinerary, budget, safety) were well integrated. | ○ | ○ | ○ | ○ | ○ |
| **Q6** | I thought there was too much inconsistency in Raahi. | ○ | ○ | ○ | ○ | ○ |
| **Q7** | I would imagine that most people would learn to use Raahi very quickly. | ○ | ○ | ○ | ○ | ○ |
| **Q8** | I found Raahi very cumbersome to use. | ○ | ○ | ○ | ○ | ○ |
| **Q9** | I felt very confident using Raahi. | ○ | ○ | ○ | ○ | ○ |
| **Q10** | I needed to learn a lot of things before I could get going with Raahi. | ○ | ○ | ○ | ○ | ○ |

### How to Compute Final Cohort SUS Score
For each participant $p$:
- Odd questions (`Q1, Q3, Q5, Q7, Q9`): contribution $= \text{score} - 1$
- Even questions (`Q2, Q4, Q6, Q8, Q10`): contribution $= 5 - \text{score}$
- Sum all 10 contributions (`0..40`) and multiply by **`2.5`** $\rightarrow$ participant SUS (`0..100`).
- Average across all 8–10 participants and compare against the industry benchmark average (**`68.0`**; aim for **$\ge 75$ Good** / **$\ge 80.3$ Excellent**).

*(See `docs/concepts/M9-evaluation-and-deliverables.md` for full worked SUS equations.)*
