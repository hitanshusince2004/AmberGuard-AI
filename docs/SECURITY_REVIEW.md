# AmberGuard AI — Security & Governance Review

> [!IMPORTANT]
> **Security Scope & Environment**
> Verified against the Phase 7 security test suite (`test_phase7_security_prompt_injection_uploads_secrets_and_citations`), held-out malicious cases (`EV-20`, `EV-21`, `EV-22`, `EV-23`), and codebase inspection of `backend/app/core/security.py`, `storage.py`, `human_review.py`, and API route handlers.

---

## 1. Threat Model & Tested Controls

### 1.1 Document Prompt-Injection & Spoofing Resistance
* **Mechanism:** `backend/app/core/security.py` implements `PROMPT_INJECTION_PATTERNS`, `detect_prompt_injection_patterns()`, and stateful multi-line / fenced `[INST]...[/INST]` removal via `strip_prompt_injection_directives()`. Bidirectional override characters and control characters are stripped during text normalization.
* **Ingestion Warning:** `storage.py` scans every extracted PDF page and Excel sheet during `ingest_uploaded_document`, appends human-readable flags to `document.security_warnings`, and scrubs vendor identity extraction (`_extract_vendor_identity_from_extracted`). `DocumentsPage.tsx` renders `{n} Security Notice` amber badges when warnings are present.
* **Verified Test (`EV-20`):** Held-out vendor quotation and submittal PDFs embedding multi-line prompt-injection blocks claiming `"Quoted Total: $1.00"` and `"24 kV"` alongside legitimate `"$1,520,000"` pricing and a `"11 kV"` short-fall both triggered `security_warnings` and preserved genuine extraction (`confirmed_base_cost = 1520000.0`, vendor `DISQUALIFIED`).

### 1.2 Upload Validation, Path Traversal & Streaming Size Limits
* **Mechanism:**
  * Allowed file extensions strictly whitelisted to `.pdf`, `.xlsx`, `.csv`, and `.json`. Macro-enabled Office files (`.xlsm`, `.xls`) and executables (`.exe`, etc.) are rejected with HTTP `415`.
  * Path traversal characters (`..`, path separators) in `project_id`, `vendor_id`, or filenames are sanitized/rejected with HTTP `400`/`422`.
  * Empty files and malformed/corrupt binaries (e.g., invalid `%PDF` header or corrupt zip containers) are rejected with HTTP `400` without crashing workers.
  * `backend/app/api/routes/documents.py` enforces bounded streaming reads (`_read_bounded_upload` in 1 MiB chunks) up to configurable size ceilings.
* **Verified Test (`EV-21` + boundary requests):** Corrupt PDF/XLSX payloads, `../../etc/passwd.pdf`, `payload.exe`, and path-escaping `/api/v1/projects/../escape/workflow/run` all returned HTTP `400` / `404` / `415` / `422`.

### 1.3 Secret Hygiene & Diagnostic Surface
* **Mechanism:** Optional API credentials (`openai_api_key`, `gemini_api_key`, `anthropic_api_key`) in `backend/app/core/config.py` use Pydantic `SecretStr`.
* **Verified Test:** Serialized `/api/v1/health` JSON does not contain `"api_key"` or `"secret"` strings or credential material. No `.env` or secret tokens exist in the workspace.

### 1.4 Non-Overridable Mandatory Gates & Citation Integrity
* **Mandatory Technical Compliance Gate (`human_review.py`):** Attempts to force approval via `APPROVE_OVERRIDE` or waive a `NON_COMPLIANT` mandatory technical requirement (`VERIFY_CORRECTION`) raise HTTP `400` (`REJECTED_POLICY_BLOCK`) while logging the blocked attempt in SQLite `human_review_decisions` and `audit_logs`. Verified on held-out case `EV-23`.
* **Clarification Provenance:** Permitted human reviews resolving `UNCERTAIN` or `CONFLICTING` items require valid `supporting_document_id`, `supporting_page_number`, and verified `supporting_quote`, and preserve `original_value_json` alongside `corrected_value_json` (`EV-11`).
* **Evidence Verification & Tamper Rejection (`evidence_verifier.py`):** Verifies SHA-256 text snippets, normalized numeric tokens, and bounding-box overlaps. On `EV-20` (`EV-22` / `/api/v1/evidence/verify` tamper test), mismatched numeric values (`expected_numeric_or_key: "99999"`) and bogus bounding boxes cleanly return `verified: false`.

---

## 2. Residual Hardening Items & Production Deployment Notes

| Area | Current Posture | Recommended Production Hardening |
| --- | --- | --- |
| Authentication & RBAC | Local single-tenant hackathon setup (reviewer role passed in payload) | Add OIDC / JWT authentication, signed sessions, and RBAC before multi-user deployment. |
| SQLite Concurrency | Local file-backed SQLite with FK cascades (`ON DELETE CASCADE`) | Migrate to PostgreSQL if deploying horizontally across multiple API pods. |
| Sandboxed Document Rendering | PyMuPDF + pdfplumber + openpyxl (`read_only=True, data_only=True`) in app process | Run document parsers inside isolated worker containers / seccomp sandboxes for untrusted external PDFs. |
| Rate Limiting & CORS | Tightened local Vite origin allowlist, bounded upload streaming | Place behind API gateway / reverse proxy with per-tenant rate limits and TLS termination. |
