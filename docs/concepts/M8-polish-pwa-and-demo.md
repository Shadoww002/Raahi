# Milestone 8 — Polish: Performance, PWA Offline Cache, Accessibility & Pre-Loaded Demo Mode

> **Project:** Raahi — *"Welcome. Your trip, sorted."*
> **Purpose of this document:** Document how Raahi achieves fast mobile performance, offline resilience via Service Worker caching, WCAG-friendly keyboard/contrast accessibility, and an instant 1-click Demo Mode pre-loaded sample trip for flawless <3-minute live walkthroughs.

---

## 1. Concept & Intuition

A student project judged as a **complete product experience** fails if a judge tries it on mobile cellular data (sluggish initial load or network drop), tabs with a keyboard (trapped or invisible focus), or runs out of time typing fields manually in a 3-minute demo.

Milestone 8 pulls all 7 core modules together cleanly:
1. **Performance & Bundle Discipline:** Lazy-load heavy WebGL `RouteMapCanvas` only when visiting `/map` via `next/dynamic`, optimize fonts (`display: swap`), and check real Core Web Vitals / Lighthouse scores.
2. **PWA & Offline-Resilient App Shell (`sw.js` + `manifest.webmanifest`):** Register a lightweight native Service Worker caching app shell routes (`/`, `/transport`, `/explore`, `/plan`, `/map`, `/budget`, `/safety`) and curated/API `GET` responses using **Network-First with Cache Fallback** (`static` assets use Stale-While-Revalidate). When connectivity drops in the field (inside a hill fort or metro), travelers can still view their cached itinerary, emergency numbers, and saved budget ledger!
3. **Accessibility Pass:** Add a keyboard **Skip to main content** link, high-contrast WCAG AA focus outlines (`:focus-visible`), semantic landmark roles (`<header>`, `<nav>`, `<main>`, `<footer>`), `prefers-reduced-motion` support across CSS/Framer Motion, accessible labels/states (`aria-pressed`, `aria-expanded`, `aria-live`), and explicit contrast ratios (`#FFFFFF` on `#C4512D`, `#1B2440` on `#FAF5EC`).
4. **1-Click Pre-Loaded Demo Trip (`POST /api/demo/bootstrap`):** Loads an authentic **3-Day Jaipur Royal Heritage & Food Family Sample Trip** (saved profile + deterministic 3-day itinerary + realistic initial expense entries) into SQLite in one deterministic call so a reviewer or viva examiner can walk smoothly across **Onboarding → Transport → Explore → Plan → Animated Route Map → Budget → Safety** in under 3 minutes.

---

## 2. Caching Strategy & Demo Bootstrap Flow

### PWA Cache Rules (`public/sw.js`)
- **App Shell & Pages (`GET` same-origin navigation):** **Network-First** -> updates cache on `200 OK`, serves cached shell automatically if offline.
- **Static Assets (`/_next/static/`, icons, fonts):** **Cache-First / Stale-While-Revalidate** for instant repeat mobile loads.
- **Read-Only Trip Data (`GET /api/cities`, `/api/plans`, `/api/budget`, `/api/safety`, `/api/transport`):** **Network-First with Cache Fallback** so a traveler standing in Amber Fort with zero bars still opens their already-loaded itinerary, emergency contacts, and budget! Mutations (`POST`/`DELETE`) bypass cache cleanly.

### Demo Mode State Isolation
- Clicking **"Launch 3-Day Sample Trip (Demo Mode)"** on `/` calls `POST /api/demo/bootstrap`.
- The backend creates/returns a deterministic sample profile (`"Aarav & Family (Jaipur Demo)"`, `3 days`, `mid budget`, `veg`, `heritage + food`, `winter`), generates/persists its `TripPlan`, seeds 3 authentic sample expenses (`Stay night 1`, `LMB Kachori lunch`, `Amber Fort tickets`), sets `localStorage["raahi_active_profile_id"]`, and sets `localStorage["raahi_demo_mode"] = "true"` so Demo Mode badge clarity carries across pages without touching custom user profiles.

---

## 3. Design Decisions & Trade-offs

| Decision | Alternative Considered | Why We Chose This | Trade-off |
|---|---|---|---|
| **Hand-written minimal Service Worker (`public/sw.js`)** | Installing `next-pwa` / `workbox-webpack-plugin` | Zero extra build plugin complexity with Next.js 15 App Router Turbopack/Webpack and full viva readability (`~75` lines of clear JS). | Caches visited routes and GET API responses rather than precaching massive offline map tiles. |
| **Backend `/api/demo/bootstrap` endpoint seeding real SQLite rows** | Client-side mock JSON fake state in React | Guarantees the Demo Trip works end-to-end across `/plan`, `/map`, `/budget`, `/safety`, and page refreshes using the genuine API/SQLite pipeline. | Writes a sample profile/plan into SQLite (cleanly labeled as Demo Mode). |
