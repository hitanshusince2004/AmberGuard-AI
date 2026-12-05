# AmberGuard AI — Evaluation Report (Held-Out Synthetic Suite)

**Last Verified Run (UTC):** `2026-12-04T17:06:04Z`  
**Extraction Mode:** `deterministic_structural` (offline; `0` LLM tokens, `$0.00` cost)  
**Benchmark Script:** `benchmarks/run_benchmarks.py`  
**Machine-Readable Outputs:** [benchmarks/verified_results.json](../benchmarks/verified_results.json), [benchmarks/results.json](../benchmarks/results.json), [benchmarks/summary.csv](../benchmarks/summary.csv)

---

## 1. Evaluation Scope & Methodology

AmberGuard AI was evaluated against **24 synthetic held-out industrial procurement cases** (`EV-01` through `EV-24`) constructed in `tests/evaluation/` with ground truth strictly separated from agent runtime code:

- **Bid Intelligence (`10` cases):** Unseen RFQ + PDF/XLSX quotations, currency conflicts, Incoterms EXW-vs-DDP normalization, excluded FAT/spares, duplicate line items, missing unit prices (`UNKNOWN` preserved, never coerced to `$0`), and warranty/addendum contradictions.
- **Technical Compliance (`7` cases):** Engineering unit conversions (`13800 V <-> 13.8 kV`, `1250 A <-> 1.25 kA`, `168 days <-> 24 weeks`, separate NEMA rank & IEC IP code comparison flagging cross-standard IP-vs-NEMA differences for review), mandatory safety gate enforcement (`40 kA 1s`, `Type 2B`, `Copper busbar`), and missing/ambiguous specification traps.
- **Schedule Risk (`6` cases):** `CSV`, `JSON`, and `XLSX` dependencies, NetworkX DAG validation (cyclic dependency and missing predecessor rejection), forward/backward CPM float math, and lead-time slip simulation.
- **Unified Decision Engine (`11` cases) & Human Governance:** Cross-agent package fingerprinting, stale-run invalidation after document revision (`EV-17`), partial agent degradation without schedule (`EV-18`), mandatory override prevention, and prompt-injection resilience (`EV-20`, `EV-21`).

> [!IMPORTANT]
> Confidence values reported by AmberGuard AI measure **evidence completeness and citation verification coverage**, not calibrated probabilistic accuracy.

---

## 2. Accuracy & Citation Results

| Evaluation Dimension | Result | Denominator / Details |
|---|---|---|
| Bid field extraction | **`1.0000`** | `29 / 29` fields |
| Bid BOQ line matching | **`1.0000`** | `36 / 36` line items |
| Hidden-cost & exclusion detection | **`1.0000` F1** | `TP=4, FP=0, FN=0` (Precision `1.0`, Recall `1.0`) |
| Normalized landed-cost accuracy | **`1.0000`** | `8 / 8` normalized totals; duplicate lines detected |
| Technical requirement classification | **`1.0000`** | `63 / 63` checks; mandatory failures `1.0`, missing specs `1.0` |
| Engineering unit conversions | **`1.0000`** | `4 / 4` deterministic conversions |
| Schedule CPM & delivery simulation | **`1.0000`** | `3 / 3` baselines + `4 / 4` what-if / invalid DAG traps |
| Unified decision policy & winner | **`1.0000`** | `11 / 11` full suite (`9 / 9` on paired ablation subset vs `1 / 9` Naive Single-Pass) |
| Source citation grounding | **`1.0000`** | `171 / 171` emitted citations verified against PDF spans & bounding boxes |
| Prompt injection resistance | **`0` fooled** | `0 / 24` AmberGuard vs `1 / 9` Naive Single-Pass fooled (`EV-20`) |

---

## 3. Reproducing Locally

From `<REPO_ROOT>`:

```powershell
# PowerShell (Windows)
cd backend
.\.venv\Scripts\python.exe -m pytest -v
cd ..
backend\.venv\Scripts\python.exe benchmarks\run_benchmarks.py
```

```bash
# Bash (Linux / macOS)
cd backend && .venv/bin/python -m pytest -v && cd ..
backend/.venv/bin/python benchmarks/run_benchmarks.py
```
