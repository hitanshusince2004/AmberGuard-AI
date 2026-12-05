# AmberGuard AI — Screenshot & Visual Asset Provenance

**Strict Zero-Fabrication Policy:** Every UI screenshot, character illustration, QR code, and analytical chart embedded in `AmberGuard_AI_Final_Pitch_Deck.pptx` / `.pdf` and `devpost_gallery/*.png` is an authentic capture from the live production deployment (`https://amberguard-ai.vercel.app/` connected to `https://amberguard-ai-api.onrender.com/`) or deterministically generated directly from verified project outputs (`benchmarks/verified_results.json`, `Final Demo/evidence/API-responses-redacted/*.json`, `Explain Video/assets/characters/`). No synthetic mockups or Photoshopped UI states were created.

---

## 1. Live Production Application Screenshots (`assets/genuine_screenshots/`)

* **Capture Script:** `Final Presentation/source/capture_live_screenshots.py` (automated Playwright Chromium)
* **Target Deployment:** `https://amberguard-ai.vercel.app/` (backed by Render `PUBLIC_DEMO_MODE=true`)
* **Viewport & Scale:** `1440 x 900` logical pixels @ `device_scale_factor=2` (`2880 x 1800` native PNG)
* **Capture Run:** `2026-12-05` (`capture_manifest.json`)
* **Interactive Actions Performed Live Before Capture:**
  1. Navigated to `https://amberguard-ai.vercel.app/`, loaded sample switchgear package (`dc-ph2-swg-2026`), set `DELAY $/D` to `20000`, triggered `Run Complete Analysis`, waited for `"Running Pipeline..."` completion and `"USD 2,845,000"` population.
  2. Opened the slide-over `EvidenceDrawer` on Apex (`VND-002`) quotation citation `p.1` and clicked `Verify Against Source` (`Verified 100%`).
  3. Selected `Failed` specification filter on `Technical Compliance`.
  4. Applied interactive `+20d` What-If delivery slip on `Schedule Risk` and scrolled directly to the `NetworkX` Critical-Path DAG (`T-01..T-12`).
  5. Expanded Solstice (`VND-003`) `Details` row on `Decision Intelligence`.
  6. Opened `analyze_vendor_bids` JSON Parameter Schema on `MCP Integration`.

| Filename | Captured Route / Interaction | Verified Key Facts Shown | Used In Deck / Gallery |
| :--- | :--- | :--- | :--- |
| `01_live_landing_hero.png` | `/` Landing Hero | Live Agent status pill, Bolt/Atlas/Chrono crew card, `Launch Workspace` CTA | Slide 1, Gallery 01 |
| `02_live_agent_explorer.png` | `/` Character Explorer (`scroll_y=640`) | Interactive `Bolt / Atlas / Chrono` tabs (`bidrun_*` live backend state) | Gallery 03 |
| `03_live_overview_kpis.png` | `/overview` | `8` Active Docs, `3` Vendors, `1/3 Eligible`, `USD 2,845,000` Meridian `#1`, `Day 175-217`, `10` Open Review Alerts, `94%` Evidence Confidence | Gallery 02 |
| `04_live_overview_charts.png` | `/overview` (`scroll_y=680`) | Landed Cost & Schedule Comparison Charts | Archived / available |
| `05_live_bid_summary.png` | `/bid-intelligence` | Base vs Normalized Landed Cost (`Apex $2,565,000`, `Meridian $2,845,000`, `Solstice $3,120,000`) | Slide 4, Gallery 04 |
| `06_live_bid_exclusions.png` | `/bid-intelligence` (`scroll_y=620`) | Hidden commercial exclusions & conflicts breakdown | Archived / available |
| `07_live_evidence_drawer.png` | `/bid-intelligence` Drawer Open | `Verified 100%` PDF Coordinate Bounding-Box Map (`x0=52.2, y0=248.3...`) on `apex_power_systems_quotation.pdf` | Slide 4, Gallery 07 |
| `08_live_tech_summary.png` | `/technical-compliance` | `1/3 Eligible`, Meridian `7/7`, Apex `3` Mand Fails + `1` Missing, Solstice `1` Mand Fail | Archived / available |
| `09_live_tech_failed_gates.png` | `/technical-compliance` (`Failed` filter) | Non-overridable gate locks (`31.5 kA < 40 kA`, `Type 2A != 2B`, `Al != Cu`) | Slide 5, Gallery 05 |
| `10_live_schedule_baseline.png` | `/schedule-risk` | Baseline Day 196 vs Target Day 210 (`11/12` critical tasks) | Archived / available |
| `11_live_schedule_whatif.png` | `/schedule-risk` (`+20d` What-If) | `+20d @ $20,000/day` simulated KPI summary | Archived / available |
| `12_live_schedule_dag.png` | `/schedule-risk` (`scroll_y=1340`) | Interactive NetworkX Critical Path DAG (`T-01..T-12`) | Slide 6, Gallery 06 |
| `13_live_decision_top.png` | `/decision-intelligence` | Meridian `#1` conditional award summary & disclaimer | Archived / available |
| `14_live_decision_matrix.png` | `/decision-intelligence` (`Details`) | Vendor ranking matrix with `Low-Price Override Blocked` badge on Apex | Slide 7, Gallery 08 |
| `15_live_human_review.png` | `/human-review` | `Procurement Review Queue (14 of 14)` (`Open 10`, `Locked 4`) + read-only Public Demo lock notice | Slide 7, Gallery 08 |
| `16_live_audit_trail.png` | `/audit-trail` | `6` workflow pipeline steps + SHA-256 Document Version Tracking (`v1 Active`) | Gallery 09 |
| `17_live_mcp_registry.png` | `/mcp-integration` (`Inspect Schema`) | `amberguard-ai`, `11` Tools (`5` canonical), `stdio / streamable-http`, `/app/backend` Render config, `analyze_vendor_bids` schema | Slide 9, Gallery 09 |

---

## 2. Original Brand Artwork & Mascots (`assets/original_brand_assets/`)

| Asset | Original Source / Method | Used In |
| :--- | :--- | :--- |
| `bolt.png` | Direct lossless copy from `Explain Video/assets/characters/bolt.png` | Slides 1, 3, 4; Gallery 01 |
| `atlas.png` | Direct lossless copy from `Explain Video/assets/characters/atlas.png` | Slides 1, 3, 5; Gallery 01 |
| `chrono.png` | Direct lossless copy from `Explain Video/assets/characters/chrono.png` | Slides 1, 3, 6; Gallery 01 |
| `amberguard_shield.png` | 4x supersampled `512x512` RGBA PNG faithfully matching `frontend/src/components/ui/Icons.tsx` (`BrandShieldIcon`) | Slides 1–10 Header Logo; Gallery 01–10 |

---

## 3. Data Visualizations (`assets/charts/`, 300 DPI)

* **Generator:** `Final Presentation/source/generate_brand_qr_and_charts.py` (`matplotlib`, `#FFFEF8` / `#202020` Neubrutalist theme)
* `chart_exposure_breakdown.png` — Switchgear total exposure breakdown (`Base` + `Est. Adjustments` + `Target Delay @ $20K/d` from `decision_latest.json` / live UI) -> Slide 2, Gallery 04.
* `chart_schedule_timeline.png` — NetworkX CPM Substation Energization Forecast (`Day 175 / 182 / 196 / 217 / 237` vs `Day 210 Target M-08`) -> Slide 6, Gallery 06.
* `chart_benchmarks_and_latency.png` — Paired Offline Architectural Ablation (`9/9 vs 1/9`, `N=9`), Full Decision Suite (`11/11`), Citations (`171/171`), and Median Latencies (`530.91 ms` workflow, `23.48–117.69 ms` MCP `stdio`) directly from `benchmarks/verified_results.json` -> Slide 9, Gallery 10.

---

## 4. Scannable QR Codes (`assets/qr_codes/`, `ERROR_CORRECT_H`)

* `qr_live_app.png` -> `https://amberguard-ai.vercel.app/` (Slides 1, 10)
* `qr_github.png` -> `https://github.com/hitanshusince2004/AmberGuard-AI` (Slide 10)
* `qr_demo_video.png` -> `https://youtu.be/-bqarCwUwlQ` (Slides 1, 10)
* `qr_explainer_video.png` -> `https://youtu.be/tz4S4gMNxM8` (Slide 10)
