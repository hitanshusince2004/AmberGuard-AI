"""Comprehensive Phase 5 tests covering Decision Engine, Multi-Agent Workflow,
Staleness, Human Review Trustworthiness, FastMCP Client Interoperability,
and all evaluation edge cases.
"""

from __future__ import annotations

import asyncio
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
from fastmcp import Client
import pytest
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

from app.core.config import Settings
from app.mcp.server import mcp
from app.schemas.decision import (
    HumanReviewDecisionRecord,
    ProcurementDecisionReport,
    WorkflowExecutionReport,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"
APP_DIR = REPO_ROOT / "backend" / "app"


def _build_pdf(story_items) -> bytes:
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=LETTER).build(story_items)
    return buf.getvalue()


def _make_unseen_rfq() -> bytes:
    st = getSampleStyleSheet()
    tbl = Table(
        [
            ["Req ID", "Category", "Parameter", "Required Specification", "Criticality"],
            ["REQ-P5-01", "Voltage", "System Voltage", ">= 15 kV", "MANDATORY"],
            ["REQ-P5-02", "Current", "Continuous Current", ">= 2000 A", "MANDATORY"],
            ["REQ-P5-03", "Fault", "Short-Circuit Rating", ">= 40 kA", "MANDATORY"],
            ["REQ-P5-04", "Conductor", "Busbar Material", "Copper (Cu)", "MANDATORY"],
        ]
    )
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    boq = Table(
        [
            ["Line", "Item Code", "Description", "Qty", "Unit"],
            ["10", "SWG-15KV", "15 kV 2000A Switchgear Lineup", "1", "lot"],
        ]
    )
    boq.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    return _build_pdf(
        [
            Paragraph("UNSEEN RFQ: P5-SWG-TEST-01 | Required Incoterms: DDP Site", st["Heading2"]),
            boq,
            tbl,
        ]
    )


def _make_quotation_pdf(
    *,
    vendor_name: str,
    vendor_id: str,
    base_price_str: str,
    incoterms: str = "DDP Site",
    lead_time: str = "18 weeks",
    extra_clauses: list[str] | None = None,
) -> bytes:
    st = getSampleStyleSheet()
    items = [
        Paragraph(f"QUOTATION — Vendor: {vendor_name} (Vendor ID: {vendor_id})", st["Heading3"]),
        Paragraph(f"Incoterms: {incoterms}", st["Normal"]),
        Paragraph(f"Lead Time: {lead_time}", st["Normal"]),
        Paragraph(f"Total Quoted Price: {base_price_str}", st["Normal"]),
        Table(
            [
                ["Line", "Item Code", "Description", "Qty", "Unit", "Unit Price", "Extended Price"],
                ["10", "SWG-15KV", "15 kV 2000A Switchgear Lineup", "1", "lot", base_price_str, base_price_str],
            ],
            style=TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]),
        ),
    ]
    for cl in extra_clauses or []:
        items.append(Paragraph(cl, st["Normal"]))
    return _build_pdf(items)


def _make_submittal_pdf(
    *,
    vendor_name: str,
    vendor_id: str,
    voltage: str = "15 kV",
    current: str = "2000 A",
    fault: str = "40 kA",
    material: str = "Copper (Cu)",
    extra_note_page2: str | None = None,
) -> bytes:
    st = getSampleStyleSheet()
    rows = [
        ["Req ID", "Parameter", "Proposed Specification"],
        ["REQ-P5-01", "System Voltage", voltage],
        ["REQ-P5-02", "Continuous Current", current],
        ["REQ-P5-03", "Short-Circuit Rating", fault],
        ["REQ-P5-04", "Busbar Material", material],
    ]
    story = [
        Paragraph(f"TECHNICAL SUBMITTAL — Vendor: {vendor_name} (Vendor ID: {vendor_id})", st["Heading3"]),
        Table(rows, style=TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)])),
    ]
    if extra_note_page2:
        story.append(PageBreak())
        story.append(Paragraph(extra_note_page2, st["Normal"]))
    return _build_pdf(story)


def _make_parallel_schedule_csv(target_day: int = 135) -> bytes:
    # Civil critical baseline path = 130d (START -> CIVIL -> RIGGING -> COMMISSION)
    # Equipment branch = 80d + 20d = 100d -> 30d intrinsic float vs 130d baseline
    return (
        f"# target_completion_day={target_day}\n"
        "task_id,wbs_code,name,duration_days,predecessors,equipment_ref,is_delivery_milestone\n"
        "START,1.0,Award PO,0,,false,\n"
        "CIVIL,1.1,Site Civil Pad,110,START,,false\n"
        "EQ_DELIV,1.2,Switchgear Delivery to Site,80,START,SWG-15KV,true\n"
        "RIGGING,1.3,Switchgear Rigging,10,CIVIL;EQ_DELIV,,false\n"
        "COMMISSION,1.4,Testing & Commissioning,10,RIGGING,,false\n"
    ).encode("utf-8")


def _extract_mcp_json(tool_res) -> dict:
    data = getattr(tool_res, "data", None)
    if isinstance(data, dict):
        return data
    if hasattr(tool_res, "content") and tool_res.content:
        return json.loads(tool_res.content[0].text)
    raise AssertionError(f"Unexpected MCP response shape: {tool_res!r}")


def test_decision_engine_synthetic_switchgear_and_cheapest_non_compliant_blocked(
    client: TestClient,
) -> None:
    project_id = "p5-synth-workflow"
    load_resp = client.post(
        f"/api/v1/projects/{project_id}/load-sample-switchgear",
        params={"include_technical": "true", "include_schedule": "true"},
    )
    assert load_resp.status_code == 200
    assert load_resp.json()["count"] == 8

    wf_resp = client.post(
        f"/api/v1/projects/{project_id}/workflow/run",
        json={"daily_delay_cost_usd": 20000.0},
    )
    assert wf_resp.status_code == 200, wf_resp.text
    wf = WorkflowExecutionReport.model_validate(wf_resp.json())

    assert [s.step_name for s in wf.steps] == [
        "document_verification",
        "bid_intelligence",
        "technical_compliance",
        "schedule_risk",
        "decision_engine",
        "human_review_queue",
    ]
    assert wf.decision_report is not None
    dec = wf.decision_report
    assert dec.package_integrity_status == "VALID"
    assert dec.any_agent_stale is False
    assert len(wf.audit_logs) >= 6

    tech_gt = json.loads(
        (GROUND_TRUTH_DIR / "technical_compliance.json").read_text(encoding="utf-8")
    )
    comm_gt = json.loads(
        (GROUND_TRUTH_DIR / "commercial_quotations.json").read_text(encoding="utf-8")
    )
    expected_winner = next(
        v["vendor_id"] for v in tech_gt["vendors"] if v["mandatory_failures"] == 0
    )
    cheapest_vendor_id = min(
        comm_gt["vendors"], key=lambda v: v["quoted_subtotal"]
    )["vendor_id"]
    cheapest_tech = next(
        v for v in tech_gt["vendors"] if v["vendor_id"] == cheapest_vendor_id
    )
    assert cheapest_tech["mandatory_failures"] > 0

    assert dec.recommendation_status == "RECOMMENDED_VENDOR_IDENTIFIED"
    assert dec.recommended_vendor_id == expected_winner

    by_id = {v.vendor_id: v for v in dec.vendor_evaluations}
    assert by_id[cheapest_vendor_id].decision_status == "DISQUALIFIED"
    assert by_id[cheapest_vendor_id].disqualified_for_mandatory_non_compliance is True
    assert by_id[cheapest_vendor_id].price_override_blocked is True
    assert by_id[expected_winner].decision_status == "RECOMMENDED"
    assert by_id[expected_winner].rank == 1
    assert len(by_id[expected_winner].calculation_breakdown) >= 3
    assert len(by_id[expected_winner].cost_breakdown.double_counting_guards) >= 2


def test_hidden_costs_vs_schedule_exposure_tradeoff_and_unknown_delay_cost(
    client: TestClient,
) -> None:
    project_id = "p5-tradeoff-unseen"
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        ("sched.csv", _make_parallel_schedule_csv(135), "PROJECT_SCHEDULE"),
        # Vendor A: Low base $900k + $75k hidden excluded test scope ($975k landed), + optional $15k (not double-counted),
        # AND 150d DDP lead time -> 150+10+10 = 170d finish vs target 135d (+35d overrun)
        (
            "q_alpha.pdf",
            _make_quotation_pdf(
                vendor_name="Alpha LowBid Works",
                vendor_id="VND-ALP",
                base_price_str="$900,000.00",
                lead_time="150 days DDP",
                extra_clauses=[
                    "Factory Witness Testing excluded from base bid (estimated $75,000.00).",
                    "Optional adder available for spare relays ($15,000.00).",
                ],
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t_alpha.pdf",
            _make_submittal_pdf(vendor_name="Alpha LowBid Works", vendor_id="VND-ALP"),
            "TECHNICAL_SUBMITTAL",
        ),
        # Vendor B: Higher base $1,120k all-inclusive, 80d DDP (on baseline critical path -> Day 130, 0d overrun!)
        (
            "q_beta.pdf",
            _make_quotation_pdf(
                vendor_name="Beta FastBuild Corp",
                vendor_id="VND-BET",
                base_price_str="$1,120,000.00",
                lead_time="80 days DDP",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t_beta.pdf",
            _make_submittal_pdf(vendor_name="Beta FastBuild Corp", vendor_id="VND-BET"),
            "TECHNICAL_SUBMITTAL",
        ),
    ):
        mime = "text/csv" if doc_type == "PROJECT_SCHEDULE" else "application/pdf"
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": project_id, "document_type": doc_type},
                files={"file": (fname, blob, mime)},
            ).status_code
            == 201
        )

    # 1. Run with daily_delay_cost_usd = None (unknown daily delay cost)
    wf_unknown = WorkflowExecutionReport.model_validate(
        client.post(f"/api/v1/projects/{project_id}/workflow/run", json={}).json()
    )
    dec_unknown = wf_unknown.decision_report
    assert dec_unknown is not None
    by_unk = {v.vendor_id: v for v in dec_unknown.vendor_evaluations}

    # Verify hidden exclusion quantified & optional adder NOT double-counted into landed cost
    assert by_unk["VND-ALP"].cost_breakdown.confirmed_base_cost == 900000.0
    assert by_unk["VND-ALP"].cost_breakdown.estimated_commercial_adjustments == 75000.0
    assert by_unk["VND-ALP"].cost_breakdown.normalized_landed_cost == 975000.0
    assert by_unk["VND-ALP"].cost_breakdown.optional_adders_excluded == 15000.0

    # Daily delay cost unknown MUST NOT be treated as $0 for Alpha's +35d overrun!
    assert by_unk["VND-ALP"].cost_breakdown.target_overrun_days == 35
    assert by_unk["VND-ALP"].cost_breakdown.schedule_exposure_vs_target_usd is None
    assert by_unk["VND-ALP"].cost_breakdown.schedule_exposure_status == "UNKNOWN_DAILY_DELAY_COST"
    assert by_unk["VND-ALP"].cost_breakdown.total_estimated_procurement_exposure_usd is None

    # Beta has 0d target overrun -> $0 confirmed target overrun exposure, but Alpha has lower landed cost ($975k < $1,120k),
    # so Decision Engine refuses to auto-pick Beta without knowing daily_delay_cost_usd!
    assert dec_unknown.recommendation_status == "NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE"
    assert dec_unknown.recommended_vendor_id is None

    # 2. Now user supplies daily_delay_cost_usd = $15,000/day
    # Alpha total = $975,000 + (35 * $15,000 = $525,000) = $1,500,000
    # Beta total  = $1,120,000 + $0 = $1,120,000 -> More expensive base price has LOWER total exposure!
    dec_costed = ProcurementDecisionReport.model_validate(
        client.post(
            f"/api/v1/projects/{project_id}/decision/evaluate",
            json={"daily_delay_cost_usd": 15000.0},
        ).json()
    )
    by_c = {v.vendor_id: v for v in dec_costed.vendor_evaluations}
    assert by_c["VND-ALP"].cost_breakdown.schedule_exposure_vs_target_usd == 525000.0
    assert by_c["VND-ALP"].cost_breakdown.total_estimated_procurement_exposure_usd == 1500000.0
    assert by_c["VND-BET"].cost_breakdown.total_estimated_procurement_exposure_usd == 1120000.0
    assert dec_costed.recommendation_status == "RECOMMENDED_VENDOR_IDENTIFIED"
    assert dec_costed.recommended_vendor_id == "VND-BET"
    assert by_c["VND-BET"].rank == 1
    assert by_c["VND-ALP"].rank == 2


def test_float_absorption_missing_mandatory_all_ineligible_and_conflicting_docs(
    client: TestClient,
) -> None:
    # Part A: Delivery delay absorbed by float -> $0 project delay exposure
    p_float = "p5-float-absorbed"
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        ("sched.csv", _make_parallel_schedule_csv(135), "PROJECT_SCHEDULE"),
        (
            "q.pdf",
            _make_quotation_pdf(
                vendor_name="FloatMargin Electric LLC",
                vendor_id="VND-FLT",
                base_price_str="$1,000,000.00",
                lead_time="95 days DDP",  # +15d later than 80d baseline, absorbed by 30d float!
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t.pdf",
            _make_submittal_pdf(vendor_name="FloatMargin Electric LLC", vendor_id="VND-FLT"),
            "TECHNICAL_SUBMITTAL",
        ),
    ):
        mime = "text/csv" if doc_type == "PROJECT_SCHEDULE" else "application/pdf"
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": p_float, "document_type": doc_type},
                files={"file": (fname, blob, mime)},
            ).status_code
            == 201
        )
    wf_f = WorkflowExecutionReport.model_validate(
        client.post(
            f"/api/v1/projects/{p_float}/workflow/run",
            json={"daily_delay_cost_usd": 25000.0},
        ).json()
    )
    assert wf_f.decision_report is not None
    assert wf_f.decision_report.recommended_vendor_id == "VND-FLT"
    ev_f = wf_f.decision_report.vendor_evaluations[0]
    assert ev_f.cost_breakdown.baseline_delay_days == 0
    assert ev_f.cost_breakdown.target_overrun_days == 0
    assert ev_f.cost_breakdown.schedule_exposure_vs_target_usd == 0.0

    # Part B: All vendors ineligible (1 missing mandatory spec, 1 conflicting mandatory spec)
    p_inelig = "p5-all-ineligible"
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        ("sched.csv", _make_parallel_schedule_csv(135), "PROJECT_SCHEDULE"),
        (
            "q1.pdf",
            _make_quotation_pdf(
                vendor_name="OmitSpec Power Co",
                vendor_id="VND-OMIT",
                base_price_str="$850,000.00",
                lead_time="80 days DDP",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t1.pdf",
            _make_submittal_pdf(
                vendor_name="OmitSpec Power Co",
                vendor_id="VND-OMIT",
                material="TBD / Not specified",  # Mandatory material missing -> UNKNOWN
            ),
            "TECHNICAL_SUBMITTAL",
        ),
        (
            "q2.pdf",
            _make_quotation_pdf(
                vendor_name="ConflictSwitch Inc",
                vendor_id="VND-CONF",
                base_price_str="$920,000.00",
                lead_time="80 days DDP",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t2.pdf",
            _make_submittal_pdf(
                vendor_name="ConflictSwitch Inc",
                vendor_id="VND-CONF",
                fault="40 kA symmetrical",
                extra_note_page2="2.1 Engineering Note: Short-circuit withstand in this frame is derated to 31.5 kA.",
            ),
            "TECHNICAL_SUBMITTAL",
        ),
    ):
        mime = "text/csv" if doc_type == "PROJECT_SCHEDULE" else "application/pdf"
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": p_inelig, "document_type": doc_type},
                files={"file": (fname, blob, mime)},
            ).status_code
            == 201
        )
    wf_i = WorkflowExecutionReport.model_validate(
        client.post(
            f"/api/v1/projects/{p_inelig}/workflow/run",
            json={"daily_delay_cost_usd": 20000.0},
        ).json()
    )
    dec_i = wf_i.decision_report
    assert dec_i is not None
    assert dec_i.recommendation_status == "NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR"
    assert dec_i.recommended_vendor_id is None
    assert all(not v.eligible for v in dec_i.vendor_evaluations)
    assert any("REQ-P5-03" in q.target_key for q in dec_i.human_review_queue)
    assert any("REQ-P5-04" in q.target_key for q in dec_i.human_review_queue)


def test_staleness_after_document_update_and_partial_agent_failure(
    client: TestClient,
) -> None:
    # Part A: Staleness detection when vendor quotation v2 supersedes v1
    p_stale = "p5-staleness"
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        ("sched.csv", _make_parallel_schedule_csv(135), "PROJECT_SCHEDULE"),
        (
            "q_v1.pdf",
            _make_quotation_pdf(
                vendor_name="RevCheck Switchgear",
                vendor_id="VND-REV",
                base_price_str="$1,050,000.00",
                lead_time="80 days DDP",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t_v1.pdf",
            _make_submittal_pdf(vendor_name="RevCheck Switchgear", vendor_id="VND-REV"),
            "TECHNICAL_SUBMITTAL",
        ),
    ):
        mime = "text/csv" if doc_type == "PROJECT_SCHEDULE" else "application/pdf"
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": p_stale, "document_type": doc_type},
                files={"file": (fname, blob, mime)},
            ).status_code
            == 201
        )

    wf1 = WorkflowExecutionReport.model_validate(
        client.post(
            f"/api/v1/projects/{p_stale}/workflow/run",
            json={"daily_delay_cost_usd": 10000.0},
        ).json()
    )
    assert wf1.decision_report is not None
    assert wf1.decision_report.package_integrity_status == "VALID"
    assert wf1.decision_report.recommended_vendor_id == "VND-REV"

    # Upload revised v2 quotation
    v2_resp = client.post(
        "/api/v1/documents/upload",
        data={"project_id": p_stale, "document_type": "VENDOR_QUOTATION", "vendor_id": "VND-REV"},
        files={
            "file": (
                "q_v2.pdf",
                _make_quotation_pdf(
                    vendor_name="RevCheck Switchgear",
                    vendor_id="VND-REV",
                    base_price_str="$1,090,000.00",
                    lead_time="80 days DDP",
                ),
                "application/pdf",
            )
        },
    )
    assert v2_resp.status_code == 201
    assert v2_resp.json()["document"]["document_version"] == 2
    assert v2_resp.json()["document"]["is_active_version"] is True

    # Prior decision check becomes STALE immediately and blocks recommendation
    stale_dec = ProcurementDecisionReport.model_validate(
        client.get(f"/api/v1/projects/{p_stale}/decision/latest").json()
    )
    assert stale_dec.any_agent_stale is True
    assert stale_dec.package_integrity_status == "STALE_NEEDS_RERUN"
    assert stale_dec.recommendation_status == "NO_RECOMMENDATION_STALE_OR_PARTIAL"
    assert stale_dec.recommended_vendor_id is None
    assert any("superseded v1" in w for w in stale_dec.stale_warnings)

    # Re-run full workflow -> cleanly picks up v2 price ($1,090,000) and becomes VALID
    wf2 = WorkflowExecutionReport.model_validate(
        client.post(
            f"/api/v1/projects/{p_stale}/workflow/run",
            json={"daily_delay_cost_usd": 10000.0},
        ).json()
    )
    assert wf2.decision_report is not None
    assert wf2.decision_report.package_integrity_status == "VALID"
    assert wf2.decision_report.vendor_evaluations[0].cost_breakdown.confirmed_base_cost == 1090000.0

    # Part B: Partial failure when Schedule Risk fails (no PROJECT_SCHEDULE uploaded)
    p_part = "p5-partial-fail"
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        (
            "q.pdf",
            _make_quotation_pdf(
                vendor_name="NoSched Electric",
                vendor_id="VND-NOS",
                base_price_str="$950,000.00",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t.pdf",
            _make_submittal_pdf(vendor_name="NoSched Electric", vendor_id="VND-NOS"),
            "TECHNICAL_SUBMITTAL",
        ),
    ):
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": p_part, "document_type": doc_type},
                files={"file": (fname, blob, "application/pdf")},
            ).status_code
            == 201
        )
    wf_p = WorkflowExecutionReport.model_validate(
        client.post(f"/api/v1/projects/{p_part}/workflow/run", json={}).json()
    )
    assert wf_p.status == "PARTIAL_FAILURE"
    steps = {s.step_name: s for s in wf_p.steps}
    assert steps["bid_intelligence"].status == "completed"
    assert steps["technical_compliance"].status == "completed"
    assert steps["schedule_risk"].status == "failed"
    assert wf_p.decision_report is not None
    assert wf_p.decision_report.package_integrity_status == "PARTIAL_AGENT_FAILURE"
    assert wf_p.decision_report.recommended_vendor_id is None


def test_human_review_verification_preserves_original_and_blocks_mandatory_override(
    client: TestClient,
) -> None:
    project_id = "p5-human-review"
    # Vendor Fail: fails mandatory voltage (11 kV < 15 kV)
    # Vendor Clarify: omits mandatory busbar material (TBD), quotes EXW without delivery days,
    # PLUS uploads an addendum PDF clarifying Copper busbar & 80 days DDP!
    addendum_pdf = _build_pdf(
        [
            Paragraph(
                "ADDENDUM #1 — Vendor: ClarifyPower Systems (Vendor ID: VND-CLR)\n"
                "Clarification 1: Main busbar material is 100% Electrolytic Copper (Cu).\n"
                "Clarification 2: Binding delivery commitment is 80 calendar days DDP site.",
                getSampleStyleSheet()["Normal"],
            )
        ]
    )

    uploads = {}
    for fname, blob, doc_type in (
        ("rfq.pdf", _make_unseen_rfq(), "RFQ"),
        ("sched.csv", _make_parallel_schedule_csv(135), "PROJECT_SCHEDULE"),
        (
            "q_fail.pdf",
            _make_quotation_pdf(
                vendor_name="LowVolt Bargain Ltd",
                vendor_id="VND-FAIL",
                base_price_str="$780,000.00",
                lead_time="75 days DDP",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t_fail.pdf",
            _make_submittal_pdf(
                vendor_name="LowVolt Bargain Ltd",
                vendor_id="VND-FAIL",
                voltage="11 kV",  # Fails mandatory >= 15 kV!
            ),
            "TECHNICAL_SUBMITTAL",
        ),
        (
            "q_clr.pdf",
            _make_quotation_pdf(
                vendor_name="ClarifyPower Systems",
                vendor_id="VND-CLR",
                base_price_str="$1,020,000.00",
                incoterms="EXW Factory",
                lead_time="Schedule TBD pending confirmation",
            ),
            "VENDOR_QUOTATION",
        ),
        (
            "t_clr.pdf",
            _make_submittal_pdf(
                vendor_name="ClarifyPower Systems",
                vendor_id="VND-CLR",
                material="TBD / Pending",  # Missing initially
            ),
            "TECHNICAL_SUBMITTAL",
        ),
        ("addendum_clr.pdf", addendum_pdf, "ADDENDUM"),
    ):
        mime = "text/csv" if doc_type == "PROJECT_SCHEDULE" else "application/pdf"
        r = client.post(
            "/api/v1/documents/upload",
            data={
                "project_id": project_id,
                "document_type": doc_type,
                "vendor_id": "VND-CLR" if fname == "addendum_clr.pdf" else "",
            },
            files={"file": (fname, blob, mime)},
        )
        assert r.status_code == 201
        uploads[fname] = r.json()["document"]["document_id"]

    wf0 = WorkflowExecutionReport.model_validate(
        client.post(
            f"/api/v1/projects/{project_id}/workflow/run",
            json={"daily_delay_cost_usd": 10000.0},
        ).json()
    )
    assert wf0.decision_report is not None
    assert wf0.decision_report.recommended_vendor_id is None

    # 1. Arbitrary override or mandatory failed waiver MUST be blocked with HTTP 400
    bad_override = client.post(
        f"/api/v1/projects/{project_id}/reviews",
        json={
            "vendor_id": "VND-FAIL",
            "target_type": "TECHNICAL_SPEC_VERIFICATION",
            "target_key": "REQ-P5-01",
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "Test Approver",
            "reviewer_role": "Manager",
            "corrected_value": "15 kV",
            "reason": "Want cheaper price override",
            "supporting_document_id": uploads["addendum_clr.pdf"],
            "supporting_page_number": 1,
            "supporting_quote": "100% Electrolytic Copper",
        },
    )
    assert bad_override.status_code == 400
    assert "FAILED" in bad_override.json()["detail"]

    # 2. Technical clarification WITHOUT real matching quote MUST be rejected
    fake_quote_attempt = client.post(
        f"/api/v1/projects/{project_id}/reviews",
        json={
            "vendor_id": "VND-CLR",
            "target_type": "TECHNICAL_SPEC_VERIFICATION",
            "target_key": "REQ-P5-04",
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "Engineer A",
            "reviewer_role": "Electrical Lead",
            "corrected_value": "100% Electrolytic Copper (Cu)",
            "reason": "Testing citation guard",
            "supporting_document_id": uploads["addendum_clr.pdf"],
            "supporting_page_number": 1,
            "supporting_quote": "Fabricated quote not in PDF",
        },
    )
    assert fake_quote_attempt.status_code == 400

    # 3. Valid evidence-backed clarification for VND-CLR REQ-P5-04 + Delivery 80d -> APPLIED & recalculated!
    r_tech = client.post(
        f"/api/v1/projects/{project_id}/reviews",
        json={
            "vendor_id": "VND-CLR",
            "target_type": "TECHNICAL_SPEC_VERIFICATION",
            "target_key": "REQ-P5-04",
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "Engineer A",
            "reviewer_role": "Electrical Lead",
            "corrected_value": "Copper (Cu)",
            "reason": "Verified via signed Vendor Addendum #1",
            "supporting_document_id": uploads["addendum_clr.pdf"],
            "supporting_page_number": 1,
            "supporting_quote": "100% Electrolytic Copper (Cu)",
            "recalculate": False,
        },
    )
    assert r_tech.status_code == 200, r_tech.text
    rev_t = HumanReviewDecisionRecord.model_validate(r_tech.json()["review"])
    assert rev_t.status == "APPLIED"
    assert rev_t.original_value_json["proposed_raw"] is None
    assert rev_t.original_value_json["classification"] == "MISSING"

    r_sched = client.post(
        f"/api/v1/projects/{project_id}/reviews",
        json={
            "vendor_id": "VND-CLR",
            "target_type": "DELIVERY_COMMITMENT",
            "target_key": "VND-CLR",
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "Engineer A",
            "reviewer_role": "Electrical Lead",
            "corrected_numeric_value": 80,
            "reason": "Verified 80d DDP via signed Vendor Addendum #1",
            "supporting_document_id": uploads["addendum_clr.pdf"],
            "supporting_page_number": 1,
            "supporting_quote": "80 calendar days DDP site",
            "recalculate": True,
        },
    )
    assert r_sched.status_code == 200, r_sched.text
    wf_recalc = WorkflowExecutionReport.model_validate(r_sched.json()["workflow"])
    assert wf_recalc.decision_report is not None
    assert wf_recalc.decision_report.recommended_vendor_id == "VND-CLR"

    # Confirm VND-FAIL remains DISQUALIFIED despite policy override attempt and audit logs captured block
    by_v = {v.vendor_id: v for v in wf_recalc.decision_report.vendor_evaluations}
    assert by_v["VND-FAIL"].decision_status == "DISQUALIFIED"

    reviews_hist = client.get(f"/api/v1/projects/{project_id}/reviews").json()
    assert any(r["status"] == "REJECTED_POLICY_BLOCK" for r in reviews_hist)


def test_independent_fastmcp_client_discovers_and_invokes_all_five_tools(
    client: TestClient,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.mcp.server.get_settings", lambda: test_settings)

    project_id = "p5-mcp-e2e"
    load_resp = client.post(
        f"/api/v1/projects/{project_id}/load-sample-switchgear",
        params={"include_technical": "true", "include_schedule": "true"},
    )
    assert load_resp.status_code == 200
    docs = load_resp.json()["documents"]
    rfq_doc_id = next(d["document_id"] for d in docs if d["document_type"] == "RFQ")

    async def _run_mcp_session() -> None:
        async with Client(mcp) as mcp_client:
            tools = await mcp_client.list_tools()
            names = {t.name for t in tools}
            expected_tools = {
                "analyze_vendor_bids",
                "audit_technical_compliance",
                "analyze_schedule_risk",
                "generate_procurement_recommendation",
                "retrieve_source_evidence",
            }
            assert expected_tools.issubset(names), f"Missing MCP tools: {expected_tools - names}"

            bid_json = _extract_mcp_json(
                await mcp_client.call_tool("analyze_vendor_bids", {"project_id": project_id})
            )
            assert len(bid_json["vendors"]) == 3

            tech_json = _extract_mcp_json(
                await mcp_client.call_tool("audit_technical_compliance", {"project_id": project_id})
            )
            assert len(tech_json["eligible_vendor_ids"]) >= 1

            sched_json = _extract_mcp_json(
                await mcp_client.call_tool(
                    "analyze_schedule_risk",
                    {"project_id": project_id, "daily_delay_cost_usd": 20000.0},
                )
            )
            assert sched_json["graph_valid"] is True

            dec_json = _extract_mcp_json(
                await mcp_client.call_tool(
                    "generate_procurement_recommendation",
                    {"project_id": project_id, "daily_delay_cost_usd": 20000.0},
                )
            )
            assert dec_json["recommendation_status"] == "RECOMMENDED_VENDOR_IDENTIFIED"
            assert dec_json["recommended_vendor_id"]

            ev_json = _extract_mcp_json(
                await mcp_client.call_tool(
                    "retrieve_source_evidence",
                    {"document_id": rfq_doc_id, "query_text": "13.8"},
                )
            )
            assert ev_json["match_count"] >= 1
            assert ev_json["citations"][0]["verified"] is True

            # Verify structured error handling on invalid document lookup
            err_json = _extract_mcp_json(
                await mcp_client.call_tool(
                    "retrieve_source_evidence",
                    {"document_id": "doc_does_not_exist"},
                )
            )
            assert err_json["error"] is True
            assert err_json["error_code"] == "DOCUMENT_NOT_FOUND"

    asyncio.run(_run_mcp_session())

    # Verify FastAPI /api/v1/mcp/tools exposes all 5 canonical tools dynamically
    tools_api = client.get("/api/v1/mcp/tools")
    assert tools_api.status_code == 200
    api_names = {t["name"] for t in tools_api.json()["tools"]}
    assert {
        "analyze_vendor_bids",
        "audit_technical_compliance",
        "analyze_schedule_risk",
        "generate_procurement_recommendation",
        "retrieve_source_evidence",
    }.issubset(api_names)


def test_phase5_modules_do_not_hardcode_vendor_names() -> None:
    forbidden = (
        "PowerGrid Switchgear",
        "VoltEdge Systems",
        "Apex Electro",
        "VND-001",
        "VND-002",
        "VND-003",
    )
    for rel in (
        "agents/decision_engine.py",
        "agents/workflow.py",
        "services/human_review.py",
        "api/routes/decision.py",
        "mcp/server.py",
    ):
        txt = (APP_DIR / rel).read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in txt, f"{token!r} must never appear in {rel}"
