"""Comprehensive tests for Phase 4 Schedule Risk Agent, CSV/JSON/XLSX parsing,
CPM float absorption, critical path switching, validation errors, what-if, and MCP."""

import asyncio
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

from app.core.config import Settings
from app.mcp.server import mcp, run_schedule_risk_analysis
from app.schemas.common import InformationStatus
from app.schemas.schedule_risk import ScheduleRiskReport

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "backend" / "app"


def _make_simple_pdf(text: str) -> bytes:
    buf = BytesIO()
    st = getSampleStyleSheet()
    SimpleDocTemplate(buf, pagesize=LETTER).build([Paragraph(text, st["Normal"])])
    return buf.getvalue()


def _make_parallel_branch_csv(target_day: int = 120) -> bytes:
    """Create a CSV schedule with a parallel civil path (115d) and equipment path (90d -> 25d intrinsic float)."""
    content = (
        f"# target_completion_day={target_day}\n"
        "task_id,wbs_code,name,duration_days,predecessors,equipment_ref,is_delivery_milestone\n"
        "START,1.0,Project Start,0,,,false\n"
        "CIVIL_A,2.1,Civil Foundation & Ductbanks,115,START,,false\n"
        "EQ_DELIV,3.1,Switchgear Equipment Delivery (DDP),90,START,MV-SWG-15KV,true\n"
        "INST_B,4.1,Equipment Rigging & Placement,10,CIVIL_A;EQ_DELIV,,false\n"
        "TEST_C,4.2,NETA Testing & Energization,5,INST_B,,false\n"
    )
    return content.encode("utf-8")


def _make_parallel_branch_json(target_day: int = 120) -> bytes:
    payload = {
        "project_id": "json-test",
        "target_completion_day": target_day,
        "calendar_unit": "calendar_days",
        "tasks": [
            {"task_id": "S0", "name": "Start", "duration_days": 0, "predecessors": []},
            {"task_id": "CIV", "name": "Civil Room", "duration_days": 115, "predecessors": ["S0"]},
            {
                "task_id": "DEL",
                "name": "Equipment Delivery",
                "duration_days": 90,
                "predecessors": ["S0"],
                "is_delivery_milestone": True,
            },
            {"task_id": "INS", "name": "Site Installation", "duration_days": 10, "predecessors": ["CIV", "DEL"]},
            {"task_id": "COM", "name": "Commissioning", "duration_days": 5, "predecessors": ["INS"]},
        ],
    }
    return json.dumps(payload).encode("utf-8")


def test_vendor_id_metadata_linking_and_non_blank_document_table(client: TestClient) -> None:
    project_id = "vendor-link-test"

    # Upload quotation and submittal WITHOUT specifying vendor_id in the form
    q_pdf = _make_simple_pdf(
        "Vendor: Horizon Switchgear Systems LLC<br/>Total Quoted Price: $1,250,000.00<br/>Lead Time: 14 weeks DDP"
    )
    t_pdf = _make_simple_pdf(
        "Vendor: Horizon Switchgear Systems LLC<br/>MV Short-Time Withstand: 40 kA 1s"
    )

    r1 = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "VENDOR_QUOTATION"},
        files={"file": ("horizon_quote.pdf", q_pdf, "application/pdf")},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "TECHNICAL_SUBMITTAL"},
        files={"file": ("horizon_tech.pdf", t_pdf, "application/pdf")},
    )
    assert r2.status_code == 201

    docs = client.get("/api/v1/documents", params={"project_id": project_id}).json()["documents"]
    assert len(docs) == 2
    assert all(d["vendor_id"] is not None and d["vendor_id"] != "" for d in docs)
    assert docs[0]["vendor_id"] == docs[1]["vendor_id"]
    assert docs[0]["vendor_name"] == "Horizon Switchgear Systems LLC"

    # Also verify sample package loader populates vendor_id and vendor_name in SQLite
    sample_proj = "sample-link-proj"
    client.post(
        f"/api/v1/projects/{sample_proj}/load-sample-switchgear",
        params={"include_technical": True, "include_schedule": True},
    )
    s_docs = client.get("/api/v1/documents", params={"project_id": sample_proj}).json()["documents"]
    assert len(s_docs) == 8
    vendor_docs = [
        d for d in s_docs if d["document_type"] in {"VENDOR_QUOTATION", "TECHNICAL_SUBMITTAL"}
    ]
    assert len(vendor_docs) == 6
    assert all(d["vendor_id"] in {"VND-001", "VND-002", "VND-003"} for d in vendor_docs)
    assert all(d["vendor_name"] is not None for d in vendor_docs)


def test_schedule_risk_on_synthetic_switchgear_package_and_unified_summary(
    client: TestClient,
) -> None:
    project_id = "dc-ph4-swg-2026"
    load_resp = client.post(
        f"/api/v1/projects/{project_id}/load-sample-switchgear",
        params={"include_technical": True, "include_schedule": True},
    )
    assert load_resp.status_code == 200
    assert load_resp.json()["count"] == 8

    # Run Bid + Technical + Schedule Risk
    assert client.post(
        f"/api/v1/projects/{project_id}/bid-intelligence/analyze",
        json={"use_llm_if_configured": False},
    ).status_code == 200
    assert client.post(
        f"/api/v1/projects/{project_id}/technical-compliance/analyze",
        json={"use_llm_if_configured": False},
    ).status_code == 200

    sched_resp = client.post(
        f"/api/v1/projects/{project_id}/schedule-risk/analyze",
        json={"daily_delay_cost_usd": 20000.0},
    )
    assert sched_resp.status_code == 200
    report = ScheduleRiskReport.model_validate(sched_resp.json())

    assert report.graph_valid is True
    assert report.baseline_project_duration_days == 196
    assert report.target_completion_day == 210
    assert report.baseline_schedule_margin_days == 14
    assert len(report.vendor_simulations) == 3

    sim_by_id = {s.vendor_id: s for s in report.vendor_simulations}

    # Scenario 1: On-time delivery (VND-001: 20w = 140d DDP -> finishes Day 175 <= 210)
    s1 = sim_by_id["VND-001"]
    assert s1.commitment.quoted_delivery_days == 140
    assert s1.commitment.predicted_site_arrival_days == 140
    assert s1.commitment.predicted_is_estimated is False
    assert s1.revised_project_duration_days == 175
    assert s1.revised_schedule_margin_days == 35
    assert s1.project_delay_vs_target_days == 0
    assert s1.has_negative_float is False
    assert s1.estimated_financial_exposure_vs_target_usd == 0.0

    # Estimated EXW delivery (VND-002: 18w = 126d EXW + 3w est. = 147d -> finishes Day 182, flagged!)
    s2 = sim_by_id["VND-002"]
    assert s2.commitment.quoted_delivery_days == 126
    assert s2.commitment.predicted_site_arrival_days == 147
    assert s2.commitment.predicted_is_estimated is True
    assert s2.commitment.delivery_status == InformationStatus.ESTIMATED
    assert s2.flag_for_human_review is True

    # Late delivery exceeding target (VND-003: 26w = 182d DDP -> finishes Day 217 vs 210 -> +7d overrun -> $140k)
    s3 = sim_by_id["VND-003"]
    assert s3.commitment.quoted_delivery_days == 182
    assert s3.revised_project_duration_days == 217
    assert s3.revised_schedule_margin_days == -7
    assert s3.project_delay_vs_target_days == 7
    assert s3.has_negative_float is True
    assert s3.estimated_financial_exposure_vs_target_usd == 140000.0
    assert len(s3.affected_downstream_activities) >= 4
    assert len(s3.mitigation_options) >= 1

    # Verify unified summary preserves mandatory technical compliance gate
    uni_by_id = {u.vendor_id: u for u in report.unified_summary}
    assert uni_by_id["VND-001"].unified_status == "ELIGIBLE_ON_SCHEDULE"
    assert uni_by_id["VND-002"].unified_status == "DISQUALIFIED_MANDATORY_TECH_FAILURE"
    assert uni_by_id["VND-002"].price_override_blocked is True
    assert uni_by_id["VND-003"].unified_status == "DISQUALIFIED_MANDATORY_TECH_FAILURE"

    # Verify GET latest and integrated-evaluation
    assert client.get(f"/api/v1/projects/{project_id}/schedule-risk/latest").status_code == 200
    int_resp = client.get(f"/api/v1/projects/{project_id}/integrated-evaluation")
    assert int_resp.status_code == 200
    assert int_resp.json()["schedule_report"]["run_id"] == report.run_id
    assert len(int_resp.json()["unified_summary"]) == 3


def test_float_absorption_critical_path_shift_downstream_and_missing_delivery(
    client: TestClient,
) -> None:
    project_id = "cpm-scenarios-csv"
    assert (
        client.post(
            "/api/v1/documents/upload",
            data={"project_id": project_id, "document_type": "PROJECT_SCHEDULE"},
            files={"file": ("parallel.csv", _make_parallel_branch_csv(130), "text/csv")},
        ).status_code
        == 201
    )

    # 1. Absorbed by float: baseline EQ_DELIV=90d (intrinsic float=25d vs CIVIL_A=115d); vendor quotes 100d (+10d late)
    q_absorbed = _make_simple_pdf(
        "Vendor: FloatSafe Power Inc (VND-ABS)<br/>Incoterms: DDP Site<br/>"
        "Lead Time: 100 days DDP"
    )
    # 2. Exceeds float & shifts critical path: vendor quotes 130d (+40d late -> absorbs 25d, delays project +15d!)
    q_shift = _make_simple_pdf(
        "Vendor: LateShift Switchgear Corp (VND-SHF)<br/>Incoterms: DDP Site<br/>"
        "Lead Time: 18.57 weeks (130 days)"
    )
    # 3. Missing delivery date
    q_missing = _make_simple_pdf(
        "Vendor: NoSchedule Supply LLC (VND-MIS)<br/>Incoterms: DDP Site<br/>Total Quoted Price: $900,000.00"
    )

    for fname, blob in (
        ("abs.pdf", q_absorbed),
        ("shf.pdf", q_shift),
        ("mis.pdf", q_missing),
    ):
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": project_id, "document_type": "VENDOR_QUOTATION"},
                files={"file": (fname, blob, "application/pdf")},
            ).status_code
            == 201
        )

    resp = client.post(
        f"/api/v1/projects/{project_id}/schedule-risk/analyze",
        json={"daily_delay_cost_usd": 10000.0},
    )
    assert resp.status_code == 200
    report = ScheduleRiskReport.model_validate(resp.json())

    # Baseline: START(0) -> CIVIL_A(115) -> INST_B(10) -> TEST_C(5) = 130d
    assert report.baseline_project_duration_days == 130
    assert report.baseline_critical_path_ids == ["START", "CIVIL_A", "INST_B", "TEST_C"]

    by_id = {s.vendor_id: s for s in report.vendor_simulations}

    # Absorbed delay: 100d equipment arrival -> 10d delay absorbed by 25d branch float -> 0d project delay!
    s_abs = by_id["VND-ABS"]
    assert s_abs.available_branch_float_days == 25
    assert s_abs.delay_absorbed_by_float_days == 10
    assert s_abs.project_delay_vs_baseline_days == 0
    assert s_abs.revised_project_duration_days == 130
    assert s_abs.critical_path_shifted is False
    assert s_abs.estimated_financial_exposure_vs_baseline_usd == 0.0

    # Exceeds float & shifts critical path: 130d arrival (+40d vs 90d baseline) -> 25d absorbed, +15d project delay!
    s_shf = by_id["VND-SHF"]
    assert s_shf.available_branch_float_days == 25
    assert s_shf.delay_absorbed_by_float_days == 25
    assert s_shf.project_delay_vs_baseline_days == 15
    assert s_shf.revised_project_duration_days == 145
    assert s_shf.critical_path_shifted is True
    assert s_shf.revised_critical_path_ids == ["START", "EQ_DELIV", "INST_B", "TEST_C"]
    assert s_shf.estimated_financial_exposure_vs_target_usd == 150000.0
    # Multiple dependent activities affected: INST_B and TEST_C both slip by +15 days
    downstream = {d.task_id: d for d in s_shf.affected_downstream_activities}
    assert downstream["INST_B"].finish_slip_days == 15
    assert downstream["TEST_C"].finish_slip_days == 15

    # Missing delivery date triggers human review and does NOT invent dates
    s_mis = by_id["VND-MIS"]
    assert s_mis.simulation_status == "MISSING_DELIVERY_COMMITMENT"
    assert s_mis.revised_project_duration_days is None
    assert s_mis.flag_for_human_review is True
    assert any(a.vendor_id == "VND-MIS" for a in report.human_review_alerts)


def test_json_schedule_what_if_simulation_and_no_invented_delay_cost(
    client: TestClient,
) -> None:
    project_id = "json-whatif-proj"
    assert (
        client.post(
            "/api/v1/documents/upload",
            data={"project_id": project_id, "document_type": "PROJECT_SCHEDULE"},
            files={"file": ("schedule.json", _make_parallel_branch_json(130), "application/json")},
        ).status_code
        == 201
    )

    # What-if +40d on baseline equipment delivery WITHOUT daily delay cost -> exposure stays None!
    sim_resp = client.post(
        f"/api/v1/projects/{project_id}/schedule-risk/simulate",
        json={"what_if_delay_days": 40},
    )
    assert sim_resp.status_code == 200
    sim_report = ScheduleRiskReport.model_validate(sim_resp.json())
    assert sim_report.source_format == "json"
    assert sim_report.vendor_simulations[0].project_delay_vs_baseline_days == 15
    assert sim_report.vendor_simulations[0].critical_path_shifted is True
    assert sim_report.vendor_simulations[0].estimated_financial_exposure_vs_target_usd is None


def test_invalid_schedule_detection_cycles_missing_predecessors_and_negative_durations(
    client: TestClient,
) -> None:
    # 1. Cyclic dependency JSON
    cyc_json = json.dumps(
        {
            "target_completion_day": 100,
            "tasks": [
                {"task_id": "A", "name": "Task A", "duration_days": 10, "predecessors": ["B"]},
                {"task_id": "B", "name": "Task B", "duration_days": 10, "predecessors": ["A"]},
            ],
        }
    ).encode("utf-8")
    p_cyc = "bad-cycle-proj"
    client.post(
        "/api/v1/documents/upload",
        data={"project_id": p_cyc, "document_type": "PROJECT_SCHEDULE"},
        files={"file": ("cycle.json", cyc_json, "application/json")},
    )
    r_cyc = client.post(f"/api/v1/projects/{p_cyc}/schedule-risk/analyze", json={})
    assert r_cyc.status_code == 200
    rep_cyc = ScheduleRiskReport.model_validate(r_cyc.json())
    assert rep_cyc.graph_valid is False
    assert rep_cyc.agent_result.status == "blocked"
    assert any(i.issue_type == "CYCLIC_DEPENDENCY" for i in rep_cyc.validation_issues)

    # 2. Missing predecessor + invalid negative duration CSV
    bad_csv = (
        "task_id,name,duration_days,predecessors\n"
        "T1,Start,-5,\n"
        "T2,Build,20,MISSING_TASK\n"
    ).encode("utf-8")
    p_bad = "bad-csv-proj"
    client.post(
        "/api/v1/documents/upload",
        data={"project_id": p_bad, "document_type": "PROJECT_SCHEDULE"},
        files={"file": ("broken.csv", bad_csv, "text/csv")},
    )
    r_bad = client.post(f"/api/v1/projects/{p_bad}/schedule-risk/analyze", json={})
    assert r_bad.status_code == 200
    rep_bad = ScheduleRiskReport.model_validate(r_bad.json())
    assert rep_bad.graph_valid is False
    issue_types = {i.issue_type for i in rep_bad.validation_issues}
    assert "INVALID_DURATION" in issue_types
    assert "MISSING_PREDECESSOR" in issue_types


def test_schedule_risk_mcp_tool_and_no_vendor_hardcoding(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    tools = asyncio.run(mcp.list_tools())
    assert "run_schedule_risk_analysis" in {t.name for t in tools}

    monkeypatch.setattr("app.mcp.server.get_settings", lambda: test_settings)
    project_id = "mcp-sched-proj"
    assert (
        client.post(
            f"/api/v1/projects/{project_id}/load-sample-switchgear",
            params={"include_technical": True, "include_schedule": True},
        ).status_code
        == 200
    )

    res_dict = run_schedule_risk_analysis(
        project_id=project_id, daily_delay_cost_usd=12000.0
    )
    validated = ScheduleRiskReport.model_validate(res_dict)
    assert validated.graph_valid is True
    assert len(validated.vendor_simulations) == 3

    forbidden = [
        "Meridian Switchgear",
        "Apex Power Systems",
        "Solstice Electrical",
        "Horizon Switchgear",
        "FloatSafe",
        "LateShift",
        "VND-001",
        "VND-002",
        "VND-003",
    ]
    for path in (
        APP_DIR / "agents" / "schedule_risk.py",
        APP_DIR / "services" / "schedule_parser.py",
        APP_DIR / "services" / "schedule_cpm.py",
        APP_DIR / "api" / "routes" / "schedule_risk.py",
    ):
        txt = path.read_text(encoding="utf-8")
        for lit in forbidden:
            assert lit not in txt, f"Hardcoded vendor literal '{lit}' found in {path}"
