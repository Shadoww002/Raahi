# Deploying Raahi (Free Cloud Hosting)

Raahi runs as two connected services:
1. **Backend (`backend/` + `data/`)**: FastAPI + PostgreSQL (or SQLite fallback) + 5-city curated/Overpass datasets ([render.yaml](file:///c:/Users/sanju/OneDrive/Desktop/Travel/render.yaml) / [Dockerfile.backend](file:///c:/Users/sanju/OneDrive/Desktop/Travel/Dockerfile.backend))
2. **Frontend (`frontend/`)**: Next.js 15 App Router PWA

---

## Step 1: Push `main` to GitHub

Ensure all verified changes live on `main` and push to GitHub:
```bash
git checkout main
git push -u origin main
```

---

## Step 2: Deploy the Backend (Render Free Web Service)

`render.yaml` at the repo root defines the service configuration (`raahi-api`, Python `3.12.8`, `/api/health`).

1. Log in to **Render** -> **New +** -> **Blueprint** (or **Web Service** linked to `Shadoww002/Raahi`).
2. Verify these exact **Web Service Settings** (critical so `data/` and `backend/` are both readable):
   - **Branch:** `main`
   - **Root Directory:** *(leave blank / repo root — do **NOT** set to `backend` because `data/cities/*.json` is at the repository root)*
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/api/health`
   - **Auto-Deploy:** `On Commit`
3. Set **Environment Variables** on Render:
   - `PYTHON_VERSION` = `3.12.8`
   - `RAAHI_ENV` = `production`
   - `RAAHI_DEFAULT_CITY` = `jaipur`
   - `RAAHI_CORS_ORIGIN_REGEX` = `^https://raahi(-[a-z0-9-]+)?\.vercel\.app$`
   - `RAAHI_SESSION_SECRET` = *(long random secret; generated automatically via `render.yaml` Blueprint so user sessions survive restarts)*
   - `RAAHI_DB_URL` = *(recommended: free PostgreSQL connection URL from Neon/Supabase/Render Postgres — normalized automatically to `postgresql+psycopg://`; if omitted, falls back to local container SQLite which resets on sleep/redeploy)*
   - *(Optional)* `RAAHI_GOOGLE_CLIENT_ID` = `<your Google OAuth Web Client ID>`
   - *(Optional)* `RAAHI_LLM_API_KEY` = `<OpenAI-compatible key>` (works completely without it)
4. Click **Deploy** / **Manual Deploy -> Deploy latest commit**.
5. Verify `https://<your-render-url>/api/health` returns:
   - `"status": "ok"`
   - `"available_cities": ["jaipur", "udaipur", "jodhpur", "jaisalmer", "pushkar"]`
   - `"places_loaded": 464`

> [!WARNING]
> **If the live frontend only shows Jaipur or returns `404` on `/api/auth/guest` / `405` on `/api/plans/circuit`:**
> Render is still running an older deploy before multi-city and session auth merged to `main`. Check **Render Dashboard -> `raahi-api` -> Events/Logs**, verify **Branch = `main`** and **Auto-Deploy = On Commit**, and trigger **Manual Deploy -> Deploy latest commit**.

### Alternative Backend: Hugging Face Spaces (Free Docker Space)
Use [Dockerfile.backend](file:///c:/Users/sanju/OneDrive/Desktop/Travel/Dockerfile.backend) as `Dockerfile`, copy `.dockerignore`, `backend/`, and `data/` into a Docker Space (`app_port: 7860`), and set `RAAHI_ENV=production`, `RAAHI_SESSION_SECRET`, and `RAAHI_CORS_ORIGIN_REGEX=^https://raahi(-[a-z0-9-]+)?\.vercel\.app$`.

---

## Step 3: Deploy the Frontend (Vercel Free)

1. Log in to **Vercel** -> import your GitHub repo -> set **Root Directory** to `frontend`.
2. Configure **Environment Variables** (`Production` and `Preview`):
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-url>` *(allows browser requests to hit Render directly with `credentials: "include"` + Bearer token)*
   - `RAAHI_BACKEND_URL` = `https://<your-render-url>` *(keeps Next.js `/api/*` rewrites pointed to Render)*
   - *(Optional)* `NEXT_PUBLIC_GOOGLE_CLIENT_ID` = `<Google OAuth Client ID>` (add your `https://<app>.vercel.app` origin in Google Cloud Console)
3. Deploy and verify `https://<your-vercel-app>/api/health` matches all 5 cities cleanly.

---

## Free-Tier Operational Notes
- **Render Free Spin-Down:** After ~15 minutes of inactivity, Render sleeps the backend; the first API call can take ~30–50 seconds to wake up. `warmBackend()` fires on landing, and opening the app 1 minute before a demo keeps cold starts smooth.
- **Session & Database Persistence:** `RAAHI_SESSION_SECRET` + `RAAHI_DB_URL` (PostgreSQL) preserve saved profiles, trips, share tokens, and expenses across container restarts. Without `RAAHI_DB_URL`, startup auto-runs migrations and syncs places cleanly on ephemeral SQLite.
