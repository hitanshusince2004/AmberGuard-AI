# AmberGuard AI — MCP Interoperability & Verification Report

**Protocol:** Model Context Protocol (`FastMCP 4.1.8`)  
**Server Entrypoint:** `python -m app.mcp.server` (`--transport stdio` default, `--transport streamable-http --host ... --port ...` supported)  
**Latest Verified Run (UTC):** `2026-12-04T17:06:04Z` ([benchmarks/mcp_tool_logs.json](../benchmarks/mcp_tool_logs.json))

---

## 1. Registered MCP Tools (`11` Total)

### Canonical Phase 5 Interoperable Tools (`5`)

| Tool Name | Purpose | Verified Schema |
|---|---|---|
| `analyze_vendor_bids` | Analyze uploaded vendor quotations against RFQ BOQ; separate Confirmed / Estimated / Unknown costs and hidden exclusions. | Yes (`has_schema: true`) |
| `audit_technical_compliance` | Evaluate vendor technical submittals with deterministic unit normalization and non-overridable mandatory gates. | Yes (`has_schema: true`) |
| `analyze_schedule_risk` | Build NetworkX CPM dependency DAG and simulate vendor delivery delays, float absorption, and cost exposure. | Yes (`has_schema: true`) |
| `generate_procurement_recommendation` | Synthesize Bid, Technical, and Schedule outputs with package fingerprint & staleness verification into an explainable award ranking. | Yes (`has_schema: true`) |
| `retrieve_source_evidence` | Return deterministically verified source citations, document snippets, page numbers, tables, and bounding boxes. | Yes (`has_schema: true`) |

### Foundation Utilities & Phase 1–4 Tool Aliases (`6`)

- `health_check` — Service, database health, and upload constraint readiness
- `list_project_documents` — List uploaded documents with `vendor_id`, `document_version`, active status, and `sha256`
- `verify_document_citation` — Deterministically verify an arbitrary snippet/bbox citation against an extracted document
- `run_bid_intelligence_analysis` — Backward-compatible alias for `analyze_vendor_bids`
- `run_technical_compliance_analysis` — Backward-compatible alias for `audit_technical_compliance`
- `run_schedule_risk_analysis` — Backward-compatible alias for `analyze_schedule_risk`

---

## 2. Live Stdio Client Verification & Measured Latencies

Tested via an independent FastMCP `Client(StdioTransport(...))` subprocess spawning `python -m app.mcp.server`:

| Operation | Benchmark Suite (`benchmarks/results.json`, `n=6`, fresh ingest) | Local Pre-Populated DB Session (`n=1`, warm snapshot) |
|---|---:|---:|
| `list_tools` (cold subprocess spawn) | `871.32 ms` (`n=1`; `1874.9 ms` prior run) | Connected session discovery (`11` tools) |
| `analyze_vendor_bids` | median `102.50 ms` (min `96.52`, p95 `455.18`, max `564.84`) | `98.93 ms` |
| `audit_technical_compliance` | median `104.06 ms` (min `96.89`, p95 `119.24`, max `122.01`) | `74.26 ms` |
| `analyze_schedule_risk` | median `117.69 ms` (min `111.63`, p95 `125.17`, max `126.28`) | `87.39 ms` |
| `generate_procurement_recommendation` | median `72.05 ms` (min `67.86`, p95 `79.58`, max `81.36`) | `59.17 ms` |
| `retrieve_source_evidence` | median `23.48 ms` (min `20.10`, p95 `28.54`, max `29.15`) | `18.52 ms` |

- **Total Logged Calls in Benchmark Run:** `32` (`30` positive canonical tool calls + `2` structured error-handling calls).
- **Handled Invalid Input Probes (`benchmarks/mcp_tool_logs.json:399-424`):**
  1. Negative `daily_delay_cost_usd=-100.0` -> gracefully returned `status="error_handled"`, `error_code="SCHEDULE_RISK_FAILED"`, `"daily_delay_cost_usd must be a finite non-negative number."` (`14.33 ms`).
  2. Non-existent `document_id="nonexistent_doc_999"` -> gracefully returned `status="error_handled"`, `error_code="DOCUMENT_NOT_FOUND"` (`19.30 ms`).
- **Audit Logging Proof:** Every MCP client invocation appends an immutable `actor_type="mcp_client"` entry in SQLite `audit_logs` surfaced cleanly on `/mcp-integration`.

---

## 3. Scope & Deployment Caveat

- MCP interoperability is **verified locally** via `StdioTransport` against AmberGuard AI's SQLite store.
- **No external third-party MCP client runtime or private Kaya Amber production system integration is claimed.** Remote web deployments (e.g., Render + Vercel) expose HTTP REST endpoints (`/api/v1/*`), while local desktop MCP hosts (Claude Desktop, Cursor, custom Python FastMCP clients) connect directly via `stdio` or optional `streamable-http`.
