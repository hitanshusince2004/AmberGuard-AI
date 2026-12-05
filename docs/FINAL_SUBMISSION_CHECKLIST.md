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
- [x] **Deployment Configs Created:** [backend/Dockerfile](../backend/Dockerfile), [.dockerignore](../.dockerignore), [render.yaml](../render.yaml), [frontend/vercel.json](../frontend/vercel.json), [.gitattributes](../.gitattributes), updated [.env.example](../.env.example) and [backend/.env.example](../backend/.env.example)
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

## Part B — External Actions Required From User Before Submitting (Manual Steps)

- [ ] **1. Approve Git Push (`git push -u origin main`):**
  - Review the pre-push release report and explicitly approve pushing `main` to `https://github.com/hitanshusince2004/AmberGuard-AI.git`.
- [ ] **2. Upload & Obtain Public Demo Video URL (`[DEMO_VIDEO_URL]`):**
  - Upload your local demo video separately to YouTube (Unlisted/Public) and update the placeholder link in `README.md` and Devpost.
- [ ] **3. Optional Live Cloud Deploy (`[DEPLOYED_APP_URL]`):**
  - Deploy backend on Render via `render.yaml` (`AMBERGUARD_CORS_ORIGINS` set to your Vercel URL) and frontend on Vercel via `frontend/vercel.json` (`VITE_API_BASE_URL` set to your Render URL). Click **Load Sample Switchgear Package** once after initial cold start to populate sample docs.
- [ ] **4. Assemble & Export Pitch Deck Slides:**
  - Paste the 10-slide copy and `docs/assets/*.png` screenshots from [docs/PITCH_DECK_CONTENT.md](PITCH_DECK_CONTENT.md) into Canva/Figma/Google Slides using AmberGuard's `#FAF6DF` / `#FFCC00` / `#202020` theme.
- [ ] **5. Paste Devpost Submission & Submit Before Deadline:**
  - Copy verified copy from [docs/DEVPOST_SUBMISSION.md](DEVPOST_SUBMISSION.md), replace `[DEPLOYED_APP_URL]`, `[GITHUB_REPO_URL]`, and `[DEMO_VIDEO_URL]`, verify Track 03 (`Vertical Agents`), and submit before **December 6, 2026, 11:45 PM IST**.
