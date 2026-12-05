"""Comprehensive tests for Phase 3 Technical Compliance Agent, unit normalization, and Bid integration."""

import asyncio
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle

from app.core.config import Settings
from app.mcp.server import mcp, run_technical_compliance_analysis
from app.schemas.common import ComplianceState, InformationStatus
from app.schemas.technical_compliance import (
    RequirementClassification,
    TechnicalComplianceReport,
)
from app.schemas.verification import EvidenceVerificationRequest
from app.services.evidence_verifier import verify_citation
from app.services.storage import load_extracted_document
from app.services.unit_normalizer import (
    extract_withstand_duration_s,
    normalize_current_a,
    normalize_duration_weeks,
    normalize_enclosure_rating,
    normalize_material,
    normalize_short_circuit_ka,
    normalize_temp_rise_c,
    normalize_voltage_v,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"
APP_DIR = REPO_ROOT / "backend" / "app"


def _build_pdf(story_items) -> bytes:
    buf = BytesIO()
    SimpleDocTemplate(buf, pagesize=LETTER).build(story_items)
    return buf.getvalue()


def _make_unseen_rfq_pdf() -> bytes:
    st = getSampleStyleSheet()
    tbl = Table(
        [
            ["Req ID", "Category", "Parameter", "Required Specification", "Criticality"],
            ["REQ-U-01", "Voltage", "System Voltage", ">= 15 kV", "MANDATORY"],
            ["REQ-U-02", "Current", "Continuous Current", ">= 2000 A", "MANDATORY"],
            ["REQ-U-03", "Fault", "Short-Circuit Rating", ">= 40 kA", "MANDATORY"],
            ["REQ-U-04", "Conductor", "Busbar Material", "100% Copper (Cu)", "MANDATORY"],
            ["REQ-U-05", "Enclosure", "Enclosure Rating", "NEMA 3R", "MANDATORY"],
            ["REQ-U-06", "Monitoring", "IR Viewing Windows", "Integrated IR windows", "PREFERRED"],
        ]
    )
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    return _build_pdf(
        [
            Paragraph("UNSEEN RFQ: UNSEEN-SWG-2026", st["Heading1"]),
            tbl,
        ]
    )


def _make_unseen_unit_converted_submittal() -> bytes:
    st = getSampleStyleSheet()
    tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-U-01", "System Voltage", "15,000 V AC rated", "Sec 1.1"],
            ["REQ-U-02", "Continuous Current", "2 kA continuous main bus", "Sec 1.2"],
            ["REQ-U-03", "Short-Circuit Rating", "45,000 A symmetrical", "Sec 1.3"],
            ["REQ-U-04", "Busbar Material", "Silver-plated Copper (Cu) busbar", "Sec 1.4"],
            ["REQ-U-05", "Enclosure Rating", "NEMA 4X stainless outdoor enclosure", "Sec 1.5"],
            ["REQ-U-06", "IR Viewing Windows", "Not offered in base scope", "Sec 1.6"],
        ]
    )
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    return _build_pdf(
        [
            Paragraph("TECHNICAL SUBMITTAL — Vendor: VoltPeak Systems Ltd (Vendor ID: VND-U1)", st["Normal"]),
            tbl,
        ]
    )


def _make_unseen_conflicting_missing_submittal() -> bytes:
    st = getSampleStyleSheet()
    tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-U-01", "System Voltage", "15 kV nominal", "Sec 1.1"],
            ["REQ-U-02", "Continuous Current", "2000 A", "Sec 1.2"],
            ["REQ-U-03", "Short-Circuit Rating", "40 kA symmetrical", "Sec 1.3"],
            ["REQ-U-04", "Busbar Material", "TBD / Not specified", "Sec 1.4"],
            ["REQ-U-05", "Enclosure Rating", "NEMA 3R", "Sec 1.5"],
        ]
    )
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    return _build_pdf(
        [
            Paragraph("TECHNICAL SUBMITTAL — Vendor: Ambiguous Gear Inc (Vendor ID: VND-U2)", st["Normal"]),
            tbl,
            PageBreak(),
            Paragraph(
                "2.1 Engineering Note: Short-circuit withstand in this frame is derated to 31.5 kA.",
                st["Normal"],
            ),
        ]
    )


def test_deterministic_engineering_unit_normalizer() -> None:
    assert normalize_voltage_v("15 kV").numeric_value == 15000.0
    assert normalize_voltage_v("15,000 V").numeric_value == 15000.0
    assert normalize_voltage_v("0.48 kV").numeric_value == 480.0

    assert normalize_current_a("2 kA").numeric_value == 2000.0
    assert normalize_current_a("2,000 Amps").numeric_value == 2000.0

    assert normalize_short_circuit_ka("40,000 A").numeric_value == 40.0
    assert normalize_short_circuit_ka("65 kAIC").numeric_value == 65.0

    assert normalize_temp_rise_c("115 K rise", is_delta=True).numeric_value == 115.0
    assert normalize_temp_rise_c("207 F rise", is_delta=True).numeric_value == 115.0

    assert normalize_duration_weeks("140 calendar days").numeric_value == 20.0
    assert normalize_duration_weeks("26 weeks").numeric_value == 26.0

    assert normalize_material("100% Electrolytic Copper (Cu)").normalized_label == "COPPER"
    assert normalize_material("Copper-Clad Aluminum (CCA)").normalized_label == "COPPER_CLAD_ALUMINUM"
    assert normalize_material("High-grade Aluminum (Al)").normalized_label == "ALUMINUM"

    assert normalize_enclosure_rating("IEEE C37.20.7 Type 2B").normalized_label == "ARC_TYPE_2B"
    assert normalize_enclosure_rating("NEMA 4X").numeric_value > normalize_enclosure_rating("NEMA 3R").numeric_value
    assert normalize_enclosure_rating("IP65").numeric_value > normalize_enclosure_rating("IP54").numeric_value


def test_technical_compliance_on_synthetic_switchgear_and_bid_integration(
    client: TestClient, test_settings: Settings
) -> None:
    project_id = "dc-ph3-swg-2026"
    load_resp = client.post(
        f"/api/v1/projects/{project_id}/load-sample-switchgear",
        params={"include_technical": True},
    )
    assert load_resp.status_code == 200
    assert load_resp.json()["count"] == 7  # 1 RFQ + 3 quotations + 3 technical submittals

    # Run Bid Intelligence first
    bid_resp = client.post(
        f"/api/v1/projects/{project_id}/bid-intelligence/analyze",
        json={"use_llm_if_configured": False},
    )
    assert bid_resp.status_code == 200

    # Run Technical Compliance Agent
    tech_resp = client.post(
        f"/api/v1/projects/{project_id}/technical-compliance/analyze",
        json={"use_llm_if_configured": False},
    )
    assert tech_resp.status_code == 200
    report = TechnicalComplianceReport.model_validate(tech_resp.json())

    assert len(report.requirements) == 8
    assert len(report.vendors) == 3
    assert report.linked_bid_run_id == bid_resp.json()["run_id"]
    assert report.agent_result.agent_name.value == "technical_compliance"

    tech_gt = json.loads(
        (GROUND_TRUTH_DIR / "technical_compliance.json").read_text(encoding="utf-8")
    )
    gt_by_id = {v["vendor_id"]: v for v in tech_gt["vendors"]}
    eval_by_id = {v.vendor_id: v for v in report.vendors}

    # VND-001: Eligible (passes all 7 mandatory + optional preference)
    v1 = eval_by_id["VND-001"]
    assert v1.mandatory_failed == gt_by_id["VND-001"]["mandatory_failures"]
    assert v1.mandatory_passed == 7
    assert v1.auto_recommendation_blocked is False
    assert v1.eligibility_status == "ELIGIBLE"

    # VND-002: Lowest price CANNOT override 3 mandatory failures + 2 unverified (MISSING + UNCERTAIN)
    v2 = eval_by_id["VND-002"]
    assert v2.mandatory_failed == gt_by_id["VND-002"]["mandatory_failures"]
    assert v2.mandatory_missing == 1  # REQ-TECH-003 LV kAIC omitted
    assert v2.mandatory_uncertain == 1  # REQ-TECH-007 unconfirmed EXW ~21w est.
    assert v2.auto_recommendation_blocked is True
    assert v2.eligibility_status == "DISQUALIFIED_MANDATORY_FAILURE"
    v2_checks = {c.requirement_id: c for c in v2.checks}
    assert v2_checks["REQ-TECH-003"].compliance_state == ComplianceState.UNKNOWN
    assert v2_checks["REQ-TECH-003"].classification == RequirementClassification.MISSING
    assert v2_checks["REQ-TECH-004"].compliance_state == ComplianceState.NON_COMPLIANT
    assert v2_checks["REQ-TECH-007"].compliance_state == ComplianceState.UNKNOWN
    assert v2_checks["REQ-TECH-007"].classification == RequirementClassification.UNCERTAIN

    # VND-003: Fails mandatory REQ-TECH-007 (26w > 24w)
    v3 = eval_by_id["VND-003"]
    assert v3.mandatory_failed == gt_by_id["VND-003"]["mandatory_failures"]
    assert v3.auto_recommendation_blocked is True
    assert v3.eligibility_status == "DISQUALIFIED_MANDATORY_FAILURE"

    # Verify integrated Bid + Technical enforcement: lowest price VND-002 has price_override_blocked=True
    int_by_id = {r.vendor_id: r for r in report.integrated_summary}
    assert int_by_id["VND-002"].price_override_blocked is True
    assert (
        int_by_id["VND-002"].integrated_status
        == "DISQUALIFIED_LOW_PRICE_CANNOT_OVERRIDE_MANDATORY_FAILURE"
    )
    assert int_by_id["VND-001"].integrated_status == "ELIGIBLE_COMMERCIAL_AND_TECHNICAL"

    # Verify combined endpoint & latest endpoint
    int_resp = client.get(f"/api/v1/projects/{project_id}/integrated-evaluation")
    assert int_resp.status_code == 200
    assert len(int_resp.json()["integrated_summary"]) == 3

    latest_resp = client.get(f"/api/v1/projects/{project_id}/technical-compliance/latest")
    assert latest_resp.status_code == 200
    assert latest_resp.json()["run_id"] == report.run_id

    # Verify all RFQ and vendor citations deterministically
    rfq_ext = load_extracted_document(test_settings, report.rfq_document_id)
    assert rfq_ext is not None
    for req in report.requirements:
        assert len(req.source_citations) >= 1
        for c in req.source_citations:
            vr = verify_citation(
                rfq_ext, EvidenceVerificationRequest(document_id=report.rfq_document_id, citation=c)
            )
            assert vr.verified is True

    for tv in report.vendors:
        sub_ext = load_extracted_document(test_settings, tv.submittal_document_id)
        assert sub_ext is not None
        assert len(tv.vendor_citations) >= 4
        for c in tv.vendor_citations:
            vr = verify_citation(
                sub_ext,
                EvidenceVerificationRequest(document_id=tv.submittal_document_id, citation=c),
            )
            assert vr.verified is True


def test_technical_compliance_on_unseen_submittals_units_conflicts_and_missing(
    client: TestClient,
) -> None:
    project_id = "unseen-tech-01"

    r_rfq = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "RFQ"},
        files={"file": ("unseen_rfq.pdf", _make_unseen_rfq_pdf(), "application/pdf")},
    )
    assert r_rfq.status_code == 201

    r_s1 = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "TECHNICAL_SUBMITTAL"},
        files={"file": ("voltpeak.pdf", _make_unseen_unit_converted_submittal(), "application/pdf")},
    )
    assert r_s1.status_code == 201

    r_s2 = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "TECHNICAL_SUBMITTAL"},
        files={"file": ("ambiguous.pdf", _make_unseen_conflicting_missing_submittal(), "application/pdf")},
    )
    assert r_s2.status_code == 201

    resp = client.post(
        f"/api/v1/projects/{project_id}/technical-compliance/analyze",
        json={"use_llm_if_configured": False},
    )
    assert resp.status_code == 200
    report = TechnicalComplianceReport.model_validate(resp.json())
    by_id = {v.vendor_id: v for v in report.vendors}

    # VND-U1 passes all 5 mandatory checks via unit conversion (15,000V==15kV, 2kA==2000A, 45,000A>=40kA, NEMA 4X>=3R)
    u1 = by_id["VND-U1"]
    assert u1.mandatory_passed == 5
    assert u1.mandatory_failed == 0
    assert u1.auto_recommendation_blocked is False
    assert u1.eligibility_status == "ELIGIBLE"
    # Optional REQ-U-06 failed without blocking eligibility
    assert u1.optional_failed == 1

    # VND-U2 has CONFLICTING short-circuit (40kA vs 31.5kA) and MISSING busbar material -> BLOCKED_UNVERIFIED_MANDATORY
    u2 = by_id["VND-U2"]
    u2_checks = {c.requirement_id: c for c in u2.checks}
    assert u2_checks["REQ-U-03"].classification == RequirementClassification.CONFLICTING
    assert u2_checks["REQ-U-03"].compliance_state == ComplianceState.UNKNOWN
    assert u2_checks["REQ-U-04"].classification == RequirementClassification.MISSING
    assert u2_checks["REQ-U-04"].compliance_state == ComplianceState.UNKNOWN
    assert u2.auto_recommendation_blocked is True
    assert u2.eligibility_status == "BLOCKED_UNVERIFIED_MANDATORY"


def test_technical_compliance_mcp_tool_and_no_vendor_hardcoding(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    tools = asyncio.run(mcp.list_tools())
    assert "run_technical_compliance_analysis" in {t.name for t in tools}

    monkeypatch.setattr("app.mcp.server.get_settings", lambda: test_settings)
    project_id = "mcp-tech-proj"
    load_resp = client.post(
        f"/api/v1/projects/{project_id}/load-sample-switchgear",
        params={"include_technical": True},
    )
    assert load_resp.status_code == 200

    res_dict = run_technical_compliance_analysis(project_id=project_id)
    validated = TechnicalComplianceReport.model_validate(res_dict)
    assert len(validated.vendors) == 3

    forbidden = [
        "Meridian Switchgear",
        "Apex Power Systems",
        "Solstice Electrical",
        "VoltPeak",
        "Ambiguous Gear",
        "VND-001",
        "VND-002",
        "VND-003",
    ]
    for path in (
        APP_DIR / "agents" / "technical_compliance.py",
        APP_DIR / "services" / "technical_extractor.py",
        APP_DIR / "services" / "unit_normalizer.py",
        APP_DIR / "api" / "routes" / "technical_compliance.py",
    ):
        txt = path.read_text(encoding="utf-8")
        for lit in forbidden:
            assert lit not in txt, f"Hardcoded vendor literal '{lit}' found in {path}"


def test_short_circuit_withstand_duration_mismatch_and_unconfirmed_duration(
    client: TestClient,
) -> None:
    """Short-time withstand duration mismatches must fail and missing duration must route to review."""
    assert extract_withstand_duration_s("40 kA 1s withstand") == 1.0
    assert extract_withstand_duration_s("40 kA 500 ms") == 0.5
    assert extract_withstand_duration_s("40 kA 30 cycles") == 0.5
    assert extract_withstand_duration_s("40 kA symmetrical") is None

    st = getSampleStyleSheet()
    rfq_tbl = Table(
        [
            ["Req ID", "Category", "Parameter", "Required Specification", "Criticality"],
            ["REQ-SC-01", "Fault", "Short-Time Withstand", ">= 40 kA 1s", "MANDATORY"],
        ]
    )
    rfq_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    rfq_pdf = _build_pdf([Paragraph("RFQ-SC-DUR-2026", st["Heading1"]), rfq_tbl])

    # Vendor S1: 40 kA but only 0.5s (50% of required duration -> NON_COMPLIANT)
    s1_tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-SC-01", "Short-Time Withstand", "40 kA 0.5s short-time withstand", "Sec 2.1"],
        ]
    )
    s1_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    s1_pdf = _build_pdf(
        [Paragraph("SUBMITTAL - Vendor: HalfSec Gear Ltd (Vendor ID: VND-SC1)", st["Normal"]), s1_tbl]
    )

    # Vendor S2: 40 kA symmetrical with no withstand duration stated (-> UNCERTAIN, routes to review)
    s2_tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-SC-01", "Short-Time Withstand", "40 kA symmetrical rated", "Sec 2.1"],
        ]
    )
    s2_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    s2_pdf = _build_pdf(
        [Paragraph("SUBMITTAL - Vendor: Unconfirmed Dur Inc (Vendor ID: VND-SC2)", st["Normal"]), s2_tbl]
    )

    # Vendor S3: 40 kA 3s (-> COMPLIANT)
    s3_tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-SC-01", "Short-Time Withstand", "40 kA 3s withstand tested", "Sec 2.1"],
        ]
    )
    s3_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    s3_pdf = _build_pdf(
        [Paragraph("SUBMITTAL - Vendor: FullDur Electric (Vendor ID: VND-SC3)", st["Normal"]), s3_tbl]
    )

    project_id = "sc-duration-regression"
    assert (
        client.post(
            "/api/v1/documents/upload",
            data={"project_id": project_id, "document_type": "RFQ"},
            files={"file": ("rfq_sc.pdf", rfq_pdf, "application/pdf")},
        ).status_code
        == 201
    )
    for fname, blob in (("s1.pdf", s1_pdf), ("s2.pdf", s2_pdf), ("s3.pdf", s3_pdf)):
        assert (
            client.post(
                "/api/v1/documents/upload",
                data={"project_id": project_id, "document_type": "TECHNICAL_SUBMITTAL"},
                files={"file": (fname, blob, "application/pdf")},
            ).status_code
            == 201
        )

    resp = client.post(
        f"/api/v1/projects/{project_id}/technical-compliance/analyze",
        json={"use_llm_if_configured": False},
    )
    assert resp.status_code == 200
    report = TechnicalComplianceReport.model_validate(resp.json())
    by_id = {v.vendor_id: v for v in report.vendors}

    v1 = by_id["VND-SC1"]
    assert v1.checks[0].compliance_state == ComplianceState.NON_COMPLIANT
    assert v1.checks[0].classification == RequirementClassification.NON_COMPLIANT
    assert v1.auto_recommendation_blocked is True

    v2 = by_id["VND-SC2"]
    assert v2.checks[0].compliance_state == ComplianceState.UNKNOWN
    assert v2.checks[0].classification == RequirementClassification.UNCERTAIN
    assert v2.checks[0].flag_for_human_review is True
    assert v2.auto_recommendation_blocked is True

    v3 = by_id["VND-SC3"]
    assert v3.checks[0].compliance_state == ComplianceState.COMPLIANT
    assert v3.checks[0].classification == RequirementClassification.COMPLIANT
    assert v3.auto_recommendation_blocked is False


def test_enclosure_classification_unsafe_assumptions_routed_to_review(
    client: TestClient,
) -> None:
    """Incomparable NEMA (12 vs 3R), partial IP (IPX5), and IP-vs-NEMA must never auto-pass."""
    st = getSampleStyleSheet()
    rfq_tbl = Table(
        [
            ["Req ID", "Category", "Parameter", "Required Specification", "Criticality"],
            ["REQ-ENC-1", "Enclosure", "Outdoor Rain", "NEMA 3R outdoor enclosure", "MANDATORY"],
            ["REQ-ENC-2", "Enclosure", "Ingress IP", "IP65 enclosure", "MANDATORY"],
            ["REQ-ENC-3", "Enclosure", "Corrosion", "NEMA 4X stainless enclosure", "MANDATORY"],
            ["REQ-ENC-4", "Enclosure", "Washdown", "NEMA 4 enclosure", "MANDATORY"],
        ]
    )
    rfq_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    rfq_pdf = _build_pdf([Paragraph("RFQ-ENC-2026", st["Heading1"]), rfq_tbl])

    sub_tbl = Table(
        [
            ["Req ID", "Parameter", "Proposed Specification", "Reference"],
            ["REQ-ENC-1", "Outdoor Rain", "NEMA 12 indoor dust-tight enclosure", "Sec 3.1"],
            ["REQ-ENC-2", "Ingress IP", "IPX5 rated housing", "Sec 3.2"],
            ["REQ-ENC-3", "Corrosion", "NEMA 4 carbon steel painted enclosure", "Sec 3.3"],
            ["REQ-ENC-4", "Washdown", "IP65 ingress enclosure", "Sec 3.4"],
        ]
    )
    sub_tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    sub_pdf = _build_pdf(
        [Paragraph("SUBMITTAL - Vendor: CrossClass Enclosure Co (Vendor ID: VND-ENC1)", st["Normal"]), sub_tbl]
    )

    project_id = "enclosure-safety-regression"
    assert (
        client.post(
            "/api/v1/documents/upload",
            data={"project_id": project_id, "document_type": "RFQ"},
            files={"file": ("rfq_enc.pdf", rfq_pdf, "application/pdf")},
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/documents/upload",
            data={"project_id": project_id, "document_type": "TECHNICAL_SUBMITTAL"},
            files={"file": ("sub_enc.pdf", sub_pdf, "application/pdf")},
        ).status_code
        == 201
    )

    resp = client.post(
        f"/api/v1/projects/{project_id}/technical-compliance/analyze",
        json={"use_llm_if_configured": False},
    )
    assert resp.status_code == 200
    report = TechnicalComplianceReport.model_validate(resp.json())
    vendor = report.vendors[0]
    checks = {c.requirement_id: c for c in vendor.checks}

    # NEMA 12 proposed vs NEMA 3R required: incompatible indoor/outdoor hazard -> UNCERTAIN review
    assert checks["REQ-ENC-1"].compliance_state == ComplianceState.UNKNOWN
    assert checks["REQ-ENC-1"].classification == RequirementClassification.UNCERTAIN
    assert checks["REQ-ENC-1"].flag_for_human_review is True

    # IPX5 vs IP65: unrated solid ingress axis -> UNCERTAIN review
    assert checks["REQ-ENC-2"].compliance_state == ComplianceState.UNKNOWN
    assert checks["REQ-ENC-2"].classification == RequirementClassification.UNCERTAIN
    assert checks["REQ-ENC-2"].flag_for_human_review is True

    # NEMA 4 vs NEMA 4X: missing corrosion protection -> strict NON_COMPLIANT
    assert checks["REQ-ENC-3"].compliance_state == ComplianceState.NON_COMPLIANT
    assert checks["REQ-ENC-3"].classification == RequirementClassification.NON_COMPLIANT

    # IP65 vs NEMA 4: cross-standard comparison -> NEVER universally interchangeable -> UNCERTAIN review
    assert checks["REQ-ENC-4"].compliance_state == ComplianceState.UNKNOWN
    assert checks["REQ-ENC-4"].classification == RequirementClassification.UNCERTAIN
    assert checks["REQ-ENC-4"].flag_for_human_review is True

    assert vendor.auto_recommendation_blocked is True

