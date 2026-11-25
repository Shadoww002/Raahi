# Dependencies Log (`docs/DEPS.md`)

> Working Rule 6: *Never add a dependency without noting it and why in `docs/DEPS.md`.*

## Backend (Python 3.11+)

| Package | Version Pin | Milestone Added | Why Needed |
|---|---|---|---|
| `pydantic` | `>=2.9,<3.0` | M0 | Strict schema validation for `Place`, city config manifests, and later API payloads / LLM JSON outputs. |
| `pytest` | `>=8.0,<10.0` | M0 | Automated unit and validation test runner across backend modules and data gates. |
| `httpx` | `>=0.27,<1.0` | M0 | Clean HTTP client with timeouts and mirror fallback for fetching Overpass API data (also used later for OSRM/LLM HTTP calls and FastAPI `TestClient`). |

### Planned for Later Milestones (not yet installed unless noted)
- **M1+ Backend:** `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `pydantic-settings`, `python-dotenv` (will be recorded with exact pins when installed in M1).
- **M1+ Frontend:** Next.js, React, Tailwind CSS, shadcn/ui, Framer Motion, MapLibre GL JS, Lucide Icons, Vitest/Playwright (will be recorded when frontend app is initialized in M1).
