# Raahi — System Architecture & Report Screenshots List

---

## 1. High-Level System Architecture (Mermaid)

```mermaid
flowchart LR
    U["Traveler Browser or Mobile PWA"] -->|"HTTPS / Service Worker sw.js"| FE["Next.js 15 App Router UI (TypeScript + Tailwind)"]
    FE -->|"Map Tiles & 60fps Route"| OSMT["OpenStreetMap Raster Tiles & MapLibre GL JS"]
    FE -->|"REST JSON /api/*"| API["FastAPI Backend (Python 3.11+ & Pydantic)"]

    subgraph CoreEngine ["Domain Engines (Deterministic & Config-Driven)"]
        LLM["NL Parser & Explainer (LLM Optional + Rule Fallback)"]
        REC["Unified 7-Factor Place Recommender"]
        TRN["6-Factor Intercity Transport Ranker"]
        PLN["Greedy + 2-Opt Planner & 10-Rule Validator"]
        REP["Live Re-Planner (Closed / Rain / Late)"]
        COR["Corridor Food Matcher & Budget Variance"]
    end

    API --> CoreEngine
    API -->|"OSRM Optional + Haversine Fallback"| OSRM["OSRM Public Demo Router"]
    CoreEngine -->|"City-Agnostic Manifest"| CFG["Config & City Manifests (data/cities/*.json)"]
    CoreEngine -->|"Read / Write"| DB["SQLite Database (data/raahi.db)"]
    SEED["Overpass Seed + Clean + Validate CLI"] -->|"Verified/EST Schema"| CSV["Places CSV & Curated JSONs"]
    CSV -->|"Startup Sync"| DB
```

---

## 2. End-to-End Request & Optimization Sequence

```mermaid
sequenceDiagram
    participant User as "Traveler UI"
    participant API as "FastAPI Router"
    participant Engine as "Planner & Validator"
    participant DB as "SQLite Store"

    User->>API: "POST /api/profiles/parse (NL trip text)"
    API-->>User: "Validated TripProfileInput JSON + confidence"
    User->>API: "POST /api/plans/generate (profile_id)"
    API->>DB: "Load city Places + Profile"
    API->>Engine: "Greedy construction + 2-opt swap + 10-rule validate_plan()"
    Engine-->>API: "Deterministic TripPlan (0 violations)"
    API->>DB: "Save TripPlanORM"
    API-->>User: "200 OK (TripPlan with EST costs & legs)"
    User->>API: "POST /api/plans/{id}/replan (rain or +90m late)"
    API->>Engine: "_simulate_day_schedule() + validate_plan()"
    Engine->>DB: "Update TripPlanORM"
    API-->>User: "200 OK (Adapted TripPlan + changes summary)"
    User->>API: "GET /api/plans/{id}/map-data & /api/budget/{id}"
    API-->>User: "Route polylines, corridor food stops & 5-cat budget variance"
```

---

## 3. Report-Ready Screenshots Checklist

Capture these 10 crisp screenshots (in Desktop `1440×900` or Mobile `390×844` DevTools viewport) for your B.E. project report:

| # | Screen / Route | What to Highlight in Capture | Suggested Report Caption |
|---|---|---|---|
| **S1** | `/` (Home Light Mode) | **"Padharo!"** hero, NL text box filled with sample prompt, `510 Jaipur spots mapped` badge, **Launch Pre-Loaded Demo Trip** button. | *Figure 1: Raahi Landing & Hybrid Natural-Language Onboarding View.* |
| **S2** | `/transport` | **Delhi NCR** selected, `#1` ranked Express Train card, **`EST`** badges, IRCTC/Flights links, and expanded **6-Factor Score Breakdown** bars. | *Figure 2: Transparent 6-Factor Intercity Transport Ranking with Score Math & Official Booking Links.* |
| **S3** | `/explore` | Category tabs (`Attractions`, `Stays`, `Food`, `Tips`), **Demo Mode** toggle on, `"Why this"` factor citation, and `PlaceDetailDialog` modal open. | *Figure 3: Unified Place Recommender Across Views with Demo Unverified De-prioritization.* |
| **S4** | `/plan` | Multi-day timeline, green **`10/10 Constraints Verified`** badge, Day 1 summary strip (`Stay/Food/Entry/Transit`), and **Stop Swapper**. | *Figure 4: Deterministic Constraint-Validated Jaipur Itinerary View.* |
| **S5** | `/plan` (Re-planned) | **Adapt Day 1 for Surprises** card showing **`Day 1 Adapted (rain)`** green banner listing outdoor-to-indoor swaps. | *Figure 5: Live Weather/Delay Deterministic Re-Planning Retaining All Hard Constraints.* |
| **S6** | `/map` (HERO Desktop) | Route polyline over Jaipur OSM tiles, traveler animated pin moving between Amber Fort and Pink City, and **Food Along This Route** drawer active. | *Figure 6: Hero 60fps Animated Route Map with On-Route Vegetarian Food Suggestions.* |
| **S7** | `/map` (Mobile `390×844`) | Mobile-responsive MapLibre canvas + Day Scrubber slider + active leg HUD (`min · km`). | *Figure 7: Mobile Viewport Playback & Day Scrubber Experience on `/map`.* |
| **S8** | `/budget` | 4 KPI cards (`Pre-Trip Planned Total EST`, `Actual Spent`, `Remaining`), optional M5 round-trip selector, 5-category Planned-vs-Actual bars, and sample expenses. | *Figure 8: 5-Category Pre-Trip Budget Estimate & Live SQLite Planned-vs-Actual Tracker.* |
| **S9** | `/safety` | Emergency `Dial 112 / 100 / 108` cards, **`In your trip`** area cautions badge, and Scam Warning defense cards. | *Figure 9: Curated Jaipur Safety Panel with Direct Helplines & Scam Warnings.* |
| **S10** | `/design-system` (Dark Mode) | Dark-mode Jaipur palette showcase (`terracotta`, `indigoDeep`, `marigold`, `PlaceCard`) + Lighthouse Mobile (`96/100/100/100`) proof screenshot. | *Figure 10: Accessible Dark-Mode Design System Tokens & WCAG Contrast Audit.* |
