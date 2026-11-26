# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 9 — Final Usability Kit & Project Deliverables** (**ALL MILESTONES M0–M9 COMPLETE**)
- **Last Updated:** 2026-11-27

---

## Milestone 9 Summary

### Done
- Wrote M9 evaluation & SUS math walkthrough: [`docs/concepts/M9-evaluation-and-deliverables.md`](docs/concepts/M9-evaluation-and-deliverables.md).
- Created moderated Usability Kit for **8–10 participants** + standard **10-item System Usability Scale (SUS)** questionnaire & observation log: [`docs/USABILITY_KIT.md`](docs/USABILITY_KIT.md).
- Created strictly timed **<3-minute live demo script** (`2m 45s`) + top 5 viva defense Q&A: [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).
- Created report-ready **Mermaid system architecture & sequence diagrams** + 10-shot **Screenshots Checklist**: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).
- Compiled final **Automated Test & Mobile Lighthouse Report + Known Limitations & Future Work** (Rajasthan multi-city expansion, live rail/air/weather APIs, real bookings & shared expenses): [`docs/TEST_REPORT.md`](docs/TEST_REPORT.md).
- Updated [`docs/SCHEMA.md`](docs/SCHEMA.md) (`curated_transport_json`, `curated_safety_json`) and [`README.md`](README.md) with clean navigation across all final deliverables.

---

## Brutal Honesty & Known Issues (Final Project Audit)
1. **Usability Kit is ready for live cohort execution (`N = 8–10`):** Task scripts and SUS tables are packaged in `docs/USABILITY_KIT.md`, while actual human volunteer SUS participant scores remain to be filled in by running the 10-minute sessions with your peers/evaluators.
2. **All seeded & curated records carry `verified: false` (`0/510` places confirmed):** Price bands, entry fees, transport fare estimates, and emergency numbers are honestly marked `EST` / unverified until reviewed against `data/VERIFY_ME.md` and `data/curated/*.json`.
3. **Screenshots checklist ready for capture:** Exact capture URLs and captions are documented in `docs/ARCHITECTURE.md`, ready to snap once you want PNG figures embedded into your written B.E. project report.
4. **External OSM raster tiles & offline SW bounds:** MapLibre renders live OpenStreetMap tiles when online; PWA caching serves previously visited views/data offline.
5. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Completed Milestones Archive (M0–M8)
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
- **M5:** Built curated intercity transport module, 6-factor ranker, `/transport` UI & deep links (`62` pytest + `7` Vitest passing).
- **M6:** Built 5-category pre-trip budget estimate, SQLite expense tracker & planned-vs-actual `/budget` UI (`64` pytest + `8` Vitest passing).
- **M7:** Built deterministic replanner (`closed`/`rain`/`late`) & `/safety` curated Jaipur panel (`67` pytest + `10` Vitest passing).
- **M8:** Added PWA offline SW & icons, 1-click Demo Mode bootstrap (`/api/demo/bootstrap`), skip-links & WCAG contrast polish (`68` pytest + `12` Vitest passing; Mobile Lighthouse: `Perf 96 / A11y 100 / Best Practices 100 / SEO 100`).
