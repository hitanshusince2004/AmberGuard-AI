# AmberGuard AI — Verified Benchmark & Evaluation Ledger

**Verification Date (UTC):** `2026-12-04T17:06:04Z`  
**Extraction Mode:** `deterministic_structural` (offline; `0` LLM tokens, `$0.00` API cost)  
**Machine-Readable Record:** [benchmarks/verified_results.json](../benchmarks/verified_results.json) and [benchmarks/results.json](../benchmarks/results.json)

---

## 1. Automated Verification Suites (Executed Post-Edit)

| Suite | Command | Result | Scope / Caveat |
|---|---|---|---|
| **Backend Unit, Security, Agent, Schema & MCP Tests** | `backend/.venv/Scripts/python.exe -m pytest -v` | **`53 / 53` PASSED** (`0` failed, `0` skipped, `47.25s`) | Covers schemas, PDF/XLSX/CSV/JSON extraction, Bid, Tech (incl. withstand duration & enclosure guards), Schedule CPM, Decision, Human Review, Security/Public-Demo locks, and live `StdioTransport` FastMCP calls. |
| **Frontend TypeScript Lint** | `npm run lint` (`tsc -b --noEmit`) | **`EXIT 0` PASS** | Strict TypeScript type-check across all frontend routes, schemas, and components. |
| **Frontend Production Build** | `npm run build` (`tsc -b && vite build`) | **`EXIT 0` PASS** (`55` modules, `1.32s`) | Outputs `dist/assets/index-*.js` (`463.43 kB`) and CSS (`58.74 kB`). |
| **Frontend UI & Component Regression** | `node --test tests/ui_regression.mjs` | **`8 / 8` PASSED** (`0` failed, `0` skipped, `780.23 ms`) | Server-side React render checks covering all 9 routes, empty/stale/partial states, public-demo warnings, mandatory locks, mascot states, and EvidenceDrawer. |

---

## 2. Held-Out Evaluation Suite (`24` Synthetic Cases)

> **Dataset Provenance:** All `24` evaluation packages (`EV-01` through `EV-24` in [tests/evaluation/manifest.json](../tests/evaluation/manifest.json)) are **100% synthetic** industrial switchgear/substation cases isolated from extraction code via independent JSON ground truth (`tests/evaluation/ground_truth/`). Real customer commercial PDFs were not available.

| Agent / Capability | Cases (`N`) | Exact Metric | Score | Denominator Breakdown |
|---|---:|---|---:|---|
| **Bid Intelligence** (`Bolt`) | `10` | Field Extraction Accuracy | **`1.0000`** | `29 / 29` fields |
| **Bid Intelligence** (`Bolt`) | `10` | BOQ Line-Item Matching | **`1.0000`** | `36 / 36` line items |
| **Bid Intelligence** (`Bolt`) | `10` | Hidden Cost Precision / Recall / F1 | **`1.0000`** | `TP=4, FP=0, FN=0` |
| **Bid Intelligence** (`Bolt`) | `10` | Normalized Landed Cost Correctness | **`1.0000`** | `8 / 8` commercial normalizations |
| **Bid Intelligence** (`Bolt`) | `10` | Duplicate Line Detection | **`1.0000`** | Verified (`EV-06`) |
| **Technical Compliance** (`Atlas`) | `7` | Requirement Classification | **`1.0000`** | `63 / 63` requirement checks |
| **Technical Compliance** (`Atlas`) | `7` | Deterministic Unit Normalization | **`1.0000`** | `4 / 4` (`V/kV`, `A/kA`, weeks; `NEMA` & `IEC IP` checked distinctly without cross-standard auto-pass) |
| **Technical Compliance** (`Atlas`) | `7` | Mandatory Failure & Missing Spec Gates | **`1.0000`** | Zero auto-override (`EV-09`, `EV-16`, `EV-23`) |
| **Schedule Risk** (`Chrono`) | `6` | CPM Baseline ES/EF/LS/LF/Float | **`1.0000`** | `3 / 3` schedules (`CSV`, `JSON`, `XLSX`) |
| **Schedule Risk** (`Chrono`) | `6` | Delivery Simulation & Invalid DAG Trap | **`1.0000`** | `4 / 4` simulations + cycle/missing-pred rejection |
| **Unified Decision Engine** | `11` | Policy & Eligible Winner Accuracy | **`1.0000`** | `11 / 11` decision & governance cases |
| **Evidence Citation System** | `All` | Deterministic Span & BBox Verification | **`1.0000`** | `171 / 171` emitted citations verified |

---

## 3. Baseline & Architectural Ablation Clarification (`11/11` vs `9/9` vs `1/9`)

1. **Live External LLM Baseline:** **`NOT_EXECUTED`** (`0` tokens, `$0.00`). No `OPENAI_API_KEY` was configured and sandbox execution runs offline. We make **zero** comparative empirical claims against cloud GPT/Claude/Gemini accuracy on unstructured real-world documents.
2. **Paired Offline Architectural Ablation (`benchmarks/run_benchmarks.py`):**
   - **Full Decision Suite (`N = 11`):** AmberGuard achieves **`11 / 11` (`100.0%`)**, including `EV-17` (version-revision staleness) and `EV-18` (partial workflow failure when the project schedule is missing).
   - **Identical Quote-Bearing Paired Subset (`N = 9`):** Because a stateless single-pass headline-price extractor has no document-version state or missing-schedule workflow gate, `benchmarks/run_benchmarks.py` runs the paired ablation on the `9` quote-bearing multi-vendor decision cases (`EV-01, EV-03, EV-09, EV-10, EV-12, EV-15, EV-16, EV-20, EV-23`):
     - **AmberGuard Full Pipeline (`N = 9` paired):** **`9 / 9` (`100.0%`)**, **`0`** prompt-injection foolings.
     - **Naive Single-Pass Heuristic (`N = 9` paired):** **`1 / 9` (`11.11%`)**, **`1`** prompt-injection fooling (`EV-20`).

> [!NOTE]
> Always cite **`9 / 9 (100%) vs 1 / 9 (11.1%)`** for the paired architectural ablation (`N=9`) alongside **`11 / 11 (100%)`** for the full `11`-case decision suite so both denominators remain transparent.

---

## 4. Measured Execution Latency & Memory (`benchmarks/results.json`)

| Operation | Sample (`n`) | Min (ms) | Median (ms) | Mean (ms) | p95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|---:|
| **Document Ingestion (PDF/XLSX/CSV/JSON)** | `102` | `27.12` | `240.97` | `242.04` | `562.94` | `1427.50` |
| **Bid Intelligence (`Bolt`)** | `20` | `42.51` | `118.37` | `105.21` | `159.29` | `250.26` |
| **Technical Compliance (`Atlas`)** | `17` | `41.04` | `102.45` | `90.70` | `137.82` | `193.58` |
| **Schedule Risk (`Chrono`)** | `15` | `46.71` | `168.30` | `148.58` | `239.47` | `277.56` |
| **Decision Engine Synthesis** | `10` | `41.56` | `47.41` | `57.19` | `103.36` | `137.94` |
| **Complete Multi-Agent Workflow** | `21` | `245.06` | `530.91` | `533.95` | `728.09` | `977.78` |
| **Peak Traced Heap Memory (`tracemalloc`)** | — | — | — | **`38.48 MB`** | — | — |
