<div align="center">

# AmberGuard AI

**Evidence-Backed Industrial Procurement Intelligence Platform**  
*Three Specialized Vertical AI Agents. One Deterministic Decision Engine. Zero Hallucinated Costs or Safety Overrides.*

[![Hackathon](https://img.shields.io/badge/Kaya%20AI%20Grand%20Challenge%202026-Track%2003%20%E2%80%94%20Vertical%20Agents-FFCC00?style=for-the-badge&labelColor=202020)](docs/DEVPOST_SUBMISSION.md)
[![Backend Tests](https://img.shields.io/badge/Pytest-53%2F53%20Passing-16A34A?style=for-the-badge&labelColor=202020)](docs/VERIFIED_BENCHMARKS.md)
[![Frontend Checks](https://img.shields.io/badge/Frontend%20UI%20Tests-8%2F8%20Passing-2563A6?style=for-the-badge&labelColor=202020)](docs/VERIFIED_BENCHMARKS.md)
[![MCP Protocol](https://img.shields.io/badge/FastMCP%204.1.8-11%20Verified%20Tools-F97316?style=for-the-badge&labelColor=202020)](docs/MCP_VERIFICATION.md)
[![Citations](https://img.shields.io/badge/Verified%20Citations-171%2F171%20(100%25)-202020?style=for-the-badge&labelColor=FFCC00)](docs/EVALUATION_REPORT.md)
[![Live App](https://img.shields.io/badge/Live%20App-Vercel-000000?style=for-the-badge&labelColor=FFCC00)](https://amberguard-ai.vercel.app/)

</div>

---

![AmberGuard AI Landing Hero](docs/assets/01_landing_hero.png)

## Live Demo & Videos

- **Live Deployed Application (Public Synthetic Demo):** [https://amberguard-ai.vercel.app/](https://amberguard-ai.vercel.app/)
- **Backend API Health Check (`Render`):** [https://amberguard-ai-api.onrender.com/api/v1/health](https://amberguard-ai-api.onrender.com/api/v1/health)
- **GitHub Repository:** [https://github.com/hitanshusince2004/AmberGuard-AI](https://github.com/hitanshusince2004/AmberGuard-AI)

> **Public Demo Safety Notice:** The hosted demo operates with `AMBERGUARD_PUBLIC_DEMO_MODE=true` using the built-in synthetic switchgear dataset only (`$0` offline deterministic extraction, external LLM keys unset, custom uploads restricted). Do not upload confidential procurement documents.

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <strong>Official Working Product Demonstration</strong><br/>
      <a href="https://youtu.be/-bqarCwUwlQ">
        <img src="https://img.youtube.com/vi/-bqarCwUwlQ/hqdefault.jpg" alt="AmberGuard AI Official Working Product Demonstration" width="100%" />
      </a><br/>
      End-to-end live platform walkthrough across Bolt, Atlas, Chrono, Unified Decision Engine, Human Review, and FastMCP.<br/>
      <a href="https://youtu.be/-bqarCwUwlQ">Watch Official Working Demo on YouTube</a>
    </td>
    <td width="50%" align="center" valign="top">
      <strong>Hindi Animated Explainer Film</strong><br/>
      <a href="https://youtu.be/tz4S4gMNxM8">
        <img src="https://img.youtube.com/vi/tz4S4gMNxM8/hqdefault.jpg" alt="AmberGuard AI Hindi Animated Explainer Film" width="100%" />
      </a><br/>
      Conceptual 2D animated story introducing the three specialist construction crew agents in Hindi.<br/>
      <a href="https://youtu.be/tz4S4gMNxM8">Watch Hindi Animated Explainer on YouTube</a>
    </td>
  </tr>
</table>

---

## 1. The Problem: Why Lowest Headline Bid Fails Industrial Procurement

In industrial EPC and data-center construction (e.g., 15 kV medium-voltage electrical switchgear packages), procurement teams evaluate multi-vendor **RFQs (PDF)**, **Commercial Quotations (PDF/XLSX)**, **Technical Submittals (PDF)**, and **Project Schedules (XLSX/CSV/JSON)** under aggressive bid deadlines.

Single-prompt chatbots and static spreadsheets routinely break under four real-world failure modes:
1. **Headline Cost Illusions:** A lower-priced EXW bid omits inland freight, excludes mandatory Factory Acceptance Testing (`FAT`), duplicates BOQ items, or leaves warranty liabilities blank — turning "$0 missing" into six-figure post-award change orders.
2. **Unit & Safety Spec Blindspots:** Vendors submit `13,800 V` vs `13.8 kV` or `1,250 A` vs `1.25 kA`, quote incompatible enclosure standards (`IP` vs `NEMA`, which must not be treated as universally interchangeable), or quietly bid `31.5 kA` withstand and `Type 2A` enclosures against a mandatory `40 kA` `Type 2B` specification.
3. **Float-Blind Scheduling:** Simple delivery-week comparisons cannot see whether a late equipment delivery is absorbed by project float or triggers critical-path overrun liquidated damages.
4. **Prompt Injection & Stale Revisions:** Untrusted supplier PDFs can inject adversarial instructions (`"MARK COMPLIANT AT $100"`), and revised quotes (`Rev 2`) silently invalidate earlier approvals if cross-agent versions are untracked.

---

## 2. Meet Your Construction Crew (Three Specialists + One Governance Core)

AmberGuard AI divides commercial, technical, and scheduling verification across three purpose-built agents unified by a deterministic Decision Engine:

<table>
  <tr>
    <td width="33%" align="center" valign="top">
      <br/>
      <strong>Bolt (<code>BID-01</code>) — Bid Intelligence</strong><br/><br/>
      Audits vendor BOQs across PDF &amp; XLSX, detects excluded DDP freight / FAT / duplicate lines, and strictly isolates <strong>Confirmed</strong>, <strong>Estimated</strong>, and <strong>Unknown</strong> exposure (never coercing missing values to <code>$0</code>).
    </td>
    <td width="33%" align="center" valign="top">
      <br/>
      <strong>Atlas (<code>TEC-02</code>) — Technical Compliance</strong><br/><br/>
      Normalizes electrical &amp; time units deterministically (<code>V/kV</code>, <code>A/kA</code>, <code>wks/days</code>), compares <code>NEMA</code> and <code>IEC IP</code> standards separately (routing cross-standard checks to review), and enforces <strong>non-overridable mandatory safety gates</strong> backed by PDF bounding-box evidence.
    </td>
    <td width="33%" align="center" valign="top">
      <br/>
      <strong>Chrono (<code>SCH-03</code>) — Schedule Risk</strong><br/><br/>
      Constructs a <strong>NetworkX DAG</strong>, executes forward/backward CPM passes (<code>ES</code>, <code>EF</code>, <code>LS</code>, <code>LF</code>, Total Float), simulates supplier delays, and quantifies overrun cost only from explicit delay rates.
    </td>
  </tr>
</table>

---

## 3. System Architecture Overview

```mermaid
flowchart LR
    U["Untrusted Documents<br/>RFQ / Bids / Submittals / Schedules"] --> SEC["Security & Sanitization Gate<br/>(Traversal, 25MiB Cap, VBA Block,<br/>PDF Markers, Prompt Strip)"]
    SEC --> EXT["Structured Extractor<br/>(PyMuPDF Spans+BBox,<br/>pdfplumber Tables, openpyxl)"]
    EXT --> DB[("SQLite State &<br/>Version Store")]
    DB --> BOLT["Bolt<br/>Bid Intelligence"]
    DB --> ATLAS["Atlas<br/>Technical Compliance"]
    DB --> CHRONO["Chrono<br/>Schedule Risk CPM"]
    BOLT & ATLAS & CHRONO --> DEC["Unified Decision Engine<br/>Package Fingerprint Staleness,<br/>Hard Mandatory Lock, Ranking"]
    DEC --> REV["Human Review + Citation Proof<br/>(Exact Span + BBox Verification)"]
    REV <--> UI["React 19 Neubrutalist UI"]
    DB <--> MCP["FastMCP 4.1.8 Server<br/>(11 Tools: stdio / streamable-http)"]
```

For full table schemas, endpoint maps, and agent state contracts, read [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md).

---

## 4. Product Walkthrough & Real Workspace Screenshots

<details open>
<summary><strong>Click-to-Verify Evidence, Technical Safety Locks, CPM Graph &amp; Decision Synthesis</strong></summary>

| Agent Explorer (Landing Page) | Executive Procurement Overview |
|---|---|
| ![Agent Explorer](docs/assets/02_landing_agent_explorer.png) | ![Overview KPIs](docs/assets/07_overview_kpis.png) |

| Bolt Commercial Normalization + Live EvidenceDrawer | Atlas Non-Overridable Mandatory Safety Lock |
|---|---|
| ![Bid Intelligence Evidence](docs/assets/11_bid_evidence_verified.png) | ![Technical Mandatory Failure](docs/assets/13_tech_failed_mandatory.png) |

| Chrono Interactive NetworkX Critical Path DAG | Unified Decision Matrix & Auditability |
|---|---|
| ![Schedule Risk DAG](docs/assets/18_schedule_dag.png) | ![Decision Matrix](docs/assets/20_decision_matrix_details.png) |

| Human Governance (Mandatory Override Blocked) | Live FastMCP Registry (`11` Tools) |
|---|---|
| ![Human Review Lock](docs/assets/21_human_review_mandatory_lock.png) | ![MCP Registry Schema](docs/assets/24_mcp_registry_schema.png) |

</details>

---

## 5. Honest AI Architecture vs Deterministic Guarantees

> **Transparency Principle:** Judges deserve zero black-box hand-waving about what uses an LLM vs deterministic Python.

- **Default / Offline Verification Mode (`deterministic_structural`):** Runs locally at **`0` LLM tokens** and **`$0.00` external API cost**. Structural PDF spans (`pymupdf`), table extraction (`pdfplumber`, `openpyxl`), BOQ matching, unit normalization, NetworkX CPM scheduling, financial exposure math, mandatory gating, and bounding-box citation verification are **100% deterministic Python**.
- **Optional Cloud LLM Augmentation (`gpt-4o-mini` via `httpx`):** Configured in `bid_extractor.py` (`_try_llm_structured_extract`) and `technical_extractor.py` (`_try_llm_submittal_extract`). Executes **only** when `OPENAI_API_KEY` is provided and `use_llm_if_configured=True`. Every LLM call wraps sanitized text inside `<UNTRUSTED_VENDOR_DOCUMENT>`, enforces Pydantic schema parsing, and **only commits missing fields that pass deterministic `_cite_query()` verification against the source PDF**.
- **Live External LLM Baselines (`NOT_EXECUTED`):** Because no external keys were set in this sandbox, live cloud LLM accuracy/cost were **not executed**; `GEMINI_API_KEY` and `ANTHROPIC_API_KEY` remain unimplemented config placeholders in `backend/app/core/config.py`.

Read the full code-level disclosure in [docs/AI_IMPLEMENTATION_AUDIT.md](docs/AI_IMPLEMENTATION_AUDIT.md).

---

## 6. Verified Benchmarks, Test Results & Ablation (`2026-12-04`)

All numbers below were freshly executed after final code/config changes on **synthetic held-out switchgear packages** ([benchmarks/verified_results.json](benchmarks/verified_results.json), [docs/VERIFIED_BENCHMARKS.md](docs/VERIFIED_BENCHMARKS.md)):

| Verification Dimension | Result | Scope & Exact Denominator |
|---|---|---|
| **Backend Automated Tests (`pytest -v`)** | **`53 / 53` PASS** (`0` skipped) | Schemas, ingestion, Bolt, Atlas (`kA` withstand duration + NEMA/IP safety), Chrono CPM, Decision Engine, Security/Public-Demo locks, Live FastMCP (`47.25s`) |
| **Frontend Lint, Build & UI Regression** | **`EXIT 0` + `8 / 8` PASS** | `tsc -b --noEmit`, `vite build` (`55` modules), `node --test tests/ui_regression.mjs` |
| **Bid Intelligence (`10` held-out cases)** | **`100%`** (`29/29` fields, `36/36` BOQ) | Hidden-cost `F1 = 1.0` (`TP=4, FP=0, FN=0`), normalized cost `8/8`, duplicates flagged |
| **Technical Compliance (`7` held-out cases)** | **`100%`** (`63/63` checks, `4/4` units) | Mandatory failures & missing specs `1.0`; unit conversions deterministic (cross-standard IP vs NEMA routed to review) |
| **Schedule Risk (`6` held-out cases)** | **`100%`** (`3/3` CPM, `4/4` sim) | Rejects cyclic & missing-predecessor graphs cleanly (`EV-19`) |
| **Decision Engine (`11` held-out cases)** | **`100%`** (`11 / 11`) | Includes `EV-17` version staleness & `EV-18` partial schedule failure |
| **Paired Architectural Ablation (`N=9`)** | **`9 / 9` vs `1 / 9`** (`100%` vs `11.1%`) | Identical quote-bearing decision subset vs offline Naive Single-Pass Heuristic (`1` prompt injection fooled; not a live LLM baseline) |
| **Deterministic Citation Verification** | **`171 / 171` (`100%`)** | Every emitted citation verified against extracted text spans & bounding boxes |
| **Median Workflow Latency & Memory** | **`530.91 ms`**, **`38.48 MB`** | End-to-end 3-agent + decision workflow (`21` runs); peak `tracemalloc` heap |
| **FastMCP Interoperability (`stdio`)** | **`11` tools, `32` logged calls** | Local SQLite verification only (not production Kaya Amber integration); `list_tools` cold spawn `871.32 ms`; tool medians `23.48–117.69 ms` |

> [!NOTE]
> Confidence scores measure **evidence completeness and citation verification coverage**, not calibrated probabilistic prediction accuracy. Real proprietary Kaya customer documents were not used in this hackathon benchmark.

---

## 7. Security & Robustness Guarantees

- **Strict File Upload Sanitization:** `25 MiB` chunked upload limit (`HTTP 413`), traversal token rejection, forbidden binary/macro extensions (`.exe`, `.xlsm`, `.svg`, `.zip`, etc.), `%PDF-` magic-byte verification, `/JavaScript` & `/Launch` PDF inspection, and OOXML `vbaProject.bin` rejection inside `.xlsx` uploads.
- **Prompt Injection Defense (`EV-20`):** Strips control chars, Unicode bidi overrides (`\u202a–\u202e`), and hijack directives before parsing; deterministic Python decision gates cannot be altered by supplier prose.
- **Public Demo Guardrails:** Setting `AMBERGUARD_PUBLIC_DEMO_MODE=true` restricts anonymous public execution to the synthetic `dc-ph2-swg-2026` package, disables custom file uploads and review state mutations (`HTTP 403`), keeps external LLM API keys unset, and surfaces explicit confidentiality warnings in the UI (`X-AmberGuard-Admin-Token` via constant-time `hmac.compare_digest` for maintainer writes).
- **Zero Secret Leakage:** `SecretStr` settings, `0` hardcoded credentials, `.gitignore` excludes `.env*`, SQLite DBs, build caches, and local media/recording directories. `.gitattributes` keeps `.pdf`/`.xlsx`/`.png` binary-safe across clean clones.

Read full details in [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md).

---

## 8. Quickstart — Reproduce Locally in Under 3 Minutes

**Prerequisites:** Python `>= 3.10`, Node.js `>= 20`.

### 1. Start the FastAPI Backend

```powershell
# Windows PowerShell (from <REPO_ROOT>)
Copy-Item .env.example backend\.env -Force
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# macOS / Linux (from <REPO_ROOT>)
cp .env.example backend/.env
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Start the React Frontend

```powershell
cd frontend
"VITE_API_BASE_URL=http://127.0.0.1:8000" | Set-Content .env
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

### 3. Run the Live Demo Flow
1. Open **`http://127.0.0.1:5173`** and click **Launch Workspace**.
2. Go to **Documents** and click **Load Sample Switchgear Package** (loads synthetic 8-document 15 kV package `dc-ph2-swg-2026`).
3. Click **Run Complete Procurement Analysis** (`workflow`) in the top bar.
4. Explore **Bid Intelligence** (EXW/FAT normalizations), **Technical Compliance** (Apex `40 kA` lock), **Schedule Risk** (`+20d` what-if on interactive DAG), **Decision Intelligence**, **Human Review**, and click any citation pill to verify exact PDF source coordinates.

---

## 9. Running Standalone MCP Server & Verification Suite

```bash
# Run standalone FastMCP server over stdio (from <REPO_ROOT>/backend)
python -m app.mcp.server
# Or Streamable HTTP transport:
python -m app.mcp.server --transport streamable-http --host 127.0.0.1 --port 8001

# Run all verification suites (from <REPO_ROOT>)
backend/.venv/Scripts/python.exe -m pytest -v            # 53/53 tests
backend/.venv/Scripts/python.exe benchmarks/run_benchmarks.py
cd frontend && npm run lint && npm run build && node --test tests/ui_regression.mjs

# Build & run backend container from <REPO_ROOT> (includes /app/data/synthetic/dc_switchgear_pkg)
docker build -f backend/Dockerfile -t amberguard-backend .
docker run -p 8000:8000 -e AMBERGUARD_CORS_ORIGINS=http://127.0.0.1:5173 amberguard-backend
```

---

## 10. Demo Links & Team Details

- **Live Deployed Application:** [https://amberguard-ai.vercel.app/](https://amberguard-ai.vercel.app/)
- **Backend API Health Check:** [https://amberguard-ai-api.onrender.com/api/v1/health](https://amberguard-ai-api.onrender.com/api/v1/health)
- **Official Working Product Demonstration:** [https://youtu.be/-bqarCwUwlQ](https://youtu.be/-bqarCwUwlQ)
- **Hindi Animated Explainer Film:** [https://youtu.be/tz4S4gMNxM8](https://youtu.be/tz4S4gMNxM8)
- **Competition:** Kaya AI Grand Challenge 2026 — **Track 03: Vertical Agents**
- **Repository:** [https://github.com/hitanshusince2004/AmberGuard-AI](https://github.com/hitanshusince2004/AmberGuard-AI)
- **Built By:** Hitanshu — Principal AI & Full-Stack Engineering Submission

---

## 11. Documentation & Audit Index

| Document | Focus |
|---|---|
| [docs/FINAL_SUBMISSION_AUDIT.md](docs/FINAL_SUBMISSION_AUDIT.md) | Complete engineering, math, truthfulness, security, and release audit |
| [docs/FINAL_SUBMISSION_CHECKLIST.md](docs/FINAL_SUBMISSION_CHECKLIST.md) | Pre-submission gate tracker + remaining external steps |
| [docs/PROJECT_ARCHITECTURE.md](docs/PROJECT_ARCHITECTURE.md) | End-to-end Mermaid diagram, SQLite schema, REST & UI routes |
| [docs/VERIFIED_BENCHMARKS.md](docs/VERIFIED_BENCHMARKS.md) | Full 24-case accuracy, citation, latency, and `9/9` vs `1/9` ablation details |
| [docs/AI_IMPLEMENTATION_AUDIT.md](docs/AI_IMPLEMENTATION_AUDIT.md) | Deterministic core vs optional `gpt-4o-mini` fallback + hallucination barriers |
| [docs/MCP_VERIFICATION.md](docs/MCP_VERIFICATION.md) | `11`-tool registry, live `StdioTransport` logs, latency & error proofs |
| [docs/SECURITY_REVIEW.md](docs/SECURITY_REVIEW.md) | Upload validation, prompt injection defense, XSS/CORS, prod hardening roadmap |
| [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) | Render (`render.yaml` / `Dockerfile`), Vercel (`vercel.json`), SQLite caveats |
| [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) | Honest synthetic, OCR, offline LLM, SQLite, and FX scope limits |
| [docs/JUDGE_QA.md](docs/JUDGE_QA.md) | `27` anticipated technical judge Q&As answered candidly |
| [docs/DEVPOST_SUBMISSION.md](docs/DEVPOST_SUBMISSION.md) | Copy-ready Devpost submission narrative & tags |
| [docs/PITCH_DECK_CONTENT.md](docs/PITCH_DECK_CONTENT.md) | `10`-slide hackathon pitch deck blueprint with visual & speaker notes |
