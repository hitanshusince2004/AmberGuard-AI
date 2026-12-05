# AmberGuard AI — Deployment & Local Operations Guide

AmberGuard AI separates its stateless **React + Vite static frontend** from its **FastAPI + SQLite procurement backend** and local **FastMCP `stdio` server**.

---

## 1. Included Deployment Blueprints

| Component | Target Platform | Included Config File | Notes |
|---|---|---|---|
| **Backend API** | Render (or Railway / Fly.io Docker) | [backend/Dockerfile](../backend/Dockerfile), [render.yaml](../render.yaml) | Runs `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` with health probe at `/api/v1/health`. |
| **Frontend UI** | Vercel (or Cloudflare Pages / Netlify) | [frontend/vercel.json](../frontend/vercel.json) | Builds static Vite bundle (`npm run build -> dist`) and rewrites SPA routes (`/overview`, `/bid-intelligence`, etc.) to `/index.html`. |

---

## 2. Cloud Hosting Configuration

### A. Backend on Render (Free / Starter Blueprint)

1. Connect the GitHub repository in Render and deploy via **`render.yaml`** (`rootDir: backend`, `runtime: docker`).
2. Configure environment variables in Render Dashboard:
   - `AMBERGUARD_ENV=production`
   - `AMBERGUARD_CORS_ORIGINS=https://<your-vercel-domain>.vercel.app` (comma-separated, no trailing slash)
   - `AMBERGUARD_SQLITE_PATH=/tmp/amberguard/amberguard.db` (or `/data/amberguard/amberguard.db` if using a persistent disk)
   - `AMBERGUARD_UPLOAD_DIR=/tmp/amberguard/uploads` (or `/data/amberguard/uploads`)
   - `OPENAI_API_KEY=` *(optional; leave empty for deterministic offline extraction with `$0` API spend)*
3. Verify deployment health at `https://<your-render-service>.onrender.com/api/v1/health`.

> [!WARNING]
> **Ephemeral Filesystem Caveat on Free Containers:** Render Free web services use ephemeral storage and sleep after inactivity. Any uploaded documents or workflow runs in `/tmp` reset on container restart (users can click **Load Sample Switchgear Package** in the UI or re-upload documents in seconds). For persistent SQLite + uploads across restarts, upgrade to a paid persistent disk (`plan: starter`, mount `/data/amberguard`) or migrate SQLite to PostgreSQL.

### B. Frontend on Vercel

1. Import the repository into Vercel with **Root Directory** set to `frontend`.
2. Ensure Vercel picks up `frontend/vercel.json` for SPA route rewrites.
3. Set build environment variable:
   - `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`
4. Deploy, then add your live Vercel `https://...` URL back into the Render backend's `AMBERGUARD_CORS_ORIGINS` variable and restart the backend service.

---

## 3. MCP Server Deployment Constraint (`stdio` vs `streamable-http`)

- **Local Agent Hosts (`stdio`):** Claude Desktop, Cursor, or local FastMCP clients connect directly to the local Python process:
  ```bash
  # From <REPO_ROOT>/backend
  python -m app.mcp.server
  ```
- **HTTP Transport Mode (`streamable-http`):** `backend/app/mcp/server.py` also accepts `--transport streamable-http --host 0.0.0.0 --port 8001` for containerized MCP sidecar deployments sharing the backend SQLite volume.
- **Note on `/api/v1/mcp/tools`:** The frontend **MCP Integration** page dynamically inspects `mcp.list_tools()` from the backend FastAPI process and displays the exact tool schemas plus connection string derived from `REPO_ROOT`. On Linux containers, invoke `python -m app.mcp.server` directly rather than Windows `.venv\Scripts\python.exe`.

---

## 4. Guaranteed Clean Local Reproduction (Fastest Judge Walkthrough)

### Prerequisites
- Python `>= 3.10` (`3.10.10` verified), Node.js `>= 20` (`v22.15.0` verified)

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

Open **`http://127.0.0.1:5173`**, click **Launch Workspace**, select **Documents**, click **Load Sample Switchgear Package**, and click **Run Complete Procurement Analysis** (`workflow` executes end-to-end across Bolt, Atlas, Chrono, Decision Engine, and Human Review).
