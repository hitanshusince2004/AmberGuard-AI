# AmberGuard AI — Deployment & Local Operations Guide

AmberGuard AI separates its stateless **React + Vite static frontend** from its **FastAPI + SQLite procurement backend** and local **FastMCP `stdio` server**.

---

## 1. Included Deployment Blueprints

| Component | Target Platform | Included Config File | Notes |
|---|---|---|---|
| **Backend API** | Render (or Railway / Fly.io Docker) | [backend/Dockerfile](../backend/Dockerfile), [render.yaml](../render.yaml), [.dockerignore](../.dockerignore) | Builds from repo root context so `/app/data/synthetic/dc_switchgear_pkg` is bundled cleanly; runs `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` with health check `/api/v1/health`. |
| **Frontend UI** | Vercel (or Cloudflare Pages / Netlify) | [frontend/vercel.json](../frontend/vercel.json) | Builds static Vite bundle (`npm run build -> dist`) and rewrites SPA routes (`/overview`, `/bid-intelligence`, `/human-review`, etc.) to `/index.html`. |

---

## 2. Cloud Hosting Configuration (Public Demo Mode)

### A. Backend on Render (Docker Blueprint)

1. Connect the public GitHub repository (`https://github.com/hitanshusince2004/AmberGuard-AI`) in Render -> **New Blueprint Instance** using root **[`render.yaml`](../render.yaml)**.
   - Note: `render.yaml` builds from the **repository root** (`dockerfilePath: backend/Dockerfile`) without `rootDir: backend`, allowing `backend/Dockerfile` to copy both `backend/` and `data/synthetic/dc_switchgear_pkg` into `/app/data/synthetic/dc_switchgear_pkg`.
2. Verify these environment variables in Render Dashboard:
   - `AMBERGUARD_ENV=production`
   - `AMBERGUARD_PUBLIC_DEMO_MODE=true` *(restricts anonymous public users to loading/running only synthetic project `dc-ph2-swg-2026` and disables arbitrary custom file uploads & review writes)*
   - `AMBERGUARD_PUBLIC_DEMO_PROJECT_ID=dc-ph2-swg-2026`
   - `AMBERGUARD_DEMO_WRITE_TOKEN=` *(optional maintainer secret sent via `X-AmberGuard-Admin-Token` header if write testing is ever needed)*
   - `AMBERGUARD_CORS_ORIGINS=https://<your-vercel-app>.vercel.app` *(exact frontend origin, comma-separated, no trailing slash)*
   - `AMBERGUARD_SQLITE_PATH=/tmp/amberguard/amberguard.db`
   - `AMBERGUARD_UPLOAD_DIR=/tmp/amberguard/uploads`
   - `AMBERGUARD_DATA_DIR=/app/data`
   - **Keep `OPENAI_API_KEY` unset** on the public demo so external LLM spend stays `$0.00` and extraction runs purely in `"deterministic_structural"` mode.
3. Verify deployment health at `https://<your-render-service>.onrender.com/api/v1/health` (`status: "ok"`, `public_demo_mode: true`, `extraction_mode: "deterministic_structural"`).

To test the container image locally on a host with Docker installed:
```bash
# Always run from <REPO_ROOT> so synthetic data is inside build context
docker build -f backend/Dockerfile -t amberguard-backend .
docker run -p 8000:8000 -e AMBERGUARD_CORS_ORIGINS=http://127.0.0.1:5173 amberguard-backend
```

> [!WARNING]
> **Ephemeral Filesystem Caveat on Free Containers:** Render Free web services use ephemeral `/tmp` storage and spin down after inactivity. Any ingested sample runs reset after cold restart—visitors can click **Load Sample Switchgear Package** to re-ingest the bundled synthetic PDFs in under a second. Never upload confidential procurement files to a public hackathon instance.

### B. Frontend on Vercel

1. Import the repository into Vercel with **Root Directory** set to `frontend`.
2. Ensure Vercel detects **Vite** and [`frontend/vercel.json`](../frontend/vercel.json) SPA route rewrites (`/(.*) -> /index.html`).
3. Set Vercel environment variable:
   - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com` *(no trailing slash)*
4. Deploy, copy your exact Vercel URL (`https://...vercel.app`), update `AMBERGUARD_CORS_ORIGINS` on Render to match that exact origin, and trigger a backend redeploy/restart.

---

## 3. MCP Server Deployment Constraint (`stdio` vs `streamable-http`)

- **Local Agent Hosts (`stdio`):** Claude Desktop, Cursor, or local FastMCP clients connect directly to the local Python process:
  ```bash
  # From <REPO_ROOT>/backend
  python -m app.mcp.server
  ```
- **HTTP Transport Mode (`streamable-http`):** `backend/app/mcp/server.py` also accepts `--transport streamable-http --host 0.0.0.0 --port 8001` for containerized MCP sidecar deployments sharing the backend SQLite volume.

---

## 4. Clean-Clone Local Reproduction (Windows / macOS / Linux)

`.gitattributes` enforces binary preservation (`*.pdf binary`, `*.xlsx binary`) so clean clones preserve exact ReportLab XREF offsets across all OS line-ending configurations.

### Prerequisites
- Python `>= 3.10` (`3.10.10` verified), Node.js `>= 20`

### Backend Setup & Run (Terminal 1)

```powershell
# Windows PowerShell
Copy-Item .env.example backend\.env -Force
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# Linux / macOS
cp .env.example backend/.env
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend Setup & Run (Terminal 2)

```powershell
# Windows PowerShell
cd frontend
"VITE_API_BASE_URL=http://127.0.0.1:8000" | Set-Content .env
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open **`http://127.0.0.1:5173`**, click **Launch Workspace**, open **Documents**, click **Load Sample Switchgear Data**, and click **Run Complete Analysis**.
