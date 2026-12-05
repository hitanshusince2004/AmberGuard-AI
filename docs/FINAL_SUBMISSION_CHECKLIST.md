# AmberGuard AI — Final Hackathon Submission Checklist

**Competition:** Kaya AI Grand Challenge 2026 — Track 03 (Vertical Agents)  
**Submission Deadline:** December 6, 2026, 11:45 PM IST  

---

## Part A — Code, Tests, Security & Audit Deliverables (Completed & Verified)

- [x] **Backend Regression Suite:** `backend/.venv/Scripts/python.exe -m pytest -v` -> **`53 / 53` PASSED** (`0` skipped, `0` failed, `47.25s`)
- [x] **Frontend TypeScript Check:** `npm run lint` (`tsc -b --noEmit`) -> **`EXIT 0` PASS**
- [x] **Frontend Production Build:** `npm run build` (`vite build`) -> **`EXIT 0` PASS** (`55` modules, `1.32s`)
- [x] **Frontend UI Regression Tests:** `node --test tests/ui_regression.mjs` -> **`8 / 8` PASSED** (`0` skipped, `0` failed)
- [x] **24-Case Synthetic Held-Out Evaluation + Ablation:** `benchmarks/run_benchmarks.py` -> **`100%`** (`29/29` bid fields, `36/36` BOQ lines, `4/4` hidden costs `F1=1.0`, `63/63` technical checks, `6/6` schedule cases, `11/11` decision suite, `9/9` vs `1/9` paired offline heuristic ablation, `171/171` verified citations)
- [x] **Consolidated Benchmark Ledger:** Generated [benchmarks/verified_results.json](../benchmarks/verified_results.json) alongside [benchmarks/results.json](../benchmarks/results.json) and [benchmarks/summary.csv](../benchmarks/summary.csv)
- [x] **Standalone FastMCP Verification:** Verified `11` registered tools & `32` `StdioTransport` calls (`2` handled negative error cases) cleanly logged in SQLite `audit_logs` and [benchmarks/mcp_tool_logs.json](../benchmarks/mcp_tool_logs.json)
- [x] **Repo Hygiene & Secret Protection:** `.gitignore` excludes `.env*` (preserving `.env.example` templates), `*.db`, local video/audio/subtitle directories & artifacts, Playwright traces, `*.tsbuildinfo`, and local state; zero API keys present
- [x] **Deployment Configs Created:** [backend/Dockerfile](../backend/Dockerfile), [.dockerignore](../.dockerignore), [render.yaml](../render.yaml), [frontend/vercel.json](../frontend/vercel.json), [.gitattributes](../.gitattributes), [backend/.env.example](../backend/.env.example), and [frontend/.env.example](../frontend/.env.example)
- [x] **Complete Documentation Suite:**
  - [README.md](../README.md) (+ UI screenshots in `docs/assets/`)
  - [docs/FINAL_SUBMISSION_AUDIT.md](FINAL_SUBMISSION_AUDIT.md)
  - [docs/VERIFIED_BENCHMARKS.md](VERIFIED_BENCHMARKS.md) & [docs/EVALUATION_REPORT.md](EVALUATION_REPORT.md)
  - [docs/AI_IMPLEMENTATION_AUDIT.md](AI_IMPLEMENTATION_AUDIT.md)
  - [docs/MCP_VERIFICATION.md](MCP_VERIFICATION.md)
  - [docs/SECURITY_REVIEW.md](SECURITY_REVIEW.md)
  - [docs/DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
  - [docs/KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md)
  - [docs/JUDGE_QA.md](JUDGE_QA.md) (`27` tough technical Q&As)
  - [docs/DEVPOST_SUBMISSION.md](DEVPOST_SUBMISSION.md)
  - [docs/PITCH_DECK_CONTENT.md](PITCH_DECK_CONTENT.md) (`10` complete slide blueprints)

---

## Part B — External Actions (Deployment Published; Final Devpost Form Remaining)

- [x] **1. Push Clean Repository to GitHub (`main`):**
  - Published cleanly at [https://github.com/hitanshusince2004/AmberGuard-AI](https://github.com/hitanshusince2004/AmberGuard-AI) with zero video/audio/secret artifacts.
- [x] **2. Upload External Demo Videos on YouTube:**
  - Official Working Product Demonstration: [https://youtu.be/-bqarCwUwlQ](https://youtu.be/-bqarCwUwlQ)
  - Hindi Animated Explainer Film: [https://youtu.be/tz4S4gMNxM8](https://youtu.be/tz4S4gMNxM8)
- [x] **3. Deploy Live Public Demo (Render + Vercel):**
  - Frontend: [https://amberguard-ai.vercel.app/](https://amberguard-ai.vercel.app/)
  - Backend Health Check: [https://amberguard-ai-api.onrender.com/api/v1/health](https://amberguard-ai-api.onrender.com/api/v1/health) (`AMBERGUARD_PUBLIC_DEMO_MODE=true`, external LLMs unset).
- [ ] **4. Assemble & Export Pitch Deck Slides:**
  - Paste the 10-slide copy and `docs/assets/*.png` screenshots from [docs/PITCH_DECK_CONTENT.md](PITCH_DECK_CONTENT.md) into Canva/Figma/Google Slides using AmberGuard's `#FAF6DF` / `#FFCC00` / `#202020` theme.
- [ ] **5. Paste Devpost Submission & Submit Before Deadline:**
  - Copy verified links & narrative from [docs/DEVPOST_SUBMISSION.md](DEVPOST_SUBMISSION.md), verify Track 03 (`Vertical Agents`), and submit before **December 6, 2026, 11:45 PM IST**.
