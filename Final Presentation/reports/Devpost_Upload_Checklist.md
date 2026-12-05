# AmberGuard AI — Devpost Submission & Upload Checklist

**Competition:** Kaya AI Grand Challenge 2026 — The Dawn of Superintelligence  
**Track:** Track 03 — Vertical Agents  
**Submission Target:** `https://devpost.com/software/amberguard-ai-intelligent-procurement-agents`

---

## 1. Mandatory Team & Eligibility Verification (Action Required Before Submit)

Only the repository maintainer handle `hitanshusince2004` (`GitHub`) and the first name `"Hitanshu"` (`README.md:248`) exist in the workspace. Complete the following fields manually on Devpost AND inside `Final Presentation/output/AmberGuard_AI_Final_Pitch_Deck.pptx` Slide 10 (then re-export PDF if you want your personal details baked into the uploaded PDF):

- [ ] **`[TEAM MEMBER FULL NAME]`** — Enter official full legal/submission name.
- [ ] **`[COLLEGE / COMPANY]`** — Enter verified university/institution or employer.
- [ ] **`[CONFIRMED DIVISION]`** — Select verified Student vs. Professional division per hackathon rules.

---

## 2. Verified URLs & Assets Ready to Paste

| Devpost Form Field | Ready Value | Status |
| :--- | :--- | :--- |
| **Project Name** | `AmberGuard AI — Intelligent Procurement Agents` | Verified |
| **Elevator Pitch / Tagline** | `Three specialist agents. One evidence-backed procurement decision.` | Verified |
| **Live App URL** | `https://amberguard-ai.vercel.app/` | Verified Live |
| **API Health Check** | `https://amberguard-ai-api.onrender.com/api/v1/health` | Verified Live |
| **GitHub Repository** | `https://github.com/hitanshusince2004/AmberGuard-AI` | Verified |
| **Official Working Product Demo** | `https://youtu.be/-bqarCwUwlQ` | Verified |
| **Hindi Animated Explainer Video** | `https://youtu.be/tz4S4gMNxM8` | Verified |
| **Final Pitch Deck PDF** | `Final Presentation/output/AmberGuard_AI_Final_Pitch_Deck.pdf` (`10` pages, `< 2 MB`, no speaker notes) | Verified |
| **Editable Source Deck (Backup)** | `Final Presentation/output/AmberGuard_AI_Final_Pitch_Deck.pptx` (contains speaker notes on Slides 1–10) | Verified |

---

## 3. Devpost 10-Image Gallery (`Final Presentation/devpost_gallery/`, 1800×1200 3:2)

Upload in exact numerical order below. All 10 files are `1800 x 1200` PNGs (`0.31 MB – 0.50 MB`, well below Devpost's `5 MB` cap).

| Slot | File | Suggested Devpost Caption |
| :--- | :--- | :--- |
| **01** | `01_Hero_Cover.png` | **AmberGuard AI — Meet Your Smartest Construction Crew.** Live deployed Vercel interface alongside Bolt (`BID-01`), Atlas (`TEC-02`), and Chrono (`SCH-03`). |
| **02** | `02_Overview_Dashboard.png` | **Executive Control Room (`dc-ph2-swg-2026`).** Ranks Meridian Switchgear (`$2,845,000`, Day 175) #1 conditional award candidate (`1/3` technically eligible, `94%` evidence confidence). |
| **03** | `03_Agent_Crew.png` | **Interactive Specialist Crew.** Switch live between Bolt (Bid Intelligence), Atlas (Technical Compliance), and Chrono (NetworkX CPM Schedule Risk). |
| **04** | `04_Bolt_Bid_Intelligence.png` | **Bolt (`BID-01`): Landed Cost Normalization.** Reveals `+$175K` hidden EXW freight, FAT witness testing, and warranty conflicts on Apex (`$2.39M -> $2.565M`); `F1 = 1.0` on held-out hidden costs. |
| **05** | `05_Atlas_Technical_Compliance.png` | **Atlas (`TEC-02`): Non-Overridable Safety Locks.** Blocks Apex's `31.5 kA < 40 kA`, `Type 2A != 2B`, and aluminum busbar failures (`price_override_blocked = true`); `63/63` held-out spec accuracy. |
| **06** | `06_Chrono_Schedule_Risk.png` | **Chrono (`SCH-03`): NetworkX CPM DAG (`T-01..T-12`).** Models float absorption (`Meridian Day 175` vs `Baseline Day 196` vs `Solstice Day 217` `$140K` target overrun at `$20K/day`). |
| **07** | `07_Evidence_Citation_Verification.png` | **Slide-Over Source EvidenceDrawer (`171/171` Citations Verified).** Proves extracted commercial & technical lines against exact PDF bounding-box coordinates and SHA-256 hashes. |
| **08** | `08_Decision_Matrix_Human_Review.png` | **Decision Matrix & Human Review Governance.** Enforces non-overridable mandatory locks across `14` review items (`10` open clarifications, `4` locked safety fails) + SHA-256 staleness invalidation. |
| **09** | `09_MCP_Audit_Trail.png` | **FastMCP (`11` Tools) & Immutable Audit Trail.** Exposes `5` canonical procurement tools over `stdio`/`streamable-http` (`18.5-117.7 ms`) plus full version lineage in `9` SQLite tables. |
| **10** | `10_Technical_Achievements.png` | **Verified Held-Out Benchmarks & AI Transparency.** `53/53` pytest, `8/8` UI regression, `9/9 vs 1/9` paired offline ablation (`11/11` decision suite), `530.91 ms` workflow median in `deterministic_structural` mode (`$0.00`). |

---

## 4. Pre-Submit 60-Second Reviewer Dry Run

1. Open `https://amberguard-ai.vercel.app/` -> Click **Launch Workspace** -> **Load Sample Switchgear Data** -> Verify `DELAY $/D` = `20000` -> Click **Run Complete Analysis**.
2. Confirm Outcome Strip displays **Meridian Switchgear Corp. (`USD 2,845,000`)** conditional award candidate pending buyer review, **Apex Power Systems LLC** blocked on safety gates (`price_override_blocked`), and **Solstice** penalized for `+7d` Day 217 target overrun (`$140,000`).
3. Confirm **`Final Presentation/` remains excluded from Git push** unless intentionally desired (do NOT push video assets or local-only build files without reviewing `.gitignore`).
