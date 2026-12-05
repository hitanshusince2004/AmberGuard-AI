# AmberGuard AI — Hackathon Pitch Deck Blueprint (`10` Slides)

> **Design System Note:** Style every slide using AmberGuard's approved **Neubrutalist Industrial AI** system: cream canvas (`#FAF6DF`), warm card white (`#FFFEF8`), safety yellow (`#FFCC00`), engineering blue (`#2563A6`), safety orange (`#F97316`), bold `2px` `#202020` borders, hard `4px` offset shadows, and original mascots (**Bolt**, **Atlas**, **Chrono**).

---

### Slide 1: Cover — Meet Your Smartest Construction Crew
1. **Slide Title:** AmberGuard AI — Evidence-Backed Capital Procurement Intelligence
2. **Key Message:** Three vertical specialist agents and one deterministic decision engine eliminating hidden costs, unsafe technical awards, and schedule blindsides.
3. **Bullet Points:**
   - **Hackathon Track:** Kaya AI Grand Challenge 2026 — Track 03 (Vertical Agents)
   - **Core Crew:** **Bolt** (Bid Commercials), **Atlas** (Technical Compliance), **Chrono** (CPM Schedule Risk)
   - **Guarantee:** Every cost, pass/fail gate, and schedule slip traces to verified source bounding boxes
4. **Visual / Screenshot Suggestion:** Full-bleed Landing Hero (`docs/assets/01_landing_hero.png`) showcasing Bolt, Atlas, and Chrono side-by-side.
5. **Live Data / Metrics:** `11` MCP Tools | `53/53` Tests Passing | `171/171` Verified Citations (`0` LLM tokens required offline).
6. **Animation / Design Guidance:** Dark `#202020` top badge pill + yellow `#FFCC00` CTA sticker with crisp offset shadow; staggered left-to-right entrance of the three robot mascots.
7. **Speaker Notes:** *"Construction and industrial buyers rarely lose money on the headline bid — they lose it on what's buried on page 19. Meet AmberGuard AI: three specialist procurement agents built for Track 03 Vertical Agents."*

---

### Slide 2: The Industrial Procurement Blindspot (Problem)
1. **Slide Title:** Headline Price Hides Seven-Figure Commercial, Safety, and Schedule Traps
2. **Key Message:** Buying on unnormalized lowest bid price triggers rework, hidden change orders, and substation commissioning delays.
3. **Bullet Points:**
   - Fragmented inputs: RFQs (`PDF`), supplier bids (`PDF`/`XLSX`), technical datasheets, and schedules (`CSV`/`JSON`/`XLSX`)
   - Buried commercial exclusions: EXW freight, missing Factory Acceptance Testing, duplicate BOQ lines, silent `$0` assumptions
   - Non-comparable units & safety gates: `31.5 kA` vs `40 kA`, `Type 2A` vs `Type 2B`, missing `kAIC`, `13,800 V` vs `13.8 kV`
   - Why single-pass chatbots fail: naive LLM prompts invent missing prices and fold under PDF prompt injection (`1/9` accuracy in ablation)
4. **Visual / Screenshot Suggestion:** Split Neubrutalist comparison card: Apex Headline `$2,390,000` ("Illusion of Savings") vs red hazard stamps (`+$175K Hidden Costs`, `3 Safety Gate Fails`).
5. **Live Data / Metrics:** Naive Single-Pass Heuristic failed `8/9` paired decision cases (`11.1%` accuracy) and was fooled by `EV-20` PDF prompt injection.
6. **Animation / Design Guidance:** Dramatic yellow warning stripe across top; shake/stamp animation on red `NON-COMPLIANT` and `EXCLUSION FLAGGED` badges.
7. **Speaker Notes:** *"In our synthetic 15 kV switchgear benchmark, Apex Power quotes $2.39M EXW — $455K cheaper than Meridian on paper. A naive spreadsheet or chatbot picks Apex. In reality, Apex excludes freight and FAT and fails three mandatory electrical safety specs."*

---

### Slide 3: Solution Overview — The Three-Specialist Crew
1. **Slide Title:** Specialized Agents + Deterministic Decision Engine = Zero Guesswork
2. **Key Message:** AmberGuard divides commercial, engineering, and CPM scheduling labor cleanly across dedicated agents with hard schema invariants.
3. **Bullet Points:**
   - **Bolt (`BID-01`, Yellow):** Audits BOQs, surfaces exclusions, separates **Confirmed vs Estimated vs Unknown**
   - **Atlas (`TEC-02`, Blue):** Normalizes engineering units and enforces **non-overridable mandatory safety gates**
   - **Chrono (`SCH-03`, Orange):** Builds NetworkX DAG/CPM schedules to model float absorption and overrun exposure
   - **Decision Engine + Human Review:** Fingerprint staleness checks, zero `$0` coercion, click-to-verify citations
4. **Visual / Screenshot Suggestion:** Agent Explorer view (`docs/assets/02_landing_agent_explorer.png`) + Mermaid orchestration diagram from `docs/PROJECT_ARCHITECTURE.md`.
5. **Live Data / Metrics:** Complete end-to-end 3-agent + decision workflow runs in **`530.91 ms` median** (`38.48 MB` peak memory).
6. **Animation / Design Guidance:** Interactive 3-column bento grid in agent signature colors (`#FFCC00`, `#2563A6`, `#F97316`) connected by thick dark arrows into the Decision Engine box.
7. **Speaker Notes:** *"Instead of cramming every file into one giant LLM prompt, AmberGuard orchestrates three specialized agents over a shared SQLite document version graph, feeding a deterministic Decision Engine."*

---

### Slide 4: Bolt — Bid Intelligence & Honest Cost Separation
1. **Slide Title:** Bolt: Normalizing Commercial Scope Without Hallucinating `$0`
2. **Key Message:** Commercial comparisons distinguish verified supplier quotes from engineering allowances and unquantified risks.
3. **Bullet Points:**
   - Matches RFQ BOQ items across mixed `PDF` & `XLSX` vendor quotations (`36/36` items in held-out suite)
   - Detects EXW vs DDP freight gaps, excluded FAT testing, duplicate BOQ billing (`EV-06`), and warranty conflicts (`EV-07`)
   - Enforces three strict financial buckets: **Confirmed Base**, **Estimated Adjustments**, **Unknown / Unpriced**
   - Clickable evidence pills open exact source snippet + PDF bounding-box proof
4. **Visual / Screenshot Suggestion:** `docs/assets/11_bid_evidence_verified.png` showing Apex `$2,390,000 -> $2,565,000` normalization beside the open EvidenceDrawer.
5. **Live Data / Metrics:** Held-out commercial metrics: **`29/29`** field extraction, **`36/36`** BOQ match, **`1.0` F1** (`TP=4, FP=0, FN=0`) hidden-cost detection.
6. **Animation / Design Guidance:** Accent Slide 4 with AmberGuard yellow `#FFCC00` border styling and frontend Bolt vector badge; highlight stacked bar progression (`Base -> +Freight -> +FAT`).
7. **Speaker Notes:** *"Here is Bolt live on our switchgear package: Apex omits inland freight and FAT. Bolt flags `$175K` as an explicit Estimated Adjustment and keeps missing warranty liability labeled Unknown rather than silently zeroing it out."*

---

### Slide 5: Atlas — Technical Compliance & Non-Overridable Safety Gates
1. **Slide Title:** Atlas: Deterministic Unit Math & Hard Mandatory Safety Locks
2. **Key Message:** Low price can never buy away a failed electrical withstand rating or arc-resistance requirement.
3. **Bullet Points:**
   - Normalizes units deterministically: `13,800 V <-> 13.8 kV`, `1,250 A <-> 1.25 kA`, `days <-> weeks` (flags cross-standard IP vs NEMA equivalence for mandatory engineering review)
   - Enforces strict compliance state machine (`UNKNOWN` default; `CONFLICTING`, `MISSING`, `NON_COMPLIANT`, `COMPLIANT`)
   - Requires verified `EvidenceCitation` before any requirement can turn `COMPLIANT`
   - Backend service blocks any human attempt to force-override a failed or unverified mandatory gate
4. **Visual / Screenshot Suggestion:** `docs/assets/13_tech_failed_mandatory.png` showing `VND-002` red mandatory lock (`31.5 kA < 40 kA`, `Type 2A != Type 2B`, `Aluminum != Copper`) vs `VND-001` (`7/7` pass).
5. **Live Data / Metrics:** **`63/63`** requirement classifications correct, **`4/4`** unit conversions exact, **`0`** false mandatory overrides allowed.
6. **Animation / Design Guidance:** Frame Slide 5 in `#2563A6` engineering-blue styling with Atlas SVG vector badge; emphasize crisp padlock icon on disqualified mandatory gates.
7. **Speaker Notes:** *"Atlas handles unit normalization in deterministic Python — 13,800 volts equals 13.8 kilovolts every time — and disqualifies Apex because 31.5 kA fails the mandatory 40 kA short-circuit spec. That lock lives in Python, not just the UI."*

---

### Slide 6: Chrono — NetworkX Critical Path Schedule Intelligence
1. **Slide Title:** Chrono: Distinguishing Harmless Float From Real Delay Exposure
2. **Key Message:** Not every late vendor triggers project delay; CPM graph topology reveals exactly when float absorbs a slip or breaks target completion.
3. **Bullet Points:**
   - Ingests `CSV`, `JSON`, and `XLSX` schedules (`EV-14`, `EV-24`) and rejects cyclic or broken graphs (`EV-19`)
   - Computes forward (`ES`, `EF`) and backward (`LS`, `LF`) passes + Total Float in NetworkX
   - Simulates vendor-specific lead-time slips and downstream propagation (`max(0, slip - float)`)
   - Computes delay exposure (`USD`) strictly from explicit user/contractual delay rates (never guesses rates)
4. **Visual / Screenshot Suggestion:** `docs/assets/18_schedule_dag.png` showcasing the interactive red critical-path SVG DAG and float-absorption sliders.
5. **Live Data / Metrics:** `100%` CPM baseline (`3/3`) & simulation accuracy (`4/4`); demo `+20d` @ `$20K/day` illustrative assumption moves `VND-003` to Day `237` (`+$540K` scenario exposure).
6. **Animation / Design Guidance:** Accent Slide 6 in safety-orange `#F97316` with Chrono SVG vector badge; highlight critical-path nodes in bold red/amber borders.
7. **Speaker Notes:** *"Chrono builds a NetworkX directed acyclic graph of the substation build. Baseline finishes Day 196 against a 210-day target. Simulating a 20-day slip pushes Solstice Electric (`26 wks` baseline) to Day 237 — exposing +27 days of overrun."*

---

### Slide 7: Unified Decision Engine, Governance & Audit Trail
1. **Slide Title:** Cross-Agent Integrity: Fingerprint Staleness, Human Review & Full Audit
2. **Key Message:** Procurement decisions automatically invalidate when suppliers revise quotes and maintain an immutable paper trail.
3. **Bullet Points:**
   - Combines Bolt, Atlas, and Chrono runs via shared `project_id`, `vendor_id`, `document_version`, and SHA-256 package fingerprint
   - Detects stale results immediately if a PDF addendum or Revision 2 is uploaded (`EV-17`)
   - Degrades gracefully (`DEGRADED`) if schedule files are absent (`EV-18`) without crashing commercial/tech visibility
   - Preserves original extracted values + logs reviewer reasons & blocked override attempts in SQLite `audit_logs`
4. **Visual / Screenshot Suggestion:** Side-by-side composite of `docs/assets/20_decision_matrix_details.png` and `docs/assets/21_human_review_mandatory_lock.png`.
5. **Live Data / Metrics:** `11 / 11` decision & governance accuracy (`EV-01..EV-23`); `10` review items & `4` mandatory locks audited cleanly in `dc_switchgear_pkg`.
6. **Animation / Design Guidance:** Checklist/shield stamp showing `RECOMMENDED: VND-001 ($2,845,000)` paired with `NON-OVERRIDABLE MANDATORY LOCKS ENFORCED`.
7. **Speaker Notes:** *"Notice what happens if someone uploads a revised quotation: our SHA-256 package fingerprint immediately flags the decision as STALE. Buyers can clarify costs with cited evidence, but cannot bypass a failed mandatory safety gate."*

---

### Slide 8: Security, Hybrid AI Truth & Prompt-Injection Defense
1. **Slide Title:** Built for Hostile PDFs — Zero Mock AI, Strictly Sandboxed Extraction
2. **Key Message:** Offline structural determinism works at `$0` API spend, while optional `gpt-4o-mini` runs strictly behind sanitization, Pydantic, and citation checks.
3. **Bullet Points:**
   - **Honest AI Disclosure:** Offline `"deterministic_structural"` default (`0` tokens, `$0.00`); optional OpenAI `gpt-4o-mini` fallback wired via `httpx` (`LIVE_LLM_BASELINE = NOT_EXECUTED`)
   - **Upload Hardening:** `25 MiB` streaming abort (`413`), traversal sanitizing, magic-byte PDF verification, VBA macro `.xlsx`/`.xlsm` rejection (`EV-21`)
   - **Prompt Injection Defense (`EV-20`):** Strips bidi/control & hijack directives; tags untrusted text; deterministic Python gates cannot be hijacked
   - **Secret Hygiene:** `SecretStr` config, `0` leaked credentials across repo & media artifacts
4. **Visual / Screenshot Suggestion:** Clean 2-column Neubrutalist architecture box: `Untrusted Vendor PDF` -> `Sanitize + Fence` -> `Deterministic Parse (+ Optional GPT-4o-mini)` -> `Pydantic + Citation Check`.
5. **Live Data / Metrics:** **`0 / 24`** AmberGuard prompt-injection failures vs **`1`** naive baseline failure (`EV-20`).
6. **Animation / Design Guidance:** High-contrast `#202020` code pill showing `<UNTRUSTED_VENDOR_DOCUMENT>` fence and blocked `.xlsm`/`/JavaScript` upload stamps.
7. **Speaker Notes:** *"Supplier PDFs are untrusted user input. We verify magic bytes, strip VBA macros and bidi overrides, and run `deterministic_structural` extraction offline cleanly. Even if OpenAI is enabled, outputs only land if verified back to an exact source span."*

---

### Slide 9: Verified Benchmarks & Standalone FastMCP Interoperability
1. **Slide Title:** Measured Speed, Citation Proof, and 11 Live MCP Tools
2. **Key Message:** Reproducible offline benchmarks and live `StdioTransport` FastMCP verification prove agent reliability in sub-second workflows.
3. **Bullet Points:**
   - **Test Suites Passing:** `53/53` backend `pytest` (`0` skips) + `8/8` frontend SSR regression (`npm run build` clean)
   - **Held-Out Synthetic Accuracy (`24` cases):** `100%` across Bid (`29/29` fields, `36/36` BOQ), Technical (`63/63`), Schedule CPM (`6/6`), Decision (`11/11`), Citations (`171/171`)
   - **Paired Ablation (`N=9` quote-bearing):** **`9/9` (`100%`)** vs Naive Single-Pass **`1/9` (`11.1%`)**
   - **FastMCP (`StdioTransport`):** `11` registered tools (`5` canonical), `32` logged calls including graceful negative error handling; warm calls `< 100 ms` (`18.5–98.9 ms` on demo DB; `871 ms` cold `list_tools`)
4. **Visual / Screenshot Suggestion:** `docs/assets/24_mcp_registry_schema.png` + `docs/assets/07_overview_kpis.png` benchmark summary bar.
5. **Live Data / Metrics:** `530.91 ms` median workflow | `38.48 MB` peak memory | `171/171` verified citations | `32` logged MCP runs.
6. **Animation / Design Guidance:** Crisp KPI grid with clear footnotes disclosing synthetic dataset scope, `$0` offline mode, and paired `N=9` vs full `N=11` denominators.
7. **Speaker Notes:** *"Every claim in our deck traces to fresh test logs run today: 53 backend tests, 8 frontend regression checks, 171/171 verified citations, and 11 live FastMCP tools verified via external `StdioTransport`."*

---

### Slide 10: Roadmap, Deployment Readiness & Next Steps
1. **Slide Title:** Ready to Run Today — Built to Scale to Enterprise EPC Portfolios
2. **Key Message:** AmberGuard AI deploys cleanly today via Render + Vercel + Docker, with a clear engineering path from synthetic evaluation to enterprise production.
3. **Bullet Points:**
   - **Deploy-Ready & Live:** [https://amberguard-ai.vercel.app/](https://amberguard-ai.vercel.app/) (Frontend) | [https://amberguard-ai-api.onrender.com/api/v1/health](https://amberguard-ai-api.onrender.com/api/v1/health) (Backend API)
   - **Honest Known Limits:** Synthetic evaluation data today, no raster image OCR yet, SQLite single-writer scope, optional LLM live accuracy pending external key benchmarking
   - **Immediate Post-Hackathon Phases:** Raster OCR with bounding boxes -> Real anonymized tender validation -> PostgreSQL + S3 + OIDC RBAC -> `streamable-http` MCP connectors for Procore/ERP
   - **Try It & Watch:** [GitHub Repo](https://github.com/hitanshusince2004/AmberGuard-AI) | [Official Product Demo](https://youtu.be/-bqarCwUwlQ) | [Hindi Explainer](https://youtu.be/tz4S4gMNxM8)
4. **Visual / Screenshot Suggestion:** Clean architectural roadmap chevron (`Hackathon Audited Release -> OCR & Live LLM Eval -> Postgres/SSO Enterprise -> ERP MCP Sync`) framed by all 3 AmberGuard mascots.
5. **Live Data / Metrics:** `10` navigable UI routes | `3` specialist agents | `7` SQLite tables | `11` MCP tools | Complete public audit & documentation suite in `docs/`.
6. **Animation / Design Guidance:** Closing hero footer with high-contrast yellow button banner (`Try Sample Package -> Launch Workspace`) and crisp repo links.
7. **Speaker Notes:** *"AmberGuard AI proves that industrial procurement agents don't need hallucinated confidence — they need deterministic engineering math, immutable human governance, and auditable source coordinates. Thank you!"*
