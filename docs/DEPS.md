# Dependencies Log (`docs/DEPS.md`)

> Working Rule 6: *Never add a dependency without noting it and why in `docs/DEPS.md`.*

## Backend (Python 3.11+)

| Package | Version Pin | Milestone Added | Why Needed |
|---|---|---|---|
| `pydantic` | `>=2.9,<3.0` | M0 | Strict schema validation for `Place`, city config manifests, `TripProfile`, and LLM JSON outputs. |
| `pytest` | `>=8.0,<10.0` | M0 | Automated unit and validation test runner across backend modules and data gates. |
| `httpx` | `>=0.27,<1.0` | M0 | HTTP client for Overpass seeding, optional LLM API requests, and FastAPI `TestClient`. |
| `fastapi` | `>=0.115,<1.0` | M1 | Typed REST API framework with automatic OpenAPI docs and Pydantic integration. |
| `uvicorn` | `>=0.32,<1.0` | M1 | ASGI server for running FastAPI locally in development and tests. |
| `sqlalchemy` | `>=2.0,<3.0` | M1 | SQLite/PostgreSQL ORM and session management for persisting traveler profiles and synced place records. |
| `cryptography` | `>=42.0,<47.0` | Phase A | Local RSA-SHA256 verification of Google ID token JWKS certificates without blocking external `tokeninfo` roundtrips. |
| `psycopg[binary]` | `>=3.2,<4.0` *(Python `<3.14`)* | Phase A | PostgreSQL driver for persistent production databases on Render / Neon / Supabase (`requirements-dev.txt` splits out `pytest` from production). |

## Frontend (Node.js / Next.js)

| Package | Version Pin | Milestone Added | Why Needed |
|---|---|---|---|
| `next` | `^15.3.0` | M1 | Next.js App Router framework with TypeScript and Google Fonts optimization (`AGENTS.md` tech stack). |
| `react` / `react-dom` | `^19.0.0` | M1 | Core UI rendering library required by Next.js App Router. |
| `tailwindcss` | `^3.4.17` | M1 | Utility-first styling implementing Raahi's Jaipur design tokens and responsive mobile-first layout. |
| `postcss` / `autoprefixer` | `^8.5.0` / `^10.4.20` | M1 | Required CSS build pipeline for Tailwind CSS. |
| `framer-motion` | `^12.0.0` | M1 | Purposeful 200–350ms UI transitions with `prefers-reduced-motion` support (`AGENTS.md`). |
| `lucide-react` | `^0.475.0` | M1 | Clean, consistent SVG icon set across onboarding, place cards, and navigation. |
| `class-variance-authority` / `clsx` / `tailwind-merge` | `^0.7.1` / `^2.1.1` / `^3.0.1` | M1 | shadcn/ui component variant pattern and safe Tailwind class merging. |
| `maplibre-gl` | `^5.3.0` | M4 | Open-source WebGL map engine rendering OpenStreetMap-based tiles and 60fps animated route playback (`AGENTS.md`). |
| `vitest` / `@vitejs/plugin-react` / `jsdom` / `@testing-library/react` / `@testing-library/jest-dom` | devDeps | M1 | Fast frontend unit and component smoke tests (`AGENTS.md`). |

### Planned for Later Milestones
- **M8/M9:** Playwright end-to-end smoke checks if needed for full browser flow verification.
