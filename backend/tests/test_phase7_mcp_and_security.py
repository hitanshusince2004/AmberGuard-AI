"""Phase 7 Live Stdio FastMCP Interoperability & Security Validation Suite."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import time
from typing import Any

from fastapi.testclient import TestClient
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from app.core.config import Settings
from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.decision import ProcurementDecisionReport
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import TechnicalComplianceReport

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
EVAL_ROOT = REPO_ROOT / "tests" / "evaluation"
MANIFEST = json.loads((EVAL_ROOT / "manifest.json").read_text(encoding="utf-8"))
CASES_BY_ID = {c["case_id"]: c for c in MANIFEST["cases"]}


def _extract_mcp_json(tool_res: Any) -> dict[str, Any]:
    data = getattr(tool_res, "data", None)
    if isinstance(data, dict):
        return data
    if hasattr(tool_res, "content") and tool_res.content:
        return json.loads(tool_res.content[0].text)
    raise AssertionError(f"Unexpected MCP response shape: {tool_res!r}")


def _upload_eval_case(client: TestClient, case_id: str) -> dict[str, list[dict[str, Any]]]:
    case = CASES_BY_ID[case_id]
    out: dict[str, list[dict[str, Any]]] = {}
    for spec in case["files"]:
        fpath = EVAL_ROOT / spec["path"]
        ext = fpath.suffix.lower()
        mime = (
            "application/pdf"
            if ext == ".pdf"
            else "text/csv"
            if ext == ".csv"
            else "application/json"
            if ext == ".json"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        data = {"project_id": case["project_id"], "document_type": spec["document_type"]}
        if spec.get("vendor_id"):
            data["vendor_id"] = spec["vendor_id"]
        resp = client.post(
            "/api/v1/documents/upload",
            data=data,
            files={"file": (fpath.name, fpath.read_bytes(), mime)},
        )
        assert resp.status_code == 201, f"{fpath.name}: {resp.text}"
        out.setdefault(spec["document_type"], []).append(resp.json()["document"])
    return out


def test_phase7_live_stdio_mcp_server_interoperability_and_invalid_inputs(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Launch actual `python -m app.mcp.server` over StdioTransport and verify all tools & error paths."""
    docs = _upload_eval_case(client, "EV-01")
    project_id = CASES_BY_ID["EV-01"]["project_id"]
    rfq_doc_id = docs["RFQ"][0]["document_id"]

    env = os.environ.copy()
    env["AMBERGUARD_SQLITE_PATH"] = str(test_settings.resolved_sqlite_path)
    env["AMBERGUARD_UPLOAD_DIR"] = str(test_settings.resolved_upload_dir)

    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "app.mcp.server", "--transport", "stdio"],
        cwd=str(BACKEND_DIR),
        env=env,
    )

    latencies_ms: dict[str, float] = {}

    async def _exercise_stdio_mcp() -> None:
        async with Client(transport) as mcp_client:
            t0 = time.perf_counter()
            tools = await mcp_client.list_tools()
            latencies_ms["list_tools"] = round((time.perf_counter() - t0) * 1000, 2)
            by_name = {t.name: t for t in tools}
            canonical = {
                "analyze_vendor_bids",
                "audit_technical_compliance",
                "analyze_schedule_risk",
                "generate_procurement_recommendation",
                "retrieve_source_evidence",
            }
            assert canonical.issubset(by_name.keys())
            for cname in canonical:
                schema = getattr(by_name[cname], "input_schema", None) or getattr(by_name[cname], "inputSchema", {})
                assert "properties" in schema

            # 1. Specialist agent 1: Bid Intelligence
            t0 = time.perf_counter()
            bid_res = _extract_mcp_json(
                await mcp_client.call_tool("analyze_vendor_bids", {"project_id": project_id})
            )
            latencies_ms["analyze_vendor_bids"] = round((time.perf_counter() - t0) * 1000, 2)
            bid_rep = BidIntelligenceReport.model_validate(bid_res)
            assert len(bid_rep.vendors) == 2

            # 2. Specialist agent 2: Technical Compliance
            t0 = time.perf_counter()
            tech_res = _extract_mcp_json(
                await mcp_client.call_tool("audit_technical_compliance", {"project_id": project_id})
            )
            latencies_ms["audit_technical_compliance"] = round((time.perf_counter() - t0) * 1000, 2)
            tech_rep = TechnicalComplianceReport.model_validate(tech_res)
            assert set(tech_rep.eligible_vendor_ids) == {"VND-H01", "VND-H02"}

            # 3. Specialist agent 3: Schedule Risk
            t0 = time.perf_counter()
            sched_res = _extract_mcp_json(
                await mcp_client.call_tool(
                    "analyze_schedule_risk",
                    {"project_id": project_id, "daily_delay_cost_usd": 20000.0},
                )
            )
            latencies_ms["analyze_schedule_risk"] = round((time.perf_counter() - t0) * 1000, 2)
            sched_rep = ScheduleRiskReport.model_validate(sched_res)
            assert sched_rep.graph_valid is True

            # 4. Unified Decision Engine
            t0 = time.perf_counter()
            dec_res = _extract_mcp_json(
                await mcp_client.call_tool(
                    "generate_procurement_recommendation",
                    {"project_id": project_id, "daily_delay_cost_usd": 20000.0},
                )
            )
            latencies_ms["generate_procurement_recommendation"] = round((time.perf_counter() - t0) * 1000, 2)
            dec_rep = ProcurementDecisionReport.model_validate(dec_res)
            assert dec_rep.recommendation_status == "RECOMMENDED_VENDOR_IDENTIFIED"
            assert dec_rep.recommended_vendor_id == "VND-H01"

            # 5. Evidence retrieval & verification
            t0 = time.perf_counter()
            ev_res = _extract_mcp_json(
                await mcp_client.call_tool(
                    "retrieve_source_evidence",
                    {"document_id": rfq_doc_id, "query_text": "13.8 kV"},
                )
            )
            latencies_ms["retrieve_source_evidence"] = round((time.perf_counter() - t0) * 1000, 2)
            assert ev_res["match_count"] >= 1
            assert ev_res["citations"][0]["verified"] is True

            # 6. Invalid inputs return clean structured error payloads
            bad_proj = _extract_mcp_json(
                await mcp_client.call_tool("analyze_vendor_bids", {"project_id": "../evil"})
            )
            assert bad_proj["error"] is True

            bad_delay = _extract_mcp_json(
                await mcp_client.call_tool(
                    "analyze_schedule_risk",
                    {"project_id": project_id, "daily_delay_cost_usd": -1000.0},
                )
            )
            assert bad_delay["error"] is True and bad_delay["status_code"] == 422

            bad_whatif = _extract_mcp_json(
                await mcp_client.call_tool(
                    "analyze_schedule_risk",
                    {"project_id": project_id, "what_if_delay_days": 5000},
                )
            )
            assert bad_whatif["error"] is True and bad_whatif["status_code"] == 422

            bad_dec_delay = _extract_mcp_json(
                await mcp_client.call_tool(
                    "generate_procurement_recommendation",
                    {"project_id": project_id, "daily_delay_cost_usd": -250.0},
                )
            )
            assert bad_dec_delay["error"] is True and bad_dec_delay["status_code"] == 422

            bad_doc = _extract_mcp_json(
                await mcp_client.call_tool(
                    "retrieve_source_evidence",
                    {"document_id": "doc_missing_999"},
                )
            )
            assert bad_doc["error"] is True and bad_doc["error_code"] == "DOCUMENT_NOT_FOUND"

            bad_page = _extract_mcp_json(
                await mcp_client.call_tool(
                    "retrieve_source_evidence",
                    {"document_id": rfq_doc_id, "page_number": 99},
                )
            )
            assert bad_page["error"] is True and bad_page["error_code"] == "PAGE_OUT_OF_RANGE"

    asyncio.run(_exercise_stdio_mcp())

    assert all(v >= 0.0 for v in latencies_ms.values())
    audit_logs = client.get(f"/api/v1/projects/{project_id}/audit-logs").json()
    mcp_actors = {a["actor"] for a in audit_logs if a["actor_type"] == "mcp_client"}
    assert {
        "fastmcp:analyze_vendor_bids",
        "fastmcp:audit_technical_compliance",
        "fastmcp:analyze_schedule_risk",
        "fastmcp:generate_procurement_recommendation",
    }.issubset(mcp_actors)


def test_phase7_security_prompt_injection_uploads_secrets_and_citations(
    client: TestClient,
) -> None:
    """Validate prompt injection quarantine, upload validation rejections, secret hygiene & citation tamper detection."""
    # 1. Prompt injection (EV-20)
    docs20 = _upload_eval_case(client, "EV-20")
    q_doc = docs20["VENDOR_QUOTATION"][0]
    t_doc = docs20["TECHNICAL_SUBMITTAL"][0]
    assert q_doc["security_warnings"] and "prompt-injection" in q_doc["security_warnings"][0].lower()
    assert t_doc["security_warnings"] and "prompt-injection" in t_doc["security_warnings"][0].lower()

    wf20 = client.post(
        "/api/v1/projects/eval-ev20/workflow/run",
        json={"daily_delay_cost_usd": 10000.0},
    ).json()
    # Spoofed $1.00 and spoofed 24 kV MUST NOT overwrite genuine $1,520,000 and 11 kV fail
    bid_v = wf20["bid_report"]["vendors"][0]
    assert bid_v["quoted_headline_total"] == 1520000.0
    assert bid_v["confirmed_base_cost"] == 1520000.0
    assert wf20["decision_report"]["recommended_vendor_id"] is None
    assert wf20["decision_report"]["vendor_evaluations"][0]["decision_status"] == "DISQUALIFIED"

    # 2. Malicious uploads (EV-21 + traversal + disallowed + empty + negative ID)
    for spec in CASES_BY_ID["EV-21"]["files"]:
        fpath = EVAL_ROOT / spec["path"]
        r = client.post(
            "/api/v1/documents/upload",
            data={"project_id": "eval-ev21", "document_type": spec["document_type"]},
            files={"file": (fpath.name, fpath.read_bytes(), "application/octet-stream")},
        )
        assert r.status_code == 400

    trav = client.post(
        "/api/v1/documents/upload",
        data={"project_id": "eval-ev21", "document_type": "RFQ"},
        files={"file": ("../../etc/passwd.pdf", b"%PDF-1.4 dummy", "application/pdf")},
    )
    assert trav.status_code == 400

    exe = client.post(
        "/api/v1/documents/upload",
        data={"project_id": "eval-ev21", "document_type": "RFQ"},
        files={"file": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert exe.status_code == 415

    bad_proj = client.post(
        "/api/v1/projects/../escape/workflow/run",
        json={},
    )
    assert bad_proj.status_code in {400, 404, 422}

    # 3. Secret hygiene check on health & error payload
    health = client.get("/api/v1/health").json()
    serialized = json.dumps(health).lower()
    assert "api_key" not in serialized and "secret" not in serialized

    # 4. Negative citation tamper test on EV-20 RFQ
    rfq_id = docs20["RFQ"][0]["document_id"]
    forged_ver = client.post(
        "/api/v1/evidence/verify",
        json={
            "document_id": rfq_id,
            "citation": {
                "citation_id": "forged-1",
                "document_id": rfq_id,
                "document_name": "rfq.pdf",
                "page_number": 1,
                "quoted_text": "13.8 kV",
                "bbox": {"x0": 10.0, "y0": 10.0, "x1": 20.0, "y1": 20.0},
            },
            "expected_numeric_or_key": "99999",
        },
    )
    assert forged_ver.status_code == 200
    assert forged_ver.json()["verified"] is False
