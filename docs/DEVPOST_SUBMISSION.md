# AmberGuard AI — Devpost Submission Copy (Published & Verified)

---

### Project Name
**AmberGuard AI**

### Short Tagline (<= 140 chars)
Three specialized AI procurement agents + one deterministic decision engine enforcing evidence-backed capital equipment awards.

### Track & Competition
- **Hackathon:** Kaya AI Grand Challenge 2026
- **Track:** Track 03 — Vertical Agents
- **Team Role:** Solo / Founding AI & Full-Stack Engineering Build *(customize contributor names before posting)*

### Submission URLs (Verified Live)
- **Live Deployed App (`Vercel` + `Render`):** [https://amberguard-ai.vercel.app/](https://amberguard-ai.vercel.app/)
- **Backend API Health Check:** [https://amberguard-ai-api.onrender.com/api/v1/health](https://amberguard-ai-api.onrender.com/api/v1/health)
- **Public Source Repository:** [https://github.com/hitanshusince2004/AmberGuard-AI](https://github.com/hitanshusince2004/AmberGuard-AI)
- **Official Working Product Demonstration (YouTube):** [https://youtu.be/-bqarCwUwlQ](https://youtu.be/-bqarCwUwlQ)
- **Hindi Animated Explainer Film (YouTube):** [https://youtu.be/tz4S4gMNxM8](https://youtu.be/tz4S4gMNxM8)

---

## Inspiration / Problem

In industrial EPC and capital construction (such as medium-voltage electrical switchgear packages for hyperscale data centers), buying on headline price alone causes six-figure change orders, safety rework, and critical-path construction delays. Commercial teams must cross-check dense 30-page RFQs, unstandardized supplier quotations in PDF/Excel, engineering compliance submittals (`V` vs `kV`, `A` vs `kA`, distinct `IP` vs `NEMA` enclosure standards, `kAIC`), and downstream project schedules (`XLSX`/`CSV`/`JSON`)—often under tight bid deadlines.

Generic AI chatbots fail here because they invent `$0` for missing pricing, miss hidden commercial exclusions (EXW freight, excluded Factory Acceptance Testing), miss engineering unit mismatches, fold under prompt injection inside supplier PDFs, and cannot block unsafe low bids deterministically.

## What It Does (Solution)

**AmberGuard AI** replaces fragile single-prompt summarization with three dedicated vertical specialists unified by a deterministic governance engine and MCP interoperability:

1. **Bolt — Bid Intelligence Agent (`BID-01`):** Matches supplier quotes against RFQ Bill of Quantities (`PDF`/`XLSX`), surfaces buried exclusions & commercial conflicts, and strictly separates **Confirmed Base Cost**, **Estimated Adjustments**, and **Unknown Exposure** (never treating missing costs as `$0`).
2. **Atlas — Technical Compliance Agent (`TEC-02`):** Deterministically converts compatible engineering units (`V <-> kV`, `A <-> kA`, `days <-> weeks`), evaluates NEMA and IEC IP enclosure classes separately (flagging cross-standard checks for review rather than equating them), and enforces **non-overridable mandatory safety gates** (e.g., `40 kA 1s`, `Type 2B`, copper busbar). Mandatory failures automatically lock against unsafe low-price award.
3. **Chrono — Schedule Risk Agent (`SCH-03`):** Builds a NetworkX Critical Path Method (`ES`, `EF`, `LS`, `LF`, Total Float) dependency graph across `XLSX`/`CSV`/`JSON` schedules, distinguishing float-absorbed supplier lead-time slips from contractual target overruns and applying financial delay sensitivity **only** when explicit delay rates are declared.
4. **Unified Decision Engine, Human Review & Evidence Drawer:** Links specialist outputs via active document versions and SHA-256 package fingerprints, detects stale runs immediately upon revision upload, enforces non-overridable mandatory blocks in SQLite + human review workflows, and lets engineers click any number or compliance pill to deterministically verify exact quotes and bounding boxes (`171 / 171` verified).
5. **FastMCP Interoperability (`11` Tools):** Exposes canonical tools (`analyze_vendor_bids`, `audit_technical_compliance`, `analyze_schedule_risk`, `generate_procurement_recommendation`, `retrieve_source_evidence`) plus audit-logged external client access via `stdio` and `streamable-http`.

## How We Built It

- **Backend:** Python 3.10, FastAPI, Pydantic v2 (`SecretStr`, strict schema invariants), SQLite (`7` normalized tables + immutable audit trail), PyMuPDF (`fitz`), `pdfplumber`, `openpyxl`, NetworkX (CPM DAG), `httpx` (optional `gpt-4o-mini` JSON fallback guarded by sanitization & citation post-checks), FastMCP `4.1.8`.
- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4 in an industrial Neubrutalist design (`#FAF6DF` cream, `#FFCC00` safety yellow, `#202020` borders, hard offset shadows) featuring interactive **Bolt, Atlas, and Chrono** robot mascots, SVG CPM critical-path visualization, and slide-over source EvidenceDrawer verification.
- **Security & Testing:** Path traversal prevention, `25 MiB` bounded upload streaming, VBA macro / PDF JS blocking, Unicode bidi/prompt-injection stripping, `AMBERGUARD_PUBLIC_DEMO_MODE` access lock, `53/53` pytest tests, `8/8` frontend regression tests, and `24` synthetic held-out evaluation cases.

## Challenges We Ran Into

- **Preventing Silent `$0` Coercion & Stale Evaluations:** Early normalization prototypes collapsed unpriced line items into `$0` and left old decision summaries active when a vendor uploaded Revision 2 of a quote. We solved both via strict `Optional[float]` schema barriers and SHA-256 package fingerprint checks executed live on `GET /decision/latest`.
- **Eliminating LLM Hallucinations in Offline Environments:** Rather than mocking AI calls, we engineered deterministic PyMuPDF/table extractors as an honest offline `"deterministic_structural"` primary engine (`0` tokens, `$0.00`), reserving optional OpenAI `gpt-4o-mini` strictly as a Pydantic- and citation-verified gap filler when `OPENAI_API_KEY` is present.

## Accomplishments That We're Proud Of

- **`53 / 53` Backend Tests & `8 / 8` Frontend Regression Tests Passing** cleanly (`0` skipped).
- **`100%` Accuracy Across `24` Synthetic Held-Out Evaluation Cases:** `29/29` bid fields, `36/36` BOQ line items, `4/4` hidden-cost F1 (`FP=0, FN=0`), `63/63` technical checks, `11/11` decision policy cases (`9/9` vs `1/9` Naive Single-Pass on paired quote-bearing ablation with `0` prompt-injection foolings), and `171/171` verified bounding-box citations.
- **Zero-Token Deterministic Core + End-to-End FastMCP Proof:** Median full multi-agent workflow latency **`530.91 ms`**, peak traced memory **`38.48 MB`**, and **`32`** logged `StdioTransport` FastMCP calls including graceful invalid-input handling.

## What We Learned

In enterprise industrial vertical AI, **trust beats fluency**: engineers do not need a chatbot to rewrite a 40-page PDF — they need verifiable unit math, non-overridable safety locks, click-to-verify page coordinates, and immediate staleness alarms when a supplier emails Revision 2 at 5:00 PM.

## What's Next for AmberGuard AI

1. Add OCR + layout vision support for scanned raster engineering drawings with preserved word bounding boxes.
2. Benchmark optional cloud LLM extraction against real anonymized EPC tender archives under customer NDA.
3. Upgrade single-node SQLite to PostgreSQL + encrypted object storage + SSO/RBAC and deploy `streamable-http` MCP connectors into buyer ERP workflows.

## Built With (Tags)
`python`, `fastapi`, `pydantic`, `networkx`, `fastmcp`, `pymupdf`, `pdfplumber`, `openpyxl`, `sqlite`, `react`, `typescript`, `tailwindcss`, `vite`, `docker`
