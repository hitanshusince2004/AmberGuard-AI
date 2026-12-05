# AmberGuard AI — Presentation & Gallery QA Report

**Inspection Date:** `2026-12-05`  
**Primary Deliverables Inspected:**
- `Final Presentation/output/AmberGuard_AI_Final_Pitch_Deck.pptx` (`5.70 MB`, `10` slides, `13.333" x 7.5"`, native editable vector shapes/tables/text/hyperlinks + speaker notes on all `10` slides)
- `Final Presentation/output/AmberGuard_AI_Final_Pitch_Deck.pdf` (`1.94 MB`, `10` pages verified via `PyMuPDF`, slides-only export via Microsoft PowerPoint `16.0` COM — ZERO speaker-notes pages, well under `15 MB` target / `35 MB` hard cap)
- `Final Presentation/previews/Slide_01.png` .. `Slide_10.png` (`1920 x 1080` rendered from exported PDF) & `All_Slides_Contact_Sheet.png`
- `Final Presentation/devpost_gallery/01_Hero_Cover.png` .. `10_Technical_Achievements.png` (`1800 x 1200`, exact `3:2` ratio, `0.31 MB – 0.50 MB` each, strictly `< 5 MB`)

---

## 1. Visual & Layout Audit Passes (Defect -> Fix Log)

1. **Matplotlib Chart Typography & Legend Collisions (Pass 1):**
   - *Detected:* `$2.565M ... +$175K` triggered Matplotlib math parsing (`2.565MNorm.`), `xlim` clipped long right-side labels, legend overlapped Solstice's bottom bar, `100% (171/171)` crossed right spine, and `Target M-08` overlapped the chart border and vertical dashed line (`zorder`).
   - *Resolved:* Disabled `text.parse_math`, moved exposure legend cleanly above plot (`ncol=3`), enlarged axis bounds (`xlim(0, 5.15)` / `(0, 340)` / `(0, 175)`), placed internal contrasting bar labels cleanly on left of `x=210`, and placed `Target M-08 = Day 210` yellow pill at `zorder=6`. Re-verified via visual `read_file`.
2. **Shield Icon Edge Anti-Aliasing (Pass 1):**
   - *Detected:* Initial `512x512` polygon draw showed slight raster aliasing.
   - *Resolved:* Re-rendered at `2048x2048` (`4x` supersampling) and Lanczos-downsampled cleanly to `512x512`.
3. **Live Playwright Screenshot State Timing & Drawer Navigation (Pass 1–2):**
   - *Detected:* Overview snapshot initially captured `"Running Pipeline..."`, EvidenceDrawer (`aria-label="Close panel"`) held focus via `aria-modal="true"`, sidebar links used `<nav> <a>` rather than `<aside> <button>`, and `scroll_y=780` clipped the NetworkX DAG below the vendor impact table.
   - *Resolved:* Added explicit wait until `"Running Pipeline..."` vanished + `"USD 2,845,000"` appeared, used `button[aria-label='Close panel']`, routed via `nav[aria-label='Primary sidebar navigation'] a:has-text(...)`, and adjusted DAG scroll to `scroll_y=1340`. Re-verified all 17 live captures (`2880 x 1800`).
4. **Slide 1 Link Contrast & Tagline Line-Wrap (Pass 2):**
   - *Detected:* Dark `#202020` button fill caused PowerPoint's default blue hyperlink styling on `"Live App (Vercel)"` to fail contrast, and `14.5pt` wrapped `"decision."` awkwardly onto line 2.
   - *Resolved:* Switched pill fill to AmberGuard `#FFCC00` (`C_YELLOW`) and adjusted tagline to `13.4pt` (`single crisp line`). Re-verified on `Slide_01.png`.
5. **Screenshot Caption Spacing on Slides 4, 6 & 7 (Pass 2):**
   - *Detected:* Bottom-edge Neubrutalist offset shadows (`+0.045"`) slightly touched monospace screenshot captions below.
   - *Resolved:* Trimmed vertical `max_h` by `0.07"–0.09"` on Slides 4, 6, and 7 and shifted captions down cleanly. Re-verified on `Slide_04.png`, `Slide_06.png`, `Slide_07.png`.
6. **Human Review Queue Total Reconciliation (Pass 2):**
   - *Detected:* Earlier pre-refactor snapshot in `workflow_latest.json` showed `15` items whereas live Vercel/Render run consistently renders `14` items (`10` open clarifications + `4` mandatory locks).
   - *Resolved:* Updated Slide 7 caption and reports to match live UI truth (`14` items: `10` Open, `4` Locked).
7. **Devpost Gallery `01_Hero_Cover.png` Card Padding (Pass 2):**
   - *Detected:* `"NetworkX CPM Schedule Risk"` inside Chrono's right mascot card touched the right card outline by ~2px.
   - *Resolved:* Adjusted card subtitle font size (`21 -> 19`), giving generous right margin.

---

## 2. Technical Fact-Checking & Policy Compliance Verification

- [x] **100% Synthetic Disclosure:** Explicitly stated on Slides 1, 2, 8, 9, 10 and Gallery 10 (`dc-ph2-swg-2026` & `EV-01..EV-24`).
- [x] **Offline Extraction & Zero-Cost Truthfulness:** `deterministic_structural` (`0` external tokens, `$0.00`) clearly distinguished from guarded `gpt-4o-mini` fallback (`NOT_EXECUTED` live) and unwired Gemini/Anthropic config keys (`0` HTTP handlers).
- [x] **Exact Ablation Framing:** Paired ablation **`9/9 vs 1/9`** (`N=9`) presented distinctly from AmberGuard's **`11/11`** full decision suite and explicitly labeled **not a live external LLM comparison**.
- [x] **Schema Accuracy:** Uses verified **`9` SQLite tables** (never `7`), **`10` navigable UI routes**, **`11` FastMCP tools (`5` canonical)**, and Meridian **`#1` conditional award candidate pending human review** (not final autonomous purchase order approval).
- [x] **QR & Link Verification:** All 4 QR PNGs generated with `ERROR_CORRECT_H`, dark `#202020` ink on `#FFFEF8` quiet zone; hyperlinks tested inside PPTX -> PDF (`pdf` size `1.94 MB`, `10` pages).
- [x] **Strict Workspace Boundary:** Zero edits made to `backend/`, `frontend/`, `README.md`, `Explain Video/`, `Final Demo/`, `.env`, or Git commits/pushes.

---

## 3. Unresolved Team Identity Blockers (Intentional Placeholders)

Only maintainer handle `hitanshusince2004` and `"Hitanshu"` (`README.md:248`) exist in the repository. **Full name, institution/company, and Student/Professional division are NOT present in any file** and remain intentionally preserved as editable placeholders on Slide 10:
- `[TEAM MEMBER FULL NAME]`
- `[COLLEGE / COMPANY]`
- `[CONFIRMED DIVISION]`
