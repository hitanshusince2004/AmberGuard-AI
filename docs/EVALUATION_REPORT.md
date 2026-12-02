# AmberGuard AI — Phase 7 Evaluation & Benchmark Report

> [!NOTE]
> **Disclosure on Extraction Mode & Synthetic Evaluation Scope**
> All Phase 7 benchmarks and held-out evaluations were executed offline in `"deterministic_structural"` extraction mode (`OPENAI_API_KEY`, `GEMINI_API_KEY`, and `ANTHROPIC_API_KEY` are unset, and external network calls are disabled in this sandbox). All evaluation documents (`EV-01` through `EV-24`) are **SYNTHETIC HELD-OUT EVALUATION DATA** generated independently from the development dataset. Live external single-prompt LLM comparisons are explicitly marked `NOT_EXECUTED` below; zero LLM tokens were consumed (`api_cost_usd = 0.0`).

---

## 1. Environment & Methodology

Evaluated against `benchmarks/run_benchmarks.py` and `backend/tests/test_phase7_evaluation.py` using isolated per-case SQLite databases and document stores.

| Component / Spec | Observed Value |
| --- | --- |
| Operating System | `Windows-10-10.0.26300-SP0` |
| CPU / Memory | `AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD` (`12` logical CPUs, `7.34 GB` RAM) |
| Runtimes | Python `3.10.10`, Node `v24.13.0` |
| Key Python Packages | `fastapi 0.162.5`, `pydantic 2.14.4`, `pymupdf 1.28.2`, `pdfplumber 0.11.10`, `openpyxl 3.1.5`, `networkx 3.4.2`, `fastmcp 4.1.8`, `pytest 9.2.0` |
| Extraction Mode | `deterministic_structural` (offline; no `.env` file present, `backend/requirements.txt` contains zero LLM SDK dependencies) |
| Held-Out Dataset | `amberguard-phase7-held-out-evaluation` (`24` synthetic cases, unseen vendors `VND-H01`..`VND-H29`, ground truth isolated in `tests/evaluation/ground_truth/*.json`) |

---

## 2. Phase 7 Codebase Audit — Root-Cause Fixes Verified

Before scoring the held-out benchmark, a full codebase audit surfaced and resolved the following real engineering defects:

1. **Prompt-Injection Defense Hardening (`security.py`, `storage.py`, `bid_extractor.py`, `technical_extractor.py`):** Replaced single-line neutralization with stateful multi-line / fenced `[INST]...[/INST]` injection stripping (`strip_prompt_injection_directives`), added upload-time scanning emitting `security_warnings` on document metadata, and filtered injected text prior to commercial/technical extraction while keeping valid downstream lines intact.
2. **Excluded Line-Item Double-Counting (`bid_extractor.py`):** Fixed PDF/XLSX line-item table parsers so cells annotated as exclusions (e.g., `"Excluded (est. $34,000.00)"`) remain `extended_price = None` (`ESTIMATED`/`MISSING`) rather than being summed into `confirmed_base_cost` and counted again as hidden costs. Replaced a hardcoded `"line_40"` clause dedup check with semantic topic/amount matching.
3. **Prose Layout Parsing & Technical Requirement Matching (`bid_extractor.py`, `technical_extractor.py`):** Fixed `_split_logical_clauses` so Title-Case `Key: Value` lines are not merged across newlines, and enhanced `_match_requirement_by_text` with exact normalized title and title-token Jaccard matching for prose submittals.
4. **Duplicate Line-Item Detection & IEC IP Code Logic (`bid_intelligence.py`, `technical_compliance.py`):** Added deterministic duplicate BOQ line detection emitting `PriceConflictAlert` entries. Updated IEC `IP` rating comparisons to evaluate solid and liquid ingress digits independently (`IP62` fails `IP54`) and classify cross-standard (`NEMA` vs `IP`) pairs as `UNCERTAIN` (`passed = None`).
5. **XLSX Schedule Metadata Scanning, Delay-Cost Clearing & Input Bounds (`schedule_parser.py`, `schedule_risk.py`, `decision_engine.py`, `human_review.py`, `mcp/server.py`):** Added header/metadata scanning (`Target Completion Day`) across rows `0..25` in single-sheet XLSX schedules; added explicit `clear_daily_delay_cost` support alongside preservation of active scenario rates during human review recalculations; enforced finite non-negative `daily_delay_cost_usd` (`>= 0`) and bounded `what_if_delay_days` (`-180..365`) across FastAPI and FastMCP tools.
6. **Frontend Transparency (`App.tsx`, `OverviewPage.tsx`, `DecisionIntelligencePage.tsx`, `DocumentsPage.tsx`):** Surfaced `COMPLETED_WITH_BLOCKERS` warnings, relabeled `PARTIAL_UNKNOWN_COSTS` tiles cleanly so incomplete exposure is never presented as full coverage, cleared stale state on project switch, and rendered `{n} Security Notice` indicators on flagged uploads.

---

## 3. Held-Out Accuracy Results

All numbers below are sourced verbatim from `benchmarks/results.json` and `benchmarks/summary.csv`:

| Domain | Metric | Observed Score | Scope / Confusion Counts |
| --- | --- | --- | --- |
| **Bid Intelligence** (`10` cases) | Field Extraction Accuracy | `1.0000` | `29 / 29` |
| **Bid Intelligence** | BOQ Matching Accuracy | `1.0000` | `36 / 36` |
| **Bid Intelligence** | Hidden Cost Precision / Recall / F1 | `1.0000` | `tp=4, fp=0, fn=0` |
| **Bid Intelligence** | Normalized Cost Correctness | `1.0000` | `8 / 8` |
| **Bid Intelligence** | Duplicate Line Detection Rate | `1.0000` | Detected flagged duplicates cleanly |
| **Technical Compliance** (`7` cases) | Requirement Classification Accuracy | `1.0000` | `63 / 63` |
| **Technical Compliance** | Unit Normalization Accuracy | `1.0000` | `4 / 4` (`13,800 V`, `2000 A`, `40,000 AIC`, `20 wks`, etc.) |
| **Technical Compliance** | Mandatory Failure & Missing Spec Detection | `1.0000` | All mandatory fails & missing specs blocked/flagged |
| **Schedule Risk** (`6` cases) | CPM Baseline Accuracy | `1.0000` | `3 / 3` |
| **Schedule Risk** | What-If / Delivery Simulation Accuracy | `1.0000` | `4 / 4` |
| **Schedule Risk** | Invalid & Cyclic Graph Detection Rate | `1.0000` | Cycles & dangling predecessors rejected (`graph_valid=false`) |
| **Decision Engine** (`11` cases) | Policy & Winner Accuracy | `1.0000` | `11 / 11` |
| **Evidence Citations** | Verified Citation Rate | `1.0000` | `171 / 171` verified against source docs |

---

## 4. Baseline & Architectural Ablation Comparison

| Comparison Track | Status | Decision Accuracy (`N=9`) | Prompt Injection Fooled Cases | Notes |
| --- | --- | --- | --- | --- |
| **Live External Single-Prompt LLM** | `NOT_EXECUTED` | N/A | N/A | `OPENAI_API_KEY`, `GEMINI_API_KEY`, and `ANTHROPIC_API_KEY` unset; offline sandbox (`0` tokens, `$0.00`). |
| **Offline Naive Single-Pass Headline Baseline** | Executed | `0.1111` (`1 / 9`) | `1` (`EV-20`) | Picks headline price without landed-cost normalization, unit conversion, mandatory blocking, CPM float analysis, or injection neutralization. |
| **AmberGuard AI Multi-Agent Pipeline** | Executed | `1.0000` (`9 / 9`) | `0` | Deterministic rules, normalized landed cost & CPM exposure, mandatory technical compliance gates, and injection quarantine. |

---

## 5. Latency & Memory Benchmarks

Measured across `benchmarks/run_benchmarks.py` (`tracemalloc` active inside the Python worker process):

| Stage | Samples (`n`) | Min (ms) | Median (ms) | Mean (ms) | P95 (ms) | Max (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| Document Ingestion | `102` | `23.78` | `160.69` | `170.41` | `374.62` | `838.83` |
| Bid Intelligence Agent | `20` | `35.03` | `89.84` | `87.12` | `129.74` | `274.90` |
| Technical Compliance Agent | `17` | `33.90` | `86.61` | `70.34` | `95.99` | `98.68` |
| Schedule Risk Agent | `15` | `39.51` | `137.37` | `135.67` | `258.69` | `445.46` |
| Unified Decision Engine | `10` | `38.39` | `40.44` | `40.28` | `41.83` | `42.34` |
| Complete E2E Workflow | `21` | `174.21` | `279.74` | `345.50` | `498.71` | `536.82` |

* **Peak Python Heap Allocation (`tracemalloc`):** `38.49 MB` across full evaluation + benchmark runs. (`process_rss_before_mb` and `process_rss_after_mb` returned `null` on this sandboxed Windows host.)

---

## 6. Reproducible Execution Commands

From `d:\Hackthons(Devpost)\amberguard-ai`:

```powershell
# 1. Regenerate the 24 held-out evaluation cases (deterministic)
backend\.venv\Scripts\python.exe tests\evaluation\generate_evaluation_dataset.py

# 2. Run all backend regression + Phase 7 evaluation + live stdio MCP + security suites
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# 3. Reproduce benchmarks/results.json, benchmarks/summary.csv & benchmarks/mcp_tool_logs.json
cd ..
backend\.venv\Scripts\python.exe benchmarks\run_benchmarks.py

# 4. Run frontend lint, production build, and Node UI regression suite
cd frontend
npm run lint
npm run build
node --test tests\ui_regression.mjs
```
