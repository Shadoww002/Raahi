# Raahi Progress Tracker (`PROGRESS.md`)

> Read this file at the start of every session. Updated at the end of every milestone.

---

## Current Status
- **Active Milestone:** **Milestone 8 — Polish (Lighthouse Mobile, PWA Offline Cache, Accessibility & Demo Mode)** (COMPLETE — awaiting user review & approval before starting Milestone 9)
- **Last Updated:** 2026-11-27

---

## Milestone 8 Summary

### Done
- Wrote M8 concept & design guide: [`docs/concepts/M8-polish-pwa-and-demo.md`](docs/concepts/M8-polish-pwa-and-demo.md).
- Added 1-click **Pre-Loaded Demo Trip** endpoint (`POST /api/demo/bootstrap`, [`backend/app/services/demo_service.py`](backend/app/services/demo_service.py), [`backend/app/routers/demo.py`](backend/app/routers/demo.py)) seeding a deterministic 3-day family heritage/food sample profile, validated itinerary (`demo_mode=True`), and 3 sample expenses in SQLite (`tests/test_demo.py`).
- Added PWA assets (`frontend/public/icon-192.png`, `frontend/public/icon-512.png`, updated `manifest.webmanifest`, explicit viewport/icon metadata in `frontend/app/layout.tsx`) and lightweight offline Service Worker (`frontend/public/sw.js`) providing Cache-First static chunks + Network-First with cache fallback for visited routes and GET API responses.
- Enhanced `AppShell.tsx` and `OnboardingFlow.tsx` with:
  - Keyboard **Skip to main content** link and `<main id="main-content" tabIndex={-1}>` landmark + `aria-current="page"` + explicit mobile nav `aria-label`s.
  - Live **Offline Mode Banner** (`online`/`offline` listeners) and **Demo Trip Active / Exit Demo** controls triggered cleanly by clicking **Launch Pre-Loaded Demo Trip (3-Day Jaipur)**.
  - WCAG AA color-contrast fixes (`--accent-terracotta: #b84420`, `.dark .bg-terracotta.text-white`, `indigoDeep`/`marigold` aliases in `tailwind.config.ts`) + CSS `@media (prefers-reduced-motion: reduce)` guards in `globals.css`.
- Verified **Lighthouse Mobile Audit** (`npx lighthouse` against headless Chrome production build at `/`): **Performance 96**, **Accessibility 100**, **Best Practices 100**, **SEO 100** (`color-contrast` score `1.0`).
- Added Vitest PWA/Accessibility/Demo smoke tests (`frontend/__tests__/demo_pwa.test.tsx`).

### Not Done (Upcoming Milestones)
- **M9:** Usability kit (8–10 user test script, SUS questionnaire, 3-minute demo script), Mermaid architecture diagram, and screenshots list.

---

## Brutal Honesty & Known Issues (M0–M8 Audit)
1. **PWA offline cache is runtime visit-based for API/data routes:** App shell routes precache on SW install, while a specific plan/budget ledger caches once loaded cleanly at least once; offline fallback cannot execute live `POST` mutations or load uncached MapLibre OSM map tiles.
2. **Lighthouse Mobile audit ran on `/` (home onboarding view):** Subroutes (`/map` uses `maplibre-gl` ~403 kB First Load JS) are code-split cleanly so mobile home loads quickly (`96` score), though offline headless audit targets local loopback rather than real 4G throttling latency variation.
3. **Unverified dataset (`0/510` places, unverified curated safety/transport):** Explicitly surfaced with `EST`, confidence labels, and `Unverified` badges everywhere (plus accentuated in Demo Mode).
4. **Global Python 3.14 warnings:** Pre-installed user-site `langsmith` and Starlette `BlockingPortal` emit harmless third-party deprecation warnings during `pytest`.

---

## Key Decisions Made & Why
1. **Lighthouse audit surfaced dark-mode terracotta contrast (`3.27:1`) before release:** Shifting primary button/solid terracotta background to `#b84420` (`5.41:1`) raised Lighthouse Mobile Accessibility from `96` to `100`.
2. **Zero-plugin native `sw.js` + `manifest.webmanifest`:** Keeps Next.js 15 build fast and dependency-free (`docs/DEPS.md`) while keeping Service Worker caching easy to defend in a viva.

---

## Earlier Milestones Archive
- **M0:** Seeded `1,026` raw OSM elements → `510` deduplicated places + top-60 `data/VERIFY_ME.md`.
- **M1:** Built Jaipur Design System, FastAPI + SQLite shell, hybrid NL + form onboarding (`24` pytest + `2` Vitest passing).
- **M2:** Built config-driven weighted recommender + `"why this"` explainer + 4-tab `/explore` UI (`30` pytest + `3` Vitest passing).
- **M3:** Built deterministic greedy+2-opt planner, 10-constraint validator across 20 profiles, and `/plan` timeline UI (`54` pytest + `4` Vitest passing).
- **M4:** Built 60fps MapLibre GL JS HERO animated route map, day scrubber & corridor food stops (`57` pytest + `6` Vitest passing).
- **M5:** Built curated intercity transport module, 6-factor ranker, `/transport` UI & deep links (`62` pytest + `7` Vitest passing).
- **M6:** Built 5-category pre-trip budget estimate, SQLite expense tracker & planned-vs-actual `/budget` UI (`64` pytest + `8` Vitest passing).
- **M7:** Built deterministic replanner (`closed`/`rain`/`late`) & `/safety` curated Jaipur panel (`67` pytest + `10` Vitest passing).
