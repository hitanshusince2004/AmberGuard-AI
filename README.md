# AmberGuard AI

Evidence-backed procurement intelligence system built for the **Kaya AI Grand Challenge 2026 — Track 03 (Vertical Agents)**.

> **Current Stage:** Phase 6 — Enterprise SaaS Multi-Page Frontend Redesign backed by the complete **Unified Procurement Decision Engine**, **Multi-Agent Workflow Orchestrator**, **Human Review & Audit Trail**, and **FastMCP Interoperability** integrating Bid Intelligence, Technical Compliance, and Schedule Risk Intelligence.

## Architecture Overview

AmberGuard AI connects three specialist procurement agents (**Bid Intelligence**, **Technical Compliance**, and **Schedule Risk**) into a deterministic **Unified Decision Engine** through **FastAPI** and **FastMCP**, backed by verifiable citations, bounding boxes, document versioning, staleness detection, and human review governance.

### Mandatory Engineering Invariants
- Never hardcode results based on vendor names or IDs.
- Never fabricate missing values, prices, specifications, delay costs, or citations.
- Never double-count financial risks or treat missing costs / unknown daily delay costs as `$0`.
- Default compliance state is strictly `UNKNOWN`; missing specs never auto-pass.
- Mandatory technical failures or unverified mandatory requirements block automatic vendor recommendations and cannot be overridden by lower prices, faster delivery, or arbitrary reviewer approval.
- Detect stale specialist runs automatically whenever newer document revisions (`v2`, etc.) or verified human corrections invalidate prior analyses.
- Derive schedule float, critical path, and downstream slip deterministically from the NetworkX dependency graph (forward/backward CPM pass).
- Treat all uploaded documents as untrusted input data (`untrusted_data=True`), never executable instructions.

## Repository Layout

```text
amberguard-ai/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── bid_intelligence.py      # Bid Intelligence Agent + verified review adjustments
│   │   │   ├── technical_compliance.py  # Technical Compliance Agent + mandatory gating
│   │   │   ├── schedule_risk.py         # NetworkX CPM Schedule Risk Agent
│   │   │   ├── decision_engine.py       # Phase 5 Unified Decision Engine & staleness check
│   │   │   └── workflow.py              # Phase 5 Multi-Agent Workflow Orchestrator & audit logs
│   │   ├── api/routes/
│   │   │   ├── health.py                # Health endpoint
│   │   │   ├── documents.py             # Versioned upload, extraction & citation verification
│   │   │   ├── bid_intelligence.py      # Bid analysis execution & sample ingestion
│   │   │   ├── technical_compliance.py  # Technical compliance & integrated evaluation
│   │   │   ├── schedule_risk.py         # Schedule CPM analysis, what-if simulator & sample load
│   │   │   └── decision.py              # Phase 5 Workflow, Decision Engine, Reviews, Audit, MCP list
│   │   ├── core/                        # Config, SQLite persistence + migrations, security validation
│   │   ├── mcp/server.py                # FastMCP server (all 5 canonical tools + legacy aliases)
│   │   ├── schemas/                     # Shared Pydantic contracts (incl. decision.py)
│   │   └── services/
│   │       ├── pdf_extractor.py         # PyMuPDF + pdfplumber + OpenPyXL + CSV/JSON extraction
│   │       ├── evidence_verifier.py     # Deterministic page, text, and bbox citation verifier
│   │       ├── bid_extractor.py         # Structured RFQ & quotation extraction
│   │       ├── unit_normalizer.py       # Deterministic engineering unit normalization
│   │       ├── technical_extractor.py   # RFQ spec & technical submittal claim extraction
│   │       ├── schedule_parser.py       # Multi-format schedule ingestion (XLSX, CSV, JSON)
│   │       ├── schedule_cpm.py          # NetworkX DAG validation, CPM pass & delay simulation
│   │       ├── human_review.py          # Evidence-verified human review & policy enforcement
│   │       └── storage.py               # SQLite, document versioning, fingerprints, reviews & audit logs
│   ├── scripts/generate_dataset.py
│   ├── tests/
│   ├── pyproject.toml
│   └── requirements.txt
├── data/
│   ├── synthetic/dc_switchgear_pkg/     # RFQ PDF, 3 vendor quotations & submittals, XLSX schedule
│   └── ground_truth/dc_switchgear_pkg/  # Separate ground-truth JSON fixtures
└── frontend/
    └── src/
        ├── App.tsx                      # Multi-route SaaS state store, workflow actions & drawer host
        ├── lib/
        │   ├── api.ts                   # Typed FastAPI client covering Phase 1–5 endpoints
        │   └── router.ts                # 9-route client URL router (pushState + popstate + hash)
        ├── pages/                       # OverviewPage, DocumentsPage, BidIntelligencePage,
        │                                # TechnicalCompliancePage, ScheduleRiskPage,
        │                                # DecisionIntelligencePage, HumanReviewPage,
        │                                # AuditTrailPage, McpIntegrationPage
        └── components/
            ├── layout/AppShell.tsx      # Collapsible sidebar, sticky navbar, project & CTA controls
            ├── ui/                      # Button, Card, StatTile, StatusBadge, FormControls, Overlays,
            │                            # FeedbackStates, Icons
            ├── EvidenceDrawer.tsx       # Split-screen PDF bbox + quote verifier & spreadsheet drawer
            └── ScheduleDependencyGraph.tsx # Interactive pan/zoom NetworkX CPM DAG + Timeline view
```

## Local Setup & Commands

```powershell
# Backend tests (all phases including FastMCP client interoperability)
cd d:\Hackthons(Devpost)\amberguard-ai\backend
.\.venv\Scripts\python.exe -m pytest -v

# Start FastAPI backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload

# Frontend checks & dev server (new terminal)
cd d:\Hackthons(Devpost)\amberguard-ai\frontend
npm run lint
npm run build
npm run dev
```

## Phase 5 API Endpoints
- `POST /api/v1/projects/{project_id}/workflow/run` — Execute full end-to-end pipeline (`Document Check -> Bid -> Technical -> Schedule -> Decision -> Review Queue`) with partial-failure isolation and audit logging.
- `GET /api/v1/projects/{project_id}/workflow/latest` — Retrieve latest persisted workflow run refreshed with live staleness verification.
- `POST /api/v1/projects/{project_id}/decision/evaluate` — Run Unified Decision Engine across persisted agent outputs (with optional `daily_delay_cost_usd`).
- `GET /api/v1/projects/{project_id}/decision/latest` — Evaluate current specialist outputs and detect stale documents/reviews live.
- `GET /api/v1/projects/{project_id}/reviews` & `POST /api/v1/projects/{project_id}/reviews` — Inspect review queue history, submit evidence-backed clarifications, enforce mandatory technical non-override policy, preserve originals, and trigger workflow recalculation.
- `GET /api/v1/projects/{project_id}/audit-logs` — Retrieve immutable chronological agent & reviewer audit logs.
- `GET /api/v1/mcp/tools` — Dynamically inspect registered FastMCP tools and connection settings.

## FastMCP Interoperability & Connection Instructions

AmberGuard AI exposes a standalone open **FastMCP** server (`app.mcp.server`) wired directly to the same SQLite database, document storage, and Python specialist agents as the FastAPI backend (zero simulated MCP responses and zero assumptions of proprietary Kaya APIs).

### Canonical Phase 5 MCP Tools
- `analyze_vendor_bids` — Normalize commercial landed costs and flag hidden costs/conflicts.
- `audit_technical_compliance` — Normalize engineering units and enforce mandatory technical gates.
- `analyze_schedule_risk` — Compute NetworkX CPM baseline/vendor delivery impacts and delay exposure.
- `generate_procurement_recommendation` — Validate run freshness/staleness and compute ranked procurement decision (`RECOMMENDED` or explicit `NO_RECOMMENDATION`).
- `retrieve_source_evidence` — Locate and deterministically verify document spans, tables, and bounding boxes.

### Launching & Connecting an MCP Client

**1. Stdio MCP Client Configuration (Claude Desktop / Cursor / FastMCP Client):**
```json
{
  "mcpServers": {
    "amberguard-ai": {
      "command": "d:\\Hackthons(Devpost)\\amberguard-ai\\backend\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.mcp.server"],
      "cwd": "d:\\Hackthons(Devpost)\\amberguard-ai\\backend"
    }
  }
}
```

**2. Standalone CLI / MCP Inspector Launch:**
```powershell
cd d:\Hackthons(Devpost)\amberguard-ai\backend
.\.venv\Scripts\python.exe -m app.mcp.server
```

**3. Programmatic Python FastMCP Client:**
```python
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

transport = StdioTransport(
    command=r"d:\Hackthons(Devpost)\amberguard-ai\backend\.venv\Scripts\python.exe",
    args=["-m", "app.mcp.server"],
    cwd=r"d:\Hackthons(Devpost)\amberguard-ai\backend",
)
async with Client(transport) as client:
    tools = await client.list_tools()
    rec = await client.call_tool(
        "generate_procurement_recommendation",
        {"project_id": "dc-ph2-swg-2026", "daily_delay_cost_usd": 20000.0},
    )
```

## Remaining Limitations
- **Offline Structural Extraction Mode:** Deterministic PDF/XLSX/CSV/JSON extraction, engineering unit conversion, NetworkX CPM, and Decision Engine scoring operate locally without external LLM API keys; optional OpenAI augmentation (`OPENAI_API_KEY`) was not exercised offline.
- **Searchable PDFs & Structured Schedules Only:** Image-only scanned PDFs are flagged (`is_searchable=False`) without OCR fallback.
- **Standalone Open MCP Integration:** FastMCP exposes open standard MCP tools for external agents/clients without claiming proprietary Kaya production API credentials.
