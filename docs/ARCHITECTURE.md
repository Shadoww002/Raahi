# Raahi — System Architecture & Report Screenshots List

---

## 1. High-Level System Architecture (Mermaid)

```mermaid
flowchart LR
    U["Traveler Browser or Mobile PWA"] -->|"HTTPS / Service Worker sw.js + Offline Bundle"| FE["Next.js 15 App Router UI (TypeScript + Tailwind + ActiveTripProvider)"]
    FE -->|"Map Tiles & 60fps Route"| OSMT["OpenStreetMap Raster Tiles & MapLibre GL JS"]
    FE -->|"REST JSON /api/* (Cookie + Bearer Session)"| API["FastAPI Backend (Auth, Rate Limiter, Structured Logging)"]

    subgraph CoreEngine ["Domain Engines (Deterministic & Config-Driven)"]
        LLM["NL Parser, Context In-Trip Helper, Chat-Edit Preview & Explainer (LLM Optional + Deterministic Fallback)"]
        REC["Unified Weighted Place Recommender (Diet/Chain/Must-See Aware)"]
        TRN["6-Factor Intercity Transport Ranker"]
        PLN["Greedy + 2-Opt Planner, Diff Editor (Move/Duration/Replace), Multi-City Circuit & Quality Evaluator"]
        REP["Live Re-Planner (Closed / Rain / Late) + In-Trip Status"]
        COR["Corridor Food Matcher, Saved Places & 5-Cat Budget Variance"]
    end

    API --> CoreEngine
    API -->|"OSRM Cached + Haversine Fallback"| OSRM["OSRM Public Demo Router"]
    CoreEngine -->|"5-City Manifests"| CFG["City Configs (data/cities/*.json)"]
    CoreEngine -->|"Migrations + Owner-Scoped Queries"| DB["SQLite (dev) / PostgreSQL (prod)"]
    SEED["Overpass Seed + Clean + Curated Landmarks Merge"] -->|"Verified / Est / Unknown Schema"| CSV["Per-City CSVs & Curated JSONs"]
    CSV -->|"Startup Sync"| DB
```

---

## 2. End-to-End Request, Auth & Edit Sequence

```mermaid
sequenceDiagram
    participant User as "Traveler UI"
    participant API as "FastAPI Router + Auth"
    participant Engine as "Planner / Editor / Validator"
    participant DB as "SQLite or PostgreSQL"

    User->>API: "POST /api/auth/guest (auto-bootstrapped session)"
    API-->>User: "HttpOnly cookie + Bearer token (usr_guest_*)"
    User->>API: "POST /api/profiles/parse (NL trip text)"
    API-->>User: "Validated TripProfileInput (adults/kids/seniors, diet, city, visitor_type)"
    User->>API: "POST /api/plans/generate (or /api/plans/circuit)"
    API->>DB: "Load city Places + owner-verified Profile"
    API->>Engine: "Greedy + 2-opt + Weekday/Heat Checks + Quality Eval + Validate"
    Engine-->>API: "Deterministic TripPlan (saved with version + undo history)"
    API-->>User: "200 OK (TripPlan + Trust badges + Safety alerts)"
    User->>API: "POST /api/plans/{id}/edit-preview, /edit or /chat-edit (move, duration, replace, reorder, lock)"
    API->>Engine: "Incremental edit preserving locked stops + diff preview + validate_plan()"
    Engine->>DB: "Save updated version + history snapshot (or return diff before apply)"
    API-->>User: "200 OK (Updated TripPlan or PlanChangeDiff preview)"
    User->>API: "POST /api/assistant/query (context-scoped Q&A + saved_places)"
    API-->>User: "200 OK (Grounded Answer + Nearby Suggestions + Confirmable Actions)"
    User->>API: "POST /api/plans/{id}/share -> GET /api/plans/shared/{shr_*}"
    API-->>User: "200 OK (Read-only PII-scrubbed TripPlan)"
```

---

## 3. Report-Ready Screenshots Checklist

Capture these 10 crisp screenshots (Desktop `1440×900` or Mobile `390×844` DevTools viewport) for your B.E. project report:

| # | Screen / Route | What to Highlight in Capture | Suggested Report Caption |
|---|---|---|---|
| **S1** | `/` (Home Light Mode) | **"Padharo!"** open value-first homepage, **Single-City vs Multi-City Circuit** toggle, 5 Rajasthan city pills (`Jaipur`, `Udaipur`, `Jodhpur`, `Jaisalmer`, `Pushkar`), NL box, and **Launch Pre-Loaded Demo Trip**. | *Figure 1: Raahi Value-First Multi-City Landing & Hybrid Trip Setup View.* |
| **S2** | `/transport` | **Delhi NCR** -> selected Rajasthan city, ranked **Express Train / Highway Cab / Flight** cards with **`EST`** badges, deep links, and 6-factor score bars. | *Figure 2: Transparent 6-Factor Intercity Transport Ranking & Official Deep Links.* |
| **S3** | `/explore` | Unified tabs (`Attractions`, `Stays`, `Food`, `Tips`), **`Must-See`** badges, factor score breakdown, and `PlaceDetailDialog` showing weekday hours & safety note. | *Figure 3: Unified Place Recommender Across Views with Factor Explanations.* |
| **S4** | `/plan` | **Trip Workspace Overview Dashboard** (`Upcoming`/`Ongoing` badge, budget remaining, next activity), Morning/Afternoon/Evening timeline, **Expand All Days**, Drag/Duration/Move controls, Preview-First **Chat Editor**, and **In-Trip AI Travel Helper** (`#assistant`). | *Figure 4: Centralized Trip Workspace Dashboard, Context AI Helper & Interactive Itinerary Editor.* |
| **S5** | `/plan` (`?share=` or Re-planned) | **Adapt Day 1 for Surprises** (`Rain` / `+2h Late`) or **Share Read-Only** banner + **Download Offline** active indicator. | *Figure 5: Live Deterministic Re-Planning, Read-Only Sharing & Offline Bundle Support.* |
| **S6** | `/map` (HERO Desktop) | Route polyline over OSM tiles, 60fps traveler marker playback, **Food Along This Route** drawer, and Day Scrubber. | *Figure 6: Hero 60fps Animated Route Map with On-Route Curated Food Stops.* |
| **S7** | `/map` (Mobile `390×844`) | Mobile MapLibre canvas + Day Scrubber + active leg travel metrics (`min · km`). | *Figure 7: Mobile Viewport Route Playback & Day Scrubber Experience.* |
| **S8** | `/budget` | 4 KPI cards, **BudgetDonutChart**, 5-category Planned-vs-Actual bars, and Offline Expense Queue / Sync status banner. | *Figure 8: 5-Category Budget Estimate, Donut Visualization & Offline Expense Sync.* |
| **S9** | `/safety` | City-specific emergency `Dial 112 / 100 / 108` cards with Copy buttons, area cautions, and Scam Defense cards. | *Figure 9: City-Specific Safety Panel with Offline Helplines & Scam Warnings.* |
| **S10** | `/design-system` (Dark Mode) | Dark-mode palette showcase (`terracotta`, `indigoDeep`, `marigold`, `PlaceCard`) + Mobile accessibility verification. | *Figure 10: Accessible Dark-Mode Design System Tokens & Unified Card Pattern.* |
