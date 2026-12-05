# AmberGuard AI — AI Implementation & Extraction Audit

**Audit Timestamp (UTC):** `2026-12-04T17:06:04Z`  
**Active Execution Mode:** `"deterministic_structural"` (offline; optional OpenAI key unset)  
**External LLM SDKs Installed:** None (`backend/requirements.txt` uses `httpx==0.29.0`; zero `openai`, `google-genai`, or `anthropic` packages)

---

## 1. Executive Answer for Technical Judges

> **Does AmberGuard AI actually use AI, or is it rules and determinism?**

AmberGuard AI uses a **hybrid neuro-symbolic / deterministic-first procurement architecture**:
1. **Default / Offline Path (`deterministic_structural`):** Document ingestion (`pymupdf`, `pdfplumber`, `openpyxl`), BOQ line matching, unit normalization (`V <-> kV`, `A <-> kA`, NEMA ranks and IEC IP codes tracked separately, duration conversion), NetworkX Critical Path Method (`ES`, `EF`, `LS`, `LF`, total float), financial exposure math, mandatory technical gating (routing cross-standard IP vs NEMA equivalence to human review), and exact substring/bounding-box citation verification execute **100% deterministically in Python** with **`0` LLM tokens** and **`$0.00` external API cost**.
2. **Optional LLM Semantic Augmentation (`gpt-4o-mini` via `httpx`):** Both `backend/app/services/bid_extractor.py` (`_try_llm_structured_extract`) and `backend/app/services/technical_extractor.py` (`_try_llm_submittal_extract`) include an explicit HTTP integration to `https://api.openai.com/v1/chat/completions` (`model: "gpt-4o-mini"`, `temperature: 0`, `response_format: {"type": "json_object"}`) activated **only** when `OPENAI_API_KEY` is provided in environment settings and `use_llm_if_configured=True`.
3. **Strict Anti-Hallucination & Guardrail Architecture:** Even when `OPENAI_API_KEY` is configured:
   - Untrusted document text first passes through `sanitize_untrusted_text()` (`backend/app/core/security.py`), stripping control characters, Unicode bidirectional overrides, and prompt-injection directives, and is wrapped inside `<UNTRUSTED_VENDOR_DOCUMENT>...</UNTRUSTED_VENDOR_DOCUMENT>`.
   - Responses must strictly parse into Pydantic models (`LLMQuotationPayload` / `LLMSubmittalPayload`).
   - Deterministic structural fields take priority: in `bid_extractor.py:1571-1574`, an LLM-suggested `quoted_headline` fills a gap **only if** missing structurally and `_cite_query()` verifies the numeric quote in source text; in `technical_extractor.py:720-739`, LLM-extracted claims fill gaps **only if** `_cite_query()` returns a verified `EvidenceCitation`.

---

## 2. Code-Level Audit Answers

| Audit Question | Verified Codebase Reality | Evidence / Location |
|---|---|---|
| **1. Which LLM libraries / HTTP calls exist?** | Zero vendor SDK packages; raw `httpx.Client.post` to OpenAI Chat Completions JSON mode (`gpt-4o-mini`). | `backend/requirements.txt`, `bid_extractor.py:1340-1391`, `technical_extractor.py:422-465` |
| **2. Are OpenAI, Gemini, or Anthropic APIs called?** | **OpenAI only** (`gpt-4o-mini`) is wired in HTTP code. `gemini_api_key` and `anthropic_api_key` exist as `Optional[SecretStr]` fields in `Settings` with **zero** HTTP implementation anywhere in `backend/app/`. | `backend/app/core/config.py`, `bid_extractor.py`, `technical_extractor.py` |
| **3. Where are LLM calls implemented?** | Bid commercial extraction fallback/gap-fill & Technical submittal obligation/claim extraction gap-fill. `ScheduleRisk` explicitly passes `use_llm_if_configured=False` (`schedule_risk.py:97`). | `bid_extractor.py:1340-1391`, `technical_extractor.py:422-465`, `schedule_risk.py:97` |
| **4. When do LLM vs deterministic paths execute?** | Deterministic structural parsing always runs first (`pymupdf` spans + `pdfplumber` tables + `openpyxl` workbooks). LLM HTTP call executes only if `settings.openai_api_key` is set and `use_llm_if_configured=True`. Schedule CPM and Unit Normalization never invoke an LLM. | `bid_extractor.py:1510-1633`, `technical_extractor.py:716-771`, `schedule_cpm.py`, `unit_normalizer.py` |
| **5. How do agents behave with vs without an API key?** | **Without key (audited offline mode):** `extraction_mode = "deterministic_structural"`, `0` network calls, `0` tokens, repeatable offline benchmarks. **With OpenAI key:** supplements unparsed commercial/technical narrative text under strict Pydantic + source-citation post-verification (not executed live in sandbox). | `benchmarks/results.json`, `benchmarks/verified_results.json` |
| **6. Is there any mocked/simulated AI response pretending to be an LLM?** | **No.** There are no hardcoded fake GPT responses or mock LLM strings. When no key is configured, the API reports `"deterministic_structural"` honestly in report metadata. | `bid_extractor.py`, `technical_extractor.py`, `benchmarks/verified_results.json` |
| **7. Are prompts hardened against untrusted PDF injection?** | **Yes.** `strip_prompt_injection_directives()` strips imperative hijack strings, control chars, and bidi chars (`EV-20` tests this), and text is fenced in `<UNTRUSTED_VENDOR_DOCUMENT>` with system instructions treating all document text as passive data. | `backend/app/core/security.py`, `bid_extractor.py:1350-1370`, `technical_extractor.py:430-455` |
| **8. Are LLM outputs schema-validated and source-verified?** | **Yes.** `json.loads` -> Pydantic `model_validate` -> `_cite_query()` source-span + bounding-box check (`verify_citation`). Uncited claims cannot become `CONFIRMED` or `COMPLIANT`. | `bid_extractor.py:1571-1574`, `technical_extractor.py:720-739`, `tests/test_schemas.py` |
| **9. What is purely deterministic Python vs AI-assisted?** | **100% Deterministic:** file security validation, PDF/XLSX/CSV/JSON extraction, regex/table normalization, unit conversion, NetworkX DAG/CPM forward & backward passes, landed-cost & exposure arithmetic, mandatory compliance gating, decision ranking, staleness fingerprinting, human-review locks, and citation verification. **AI-Assistable:** unstructured narrative bid/technical extraction when `OPENAI_API_KEY` is provided. | `schedule_cpm.py`, `unit_normalizer.py`, `decision_engine.py`, `evidence_verifier.py` |
| **10. Were live external LLM benchmarks executed?** | **`NOT_EXECUTED`.** No `OPENAI_API_KEY` was configured and external network is disabled in sandbox. Live GPT accuracy on unseen messy real-world scans, token throughput, and API dollar cost remain unmeasured (`tokens: 0`, `cost: $0.00`). | `benchmarks/verified_results.json` |

---

## 3. Epistemic Invariants Enforced Across Both Modes

- Default compliance state is `UNKNOWN` (`test_default_compliance_state_is_unknown`).
- Any non-`UNKNOWN` compliance assertion (`COMPLIANT`, `NON_COMPLIANT`, `CONFLICTING`) requires at least one verified `EvidenceCitation` (`test_non_unknown_compliance_requires_evidence_citation`).
- Missing values (`None` prices, missing mandatory specs, unknown daily delay rates) **never** coerce to `$0.00` or `COMPLIANT` (`test_missing_field_cannot_be_marked_compliant_or_have_value`, `test_json_schedule_what_if_simulation_and_no_invented_delay_cost`).
- Confidence scores (`0.0–1.0`) measure **evidence completeness and citation verification rate only** — never calibrated statistical probability.
