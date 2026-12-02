# AmberGuard AI — Known Limitations & Scope Disclosures

This document records technical boundaries, unimplemented configuration hooks, and evaluation scope constraints discovered during the Phase 7 audit.

---

## 1. AI Extraction Mode & Unused Provider Placeholders

* **Active Execution Mode (`deterministic_structural`):** `backend/requirements.txt` contains zero third-party LLM SDKs (`openai`, `google-genai`, `anthropic` are not installed), `.env` is absent, and `OPENAI_API_KEY`, `GEMINI_API_KEY`, and `ANTHROPIC_API_KEY` are all unset. All tested runs execute offline using deterministic table parsing (pdfplumber / OpenPyXL) + PyMuPDF span/regex structural extraction.
* **OpenAI-Only Optional HTTP Path:** Only `openai_api_key` in `bid_extractor.py` and `technical_extractor.py` has an `httpx` fallback (`gpt-4o-mini`).
* **Unwired Keys in `config.py`:** `gemini_api_key` and `anthropic_api_key` exist as `SecretStr` settings fields in `backend/app/core/config.py`, but neither Gemini nor Anthropic HTTP clients are implemented in the extractor modules yet.

---

## 2. Document Format & Extraction Fragility

* **No OCR Pipeline for Scanned Image PDFs:** Documents composed solely of rasterized images without embedded PDF text layers yield empty text spans (`PyMuPDF`) and cannot be parsed without an external OCR step.
* **Structured / Semi-Structured Layout Dependence:** While Phase 7 fixed Title-Case `Key: Value` splitting and prose requirement title matching, completely free-form narrative vendor emails or highly irregular multi-column PDF tables without headers or key-value delimiters can still produce lower recall and require human review flagging.
* **Single-Currency Assumption:** Cost normalization currently operates in USD (`$`) without live FX conversion across multi-currency vendor quotes.

---

## 3. Schedule, Decision & Operational Scope

* **Human Approval Remains Mandatory:** Even when AmberGuard AI identifies `RECOMMENDED_VENDOR_IDENTIFIED`, `decision_engine.py` explicitly treats the result as a candidate recommendation subject to commercial/engineering sign-off, and non-overridable mandatory failures cannot be waived via human review (`REJECTED_POLICY_BLOCK`).
* **Daily Delay Rate Dependency:** Accurate financial schedule exposure requires a validated `daily_delay_cost_usd` parameter; when omitted or cleared (`clear_daily_delay_cost = true`), AmberGuard AI marks schedule financial exposure `UNKNOWN` rather than defaulting to zero.
* **No Kaya Production Integration:** AmberGuard AI's FastMCP server was validated standalone via local `StdioTransport`; no connection to Kaya's production Amber environment exists.

---

## 4. Verification & Telemetry Caveats

* **Benchmark Memory Telemetry on Windows Sandbox:** Python `tracemalloc_peak_mb` (`38.49 MB`) was directly measured during `benchmarks/run_benchmarks.py`, whereas `K32GetProcessMemoryInfo` process RSS queries returned `null` inside the sandboxed Windows environment.
* **Frontend Automated Suite Scope:** `frontend/tests/ui_regression.mjs` compiles actual `.ts`/`.tsx` application components with `esbuild` and validates SSR output via `react-dom/server` across all 9 pages, `AppShell`, `EvidenceDrawer`, and router helpers rather than driving a live Chromium DOM in Playwright during unit CI. Live Vite + FastAPI E2E checks remain covered separately via end-to-end verification scripts.
