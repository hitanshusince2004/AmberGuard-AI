# AmberGuard AI — System Architecture & Data Contracts

## 1. End-to-End Multi-Agent Architecture

```mermaid
flowchart TD
    UI["React 19 + TypeScript Frontend<br/>(Neubrutalist Landing, 9 Workspace Views, EvidenceDrawer)"]
    API["FastAPI REST Layer (/api/v1/*)<br/>health, documents, bid-intelligence, technical-compliance,<br/>schedule-risk, decision, reviews, audit-logs, mcp/tools"]
    MCP["FastMCP 4.1.8 Server (app.mcp.server)<br/>11 Tools via stdio / streamable-http"]

    SEC["Security & Sanitization Gate<br/>(SAFE_ID, filename sanitize, 25 MiB cap,<br/>magic-byte PDF check, VBA macro block, prompt strip)"]
    EXT["Structured Extractor<br/>(PyMuPDF spans + bboxes, pdfplumber tables,<br/>openpyxl workbooks, CSV/JSON schedule parser)"]
    DB[("SQLite State Store (amberguard.db)<br/>projects, documents (v1..vN), agent_runs,<br/>workflow_runs, human_review_decisions, audit_logs")]

    BOLT["Bolt — Bid Intelligence Agent<br/>BOQ match, Incoterms/exclusions, Confirmed/Estimated/Unknown"]
    ATLAS["Atlas — Technical Compliance Agent<br/>Unit normalizer (V/kV, A/kA, wks; IP vs NEMA review), Mandatory gates"]
    CHRONO["Chrono — Schedule Risk Agent<br/>NetworkX DAG + CPM (ES, EF, LS, LF, Float) + Slip Sim"]

    DEC["Unified Decision Engine<br/>Package fingerprint staleness check,<br/>anti-double-counting exposure, mandatory hard lock, ranking"]
    REV["Human Review & Citation Verifier<br/>Exact span + bbox check, non-overridable locks,<br/>preserved originals, automatic recalculation"]

    UI <-->|HTTPS JSON| API
    MCP <-->|Shared Services| DB
    API --> SEC --> EXT --> DB
    DB --> BOLT & ATLAS & CHRONO
    BOLT & ATLAS & CHRONO --> DEC --> REV --> DB
```

---

## 2. Backend Module Layout (`backend/app/`)

| Layer | File | Core Responsibility |
|---|---|---|
| **App Entry** | `main.py` | FastAPI lifespan (`init_database`, upload dir init), restricted CORS (`GET`/`POST`), router mounting |
| **Config & Security** | `core/config.py`, `core/database.py`, `core/security.py` | Env settings (`SecretStr` API keys), SQLite schema & migrations, traversal/extension/macro/injection guards |
| **Ingestion & Storage** | `services/pdf_extractor.py`, `services/schedule_parser.py`, `services/storage.py` | Bounded streaming upload, PyMuPDF text spans + bboxes, pdfplumber tables, SHA-256 versioning, SQLite CRUD |
| **Specialist Agents** | `agents/bid_intelligence.py`, `agents/technical_compliance.py`, `agents/schedule_risk.py` | **Bolt** (commercial normalization), **Atlas** (compliance & unit gating), **Chrono** (NetworkX CPM & delay exposure) |
| **Domain Helpers** | `services/bid_extractor.py`, `services/technical_extractor.py`, `services/unit_normalizer.py`, `services/schedule_cpm.py` | Deterministic structural extractors + optional OpenAI `gpt-4o-mini` JSON fallback + CPM math |
| **Decision & Review** | `agents/decision_engine.py`, `agents/workflow.py`, `services/human_review.py`, `services/evidence_verifier.py` | Cross-agent package fingerprinting, partial-failure orchestration, mandatory lock enforcement, span+bbox proof |
| **API Routes** | `api/routes/health.py`, `documents.py`, `bid_intelligence.py`, `technical_compliance.py`, `schedule_risk.py`, `decision.py` | Pydantic-validated REST endpoints (`/api/v1/*`) |
| **MCP Server** | `mcp/server.py` | FastMCP server registering `11` schema-typed tools over `stdio` and `streamable-http` |

---

## 3. SQLite Schema (`backend/app/core/database.py`)

Seven normalized relational tables enforce referential integrity (`PRAGMA foreign_keys = ON`):
1. `projects` (`project_id PK`, `name`, `package_code`, `currency`, `created_at`)
2. `documents` (`document_id PK`, `project_id FK`, `vendor_id`, `vendor_name`, `document_type`, `sanitized_filename`, `sha256`, `document_version`, `is_active_version`, `supersedes_document_id`, `extracted_artifact_path`, `security_warnings_json`)
3. `bid_analysis_runs` (`run_id PK`, `project_id FK`, `rfq_document_id`, `status`, `result_json`)
4. `technical_compliance_runs` (`run_id PK`, `project_id FK`, `rfq_document_id`, `status`, `result_json`)
5. `schedule_risk_runs` (`run_id PK`, `project_id FK`, `schedule_document_id`, `status`, `result_json`)
6. `decision_runs` (`run_id PK`, `project_id FK`, `recommended_vendor_id`, `package_fingerprint`, `result_json`)
7. `workflow_runs`, `human_review_decisions`, `audit_logs` (workflow state, preserved `original_value_json` + `policy_block_reason`, immutable actor logs)

---

## 4. API & MCP Interfaces

- **Core HTTP Endpoints (`/api/v1`):**
  - `GET /health` & `GET /api/v1/health` — DB & storage readiness plus upload limits
  - `POST /api/v1/documents/upload`, `GET /api/v1/documents`, `GET /api/v1/documents/{document_id}`, `GET /api/v1/documents/{document_id}/extracted`, `POST /api/v1/evidence/verify`
  - `POST/GET /api/v1/projects/{project_id}/bid-intelligence/{analyze,latest}`
  - `POST/GET /api/v1/projects/{project_id}/technical-compliance/{analyze,latest}`
  - `POST/GET /api/v1/projects/{project_id}/schedule-risk/{analyze,latest}`
  - `POST/GET /api/v1/projects/{project_id}/workflow/{run,latest}` & `/workflow/runs/{workflow_id}`
  - `POST/GET /api/v1/projects/{project_id}/decision/{evaluate,latest}`
  - `GET/POST /api/v1/projects/{project_id}/reviews`, `GET /api/v1/projects/{project_id}/audit-logs`, `GET /api/v1/mcp/tools`
- **MCP Interface (`FastMCP 4.1.8`):** `5` canonical procurement tools + `3` foundation tools + `3` backward-compatible aliases (`11` total).

---

## 5. Frontend Architecture (`frontend/src/`)

- **Framework:** React 19 + TypeScript + Vite 6 + Tailwind CSS v4 (strict Neubrutalist industrial styling preserved in `index.css` & `components/ui/`).
- **Navigation (`lib/router.ts`):** `LandingPage` (`/`), `OverviewPage` (`/overview`), `DocumentsPage` (`/documents`), `BidIntelligencePage` (`/bid-intelligence`), `TechnicalCompliancePage` (`/technical-compliance`), `ScheduleRiskPage` (`/schedule-risk`), `DecisionIntelligencePage` (`/decision-intelligence`), `HumanReviewPage` (`/human-review`), `AuditTrailPage` (`/audit-trail`), and `McpIntegrationPage` (`/mcp-integration`).
- **Interactive Visualization & Verification:** `AgentExplorer.tsx` + `AgentMascots.tsx` (`Bolt`, `Atlas`, `Chrono`), `ScheduleDependencyGraph.tsx` (critical-path SVG DAG), `NormalizedCostChart.tsx`, `DecisionRecommendationPanel.tsx`, and global `EvidenceDrawer.tsx` wired to `POST /api/v1/evidence/verify`.
