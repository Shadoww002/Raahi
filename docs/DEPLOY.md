# Deploying Raahi (Free Cloud Hosting)

Raahi runs as two connected services:
1. **Backend (`backend/` + `data/`)**: FastAPI + SQLite + curated/Overpass city datasets (`render.yaml` / `Dockerfile.backend`)
2. **Frontend (`frontend/`)**: Next.js 15 App Router PWA

---

## Step 1: Push Your Code to GitHub

1. Create a new empty repository on GitHub (e.g., `raahi-jaipur`).
2. From the project root (`Travel/`), add your remote and push `main`:
   ```bash
   git remote add origin https://github.com/<your-username>/<your-repo>.git
   git push -u origin main
   ```

---

## Step 2: Deploy the Backend (Render Free Web Service)

`render.yaml` at the repo root is already configured for Render.

1. Log in to **Render** -> **New +** -> **Blueprint** (or **Web Service**).
2. Connect your GitHub repository.
   - If using **Blueprint**: Render reads `render.yaml` automatically (`raahi-api`, free plan, Python 3.12.8, `/api/health` health check).
   - If using **Web Service** manually:
     - **Build Command:** `pip install -r backend/requirements.txt`
     - **Start Command:** `PYTHONPATH=backend uvicorn app.main:app --host 0.0.0.0 --port $PORT`
     - **Health Check Path:** `/api/health`
     - **Environment Variables:**
       - `PYTHON_VERSION` = `3.12.8`
       - `RAAHI_DEFAULT_CITY` = `jaipur`
       - `RAAHI_CORS_ORIGIN_REGEX` = `https://.*\.vercel\.app`
       - *(Optional for Google Sign-In)* `RAAHI_GOOGLE_CLIENT_ID` = `<your Google OAuth Web Client ID>` (leaves Name/Guest fallback enabled if blank).
       - *(Optional)* `RAAHI_LLM_API_KEY` if you want LLM parsing/phrasing (works completely without it).
3. Wait for deploy to finish and copy your backend URL (e.g., `https://raahi-api.onrender.com`).
4. Verify `https://<your-render-url>/api/health` returns `"status": "ok"` and `"places_loaded" >= 150`. (`/api/cities` returns Jaipur, Udaipur, Jodhpur, Jaisalmer & Pushkar.)

### Alternative Backend: Hugging Face Spaces (Free Docker Space)

If you want less aggressive idle sleep than Render's 15-minute spin-down:
1. Create a new **Docker** Space on Hugging Face (`README.md` SDK: `docker`, `app_port: 7860`).
2. Copy `Dockerfile.backend` as `Dockerfile`, copy `.dockerignore`, `backend/`, and `data/` into the Space repo, and set `RAAHI_CORS_ORIGIN_REGEX=https://.*\.vercel\.app` in Space Variables.

---

## Step 3: Deploy the Frontend (Vercel Free)

### Option A: Vercel Dashboard (GitHub Auto-Deploy)
1. Log in to **Vercel** -> **Add New...** -> **Project** -> import your GitHub repository.
2. Set **Root Directory** to `frontend`.
3. Under **Environment Variables**, add:
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-url>` *(recommended with Render Free so browser requests don't hit Vercel's serverless proxy timeout during Render's cold-start wake-up)*
   - `RAAHI_BACKEND_URL` = `https://<your-render-url>` *(also keeps Next.js `/api/*` rewrite pointed to your backend)*
   - *(Optional for Google Sign-In)* `NEXT_PUBLIC_GOOGLE_CLIENT_ID` = `<your Google OAuth Web Client ID>` *(make sure your live Vercel URL e.g. `https://<your-app>.vercel.app` is added to Authorized JavaScript origins in Google Cloud Console)*
4. Click **Deploy**.
   - After deploy, open your Vercel URL (`https://<your-app>.vercel.app`) — if you use a custom domain later, add it to `RAAHI_CORS_ORIGINS` on Render.

### Option B: Vercel CLI (Already Installed Locally)
From `frontend/`:
```bash
cd frontend
vercel login
vercel env add NEXT_PUBLIC_API_URL production
vercel env add RAAHI_BACKEND_URL production
vercel --prod
```

---

## Free-Tier Notes (Important for Live Demo / Viva)

- **Cold Starts (Render Free):** After ~15 minutes with zero traffic, Render sleeps the backend; the very first API request takes ~30–50 seconds to wake up. Open your live site 1 minute before your viva/demo so the backend is warm.
- **SQLite Persistence:** Free cloud web containers reset their local filesystem on redeploy or sleep/restart. On every startup, Raahi automatically recreates SQLite tables and loads all places from `data/places.csv` and `data/curated/*.json`; **Launch Pre-Loaded Demo Trip** creates a complete sample itinerary + budget expenses in one click.
