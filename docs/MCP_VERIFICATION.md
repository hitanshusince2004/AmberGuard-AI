# AmberGuard AI — FastMCP Interoperability & Tool Verification

> [!NOTE]
> **Standalone Scope Disclosure**
> All MCP tests verified AmberGuard AI's local FastMCP `4.1.8` server (`python -m app.mcp.server --transport stdio`) over `fastmcp.client.transports.StdioTransport`. No connection to Kaya's production Amber environment was available or attempted.

---

## 1. Registered MCP Tools & Transport Configuration

`backend/app/mcp/server.py` registers **11** FastMCP tools (`5` canonical procurement & evidence tools, `2` operational/verification helpers, and `3` explicit agent aliases plus `verify_document_citation`). All `11` registered tools returned valid JSON input schemas (`has_schema = true`) during live stdio `list_tools()` inspection.

| Tool Name | Role | Schema Validated | Notes |
| --- | --- | --- | --- |
| `analyze_vendor_bids` | Canonical Specialist 1 | Yes | Normalizes commercial quotes, detects exclusions, missing items, conflicts, duplicate lines |
| `audit_technical_compliance` | Canonical Specialist 2 | Yes | Normalizes engineering units, checks mandatory vs optional requirements, enforces blocking |
| `analyze_schedule_risk` | Canonical Specialist 3 | Yes | Executes NetworkX DAG CPM and delivery-delay scenario simulation |
| `generate_procurement_recommendation` | Unified Decision Engine | Yes | Validates package freshness/integrity, applies mandatory compliance gates, ranks candidates |
| `retrieve_source_evidence` | Source Citation Retrieval | Yes | Returns verified page snippets, tables, and normalized bounding boxes |
| `verify_document_citation` | Deterministic Verifier | Yes | Re-verifies text SHA-256 / numeric tokens & bounding-box IoU against stored extraction |
| `health_check` | Service Readiness | Yes | Reports backend/agent/SQLite readiness without exposing secret keys |
| `list_project_documents` | Document Registry | Yes | Lists uploaded documents with `vendor_id`, `document_version`, SHA-256, and `security_warnings` |
| `run_bid_intelligence_analysis` | Alias | Yes | Delegates cleanly to `analyze_vendor_bids` |
| `run_technical_compliance_analysis` | Alias | Yes | Delegates cleanly to `audit_technical_compliance` |
| `run_schedule_risk_analysis` | Alias | Yes | Delegates cleanly to `analyze_schedule_risk` |

CLI transport flags verified in `backend/app/mcp/server.py`: `--transport (stdio|streamable-http)`, `--host`, and `--port`.

---

## 2. Live Stdio End-to-End Tool Execution & Latency

Measured across live subprocess invocations over `StdioTransport` recorded in `benchmarks/results.json` and `benchmarks/mcp_tool_logs.json` (`32` total logged invocations across `6` full benchmark rounds + `2` error-handling probes):

| MCP Operation | Samples (`n`) | Min (ms) | Median (ms) | Mean (ms) | P95 (ms) | Max (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `list_tools` | `1` | `589.01` | `589.01` | `589.01` | `589.01` | `589.01` |
| `analyze_vendor_bids` | `6` | `82.67` | `87.97` | `119.12` | `230.66` | `276.71` |
| `audit_technical_compliance` | `6` | `84.45` | `87.60` | `87.80` | `91.83` | `92.59` |
| `analyze_schedule_risk` | `6` | `96.84` | `102.90` | `102.88` | `107.87` | `108.15` |
| `generate_procurement_recommendation` | `6` | `58.99` | `60.97` | `61.31` | `63.92` | `64.23` |
| `retrieve_source_evidence` | `6` | `17.04` | `18.35` | `18.61` | `21.13` | `21.89` |

In addition, `backend/tests/test_phase7_mcp_and_security.py` validated full Pydantic round-trip deserialization (`BidIntelligenceReport`, `TechnicalComplianceReport`, `ScheduleRiskReport`, `ProcurementDecisionReport`) over `StdioTransport` on held-out case `EV-01` and verified that SQLite `audit_logs` persisted `actor_type="mcp_client"` events for every MCP tool execution:
* `fastmcp:analyze_vendor_bids`
* `fastmcp:audit_technical_compliance`
* `fastmcp:analyze_schedule_risk`
* `fastmcp:generate_procurement_recommendation`

---

## 3. Invalid Input & Structured Error Handling Verification

Both `benchmarks/run_benchmarks.py` and `test_phase7_mcp_and_security.py` verified that malformed identifiers, out-of-bounds numbers, and missing artifacts return clean JSON error payloads without crashing the FastMCP subprocess:

| Tool | Malformed Argument | Observed Outcome |
| --- | --- | --- |
| `analyze_vendor_bids` | `project_id: "../evil"` | Clean structured error (`error: true`) |
| `analyze_schedule_risk` | `daily_delay_cost_usd: -1000.0` (test) / `-100.0` (bench) | `error: true`, `status_code: 422`, `error_code: "SCHEDULE_RISK_FAILED"` (`10.61 ms`) |
| `analyze_schedule_risk` | `what_if_delay_days: 5000` | `error: true`, `status_code: 422` (`-180..365` bound enforced) |
| `generate_procurement_recommendation` | `daily_delay_cost_usd: -250.0` | `error: true`, `status_code: 422` |
| `retrieve_source_evidence` | `document_id: "doc_missing_999"` / `"nonexistent_doc_999"` | `error: true`, `error_code: "DOCUMENT_NOT_FOUND"` (`12.18 ms`) |
| `retrieve_source_evidence` | `page_number: 99` on single-page RFQ | `error: true`, `error_code: "PAGE_OUT_OF_RANGE"` |

---

## 4. Verification Artifacts & Reproducibility

* Full JSON invocation traces (timestamps, sanitized arguments, status, summary IDs, latencies): [mcp_tool_logs.json](file:///d:/Hackthons(Devpost)/amberguard-ai/benchmarks/mcp_tool_logs.json)
* Live subprocess pytest module: [test_phase7_mcp_and_security.py](file:///d:/Hackthons(Devpost)/amberguard-ai/backend/tests/test_phase7_mcp_and_security.py) (`test_phase7_live_stdio_mcp_server_interoperability_and_invalid_inputs`)
