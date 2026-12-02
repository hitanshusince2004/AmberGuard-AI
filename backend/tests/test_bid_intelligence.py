"""Comprehensive tests for Phase 2 Bid Intelligence Agent (synthetic + unseen PDF & XLSX)."""

import asyncio
from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from app.core.config import Settings
from app.mcp.server import mcp, run_bid_intelligence_analysis
from app.schemas.bid_intelligence import BidIntelligenceReport, CostClassification
from app.schemas.common import InformationStatus
from app.schemas.verification import EvidenceVerificationRequest
from app.services.evidence_verifier import verify_citation
from app.services.storage import load_extracted_document

REPO_ROOT = Path(__file__).resolve().parents[2]
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"
APP_DIR = REPO_ROOT / "backend" / "app"


def _make_unseen_pdf_quotation() -> bytes:
    """Create a previously unseen PDF quotation with arithmetic mismatch, EXW unknown freight, and missing BOQ line."""
    buf = BytesIO()
    st = getSampleStyleSheet()
    story = [
        Paragraph("COMMERCIAL PROPOSAL: NGE-2026-07", st["Heading1"]),
        Paragraph(
            "Supplier: Northstar Grid Equipment Co.<br/>"
            "Currency: USD<br/>"
            "Incoterms: EXW Milwaukee Factory<br/>"
            "Payment Terms: 25% advance without BG; 75% prior to shipment<br/>"
            "Bid Validity: 60 days from submission<br/>"
            "Warranty: 18 months from shipment<br/>"
            "Total Quoted Price: $2,100,000.00",
            st["Normal"],
        ),
        Table(
            [
                ["Item #", "Catalog", "Scope", "Qty", "UOM", "Rate", "Amount"],
                ["10", "MV-SWG-15KV", "15 kV Metal-Clad Switchgear Lineup", "2", "Lineups", "$450,000.00", "$920,000.00"],
                ["20", "LV-SWG-480V", "480 V Drawout LV Switchgear Lineup", "4", "Lineups", "$200,000.00", "$800,000.00"],
                ["30", "TX-CR-2500", "2500 kVA Cast-Resin Transformer", "4", "Units", "$110,000.00", "$440,000.00"],
                ["40", "FAT-PKG-01", "Factory Witness Acceptance Test", "1", "Lot", "$50,000.00", "$50,000.00"],
                # Line 50 (Spares & Commissioning) intentionally omitted; line sum = 2,210,000 vs headline 2,100,000
            ]
        ),
    ]
    story[-1].setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey)]))
    SimpleDocTemplate(buf, pagesize=LETTER).build(story)
    return buf.getvalue()


def _make_unseen_xlsx_quotation() -> bytes:
    """Create a previously unseen Excel (.xlsx) quotation with EUR pricing, TBD line, and metadata header block."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Commercial_Bid"
    ws.append(["Vendor Name", "Boreal Switchcraft GmbH"])
    ws.append(["Currency", "EUR"])
    ws.append(["Incoterms", "DAP Project Site"])
    ws.append(["Payment Terms", "15% advance with Bank Guarantee; 85% milestone"])
    ws.append(["Bid Validity", "90 calendar days"])
    ws.append(["Warranty", "24 months from energization"])
    ws.append(["Lead Time", "22 weeks DDP"])
    ws.append([])
    ws.append(["Line", "Part No", "Description", "Qty", "UOM", "Unit Price", "Extended Price", "Notes"])
    ws.append(["10", "MV-SWG-15KV", "15 kV Metal-Clad Switchgear", 2, "Lineups", 500000, 1000000, "Included"])
    ws.append(["20", "LV-SWG-480V", "480 V Drawout LV Switchgear", 4, "Lineups", 220000, 880000, "Included"])
    ws.append(["30", "TX-CR-2500", "2500 kVA Cast-Resin Transformer", 4, "Units", 140000, 560000, "Included"])
    ws.append(["40", "FAT-PKG-01", "Factory Witness Testing", 1, "Lot", "TBD", "TBD", "Witness travel est. EUR 18,000"])
    ws.append(["50", "SPR-COM-01", "Spare Parts & Commissioning", 1, "Lot", 90000, 90000, "Included"])
    ws.append(["TOTAL", "", "Subtotal Excluding TBD Line 40", "", "", "", 2530000, ""])

    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def test_bid_intelligence_on_synthetic_switchgear_package(
    client: TestClient, test_settings: Settings
) -> None:
    project_id = "dc-ph2-swg-2026"
    load_resp = client.post(f"/api/v1/projects/{project_id}/load-sample-switchgear")
    assert load_resp.status_code == 200
    assert load_resp.json()["count"] == 4  # 1 RFQ + 3 Vendor Quotations

    run_resp = client.post(
        f"/api/v1/projects/{project_id}/bid-intelligence/analyze",
        json={"use_llm_if_configured": False},
    )
    assert run_resp.status_code == 200
    report = BidIntelligenceReport.model_validate(run_resp.json())

    assert report.rfq_baseline is not None
    assert len(report.rfq_baseline.boq_items) == 5
    assert len(report.vendors) == 3
    assert report.agent_result.agent_name.value == "bid_intelligence"

    # Match against Phase 1 commercial ground truth dynamically by vendor_id
    comm_gt = json.loads(
        (GROUND_TRUTH_DIR / "commercial_quotations.json").read_text(encoding="utf-8")
    )
    gt_by_id = {v["vendor_id"]: v for v in comm_gt["vendors"]}
    eval_by_id = {v.vendor_id: v for v in report.vendors}

    # VND-001: clean DDP bid
    v1 = eval_by_id["VND-001"]
    assert v1.quoted_headline_total == gt_by_id["VND-001"]["quoted_subtotal"]
    assert v1.confirmed_base_cost == 2845000.0
    assert v1.estimated_adjustments_total == 0.0
    assert v1.normalized_total_known_and_estimated == gt_by_id["VND-001"]["normalized_total_ddp"]
    assert v1.arithmetic_consistent is True
    assert v1.warranty_months == 24
    assert v1.unknown_cost_item_count == 0
    assert v1.flag_for_human_review is False

    # VND-002: lowest headline EXW trap -> hidden freight ($68k) + excluded FAT ($45k) + warranty rider ($62k) + conflict
    v2 = eval_by_id["VND-002"]
    assert v2.quoted_headline_total == gt_by_id["VND-002"]["quoted_subtotal"]
    assert v2.confirmed_base_cost == 2390000.0
    assert v2.estimated_adjustments_total == 175000.0
    assert v2.normalized_total_known_and_estimated == gt_by_id["VND-002"]["normalized_total_ddp"]
    assert v2.warranty_status == InformationStatus.CONFLICTING
    assert v2.warranty_months is None
    assert v2.flag_for_human_review is True
    assert len(v2.conflicts) >= 1
    assert any(hc.category == "freight_incoterms" and hc.estimated_amount == 68000.0 for hc in v2.hidden_costs)
    assert any(hc.category == "excluded_scope" and hc.estimated_amount == 45000.0 for hc in v2.hidden_costs)
    assert any(hc.category == "warranty_rider" and hc.estimated_amount == 62000.0 for hc in v2.hidden_costs)

    # VND-003: clean DDP base + $38.5k optional adder kept separate from mandatory normalized baseline
    v3 = eval_by_id["VND-003"]
    assert v3.quoted_headline_total == gt_by_id["VND-003"]["quoted_subtotal"]
    assert v3.normalized_total_known_and_estimated == gt_by_id["VND-003"]["normalized_total_ddp"]
    assert v3.optional_adders_total == 38500.0
    assert v3.warranty_months == 36
    assert v3.delivery_lead_time_weeks == 26.0

    # Verify persistence via GET latest & run_id
    latest_resp = client.get(f"/api/v1/projects/{project_id}/bid-intelligence/latest")
    assert latest_resp.status_code == 200
    assert latest_resp.json()["run_id"] == report.run_id

    # Verify every emitted citation on every vendor passes deterministic EvidenceVerifier
    for v_eval in report.vendors:
        extracted_doc = load_extracted_document(test_settings, v_eval.quotation_document_id)
        assert extracted_doc is not None
        assert len(v_eval.citations) >= 3
        for cit in v_eval.citations:
            vr = verify_citation(
                extracted_doc,
                EvidenceVerificationRequest(
                    document_id=v_eval.quotation_document_id, citation=cit
                ),
            )
            assert vr.verified is True, f"Unverified citation in {v_eval.vendor_name}: {cit}"


def test_bid_intelligence_on_unseen_pdf_and_xlsx_quotations(client: TestClient) -> None:
    project_id = "unseen-bid-eval-01"
    rfq_path = REPO_ROOT / "data" / "synthetic" / "dc_switchgear_pkg" / "rfq" / "DC-SWG-2026-RFQ-001.pdf"

    # Upload RFQ
    r_rfq = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "RFQ"},
        files={"file": ("rfq.pdf", rfq_path.read_bytes(), "application/pdf")},
    )
    assert r_rfq.status_code == 201

    # Upload unseen PDF quotation
    r_pdf = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "VENDOR_QUOTATION", "vendor_id": "UNSEEN-PDF"},
        files={"file": ("northstar_quote.pdf", _make_unseen_pdf_quotation(), "application/pdf")},
    )
    assert r_pdf.status_code == 201

    # Upload unseen Excel quotation
    r_xlsx = client.post(
        "/api/v1/documents/upload",
        data={"project_id": project_id, "document_type": "VENDOR_QUOTATION", "vendor_id": "UNSEEN-XLSX"},
        files={
            "file": (
                "boreal_quote.xlsx",
                _make_unseen_xlsx_quotation(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert r_xlsx.status_code == 201

    resp = client.post(
        f"/api/v1/projects/{project_id}/bid-intelligence/analyze",
        json={"use_llm_if_configured": False},
    )
    assert resp.status_code == 200
    report = BidIntelligenceReport.model_validate(resp.json())
    assert len(report.vendors) == 2

    by_id = {v.vendor_id: v for v in report.vendors}

    # Check unseen PDF: arithmetic mismatches, EXW unknown freight (NOT invented!), missing BOQ Line 50
    pdf_v = by_id["UNSEEN-PDF"]
    assert pdf_v.vendor_name == "Northstar Grid Equipment Co."
    assert pdf_v.arithmetic_consistent is False
    assert pdf_v.arithmetic_line_sum == 2210000.0
    assert pdf_v.quoted_headline_total == 2100000.0
    assert len(pdf_v.missing_boq_items) == 1
    assert pdf_v.unknown_cost_item_count >= 2  # missing Line 50 + unquantified EXW freight + arithmetic delta
    assert any(
        hc.category == "freight_incoterms"
        and hc.cost_classification == CostClassification.UNKNOWN
        and hc.estimated_amount is None
        for hc in pdf_v.hidden_costs
    )
    assert pdf_v.flag_for_human_review is True

    # Check unseen Excel: EUR currency conflict vs USD RFQ, TBD Line 40 flagged with EUR 18,000 est.
    xlsx_v = by_id["UNSEEN-XLSX"]
    assert xlsx_v.vendor_name == "Boreal Switchcraft GmbH"
    assert xlsx_v.currency == "EUR"
    assert xlsx_v.confirmed_base_cost == 2530000.0
    assert any("Currency Mismatch" in c.topic for c in xlsx_v.conflicts)
    assert any(hc.estimated_amount == 18000.0 for hc in xlsx_v.hidden_costs)
    assert xlsx_v.flag_for_human_review is True


def test_bid_intelligence_mcp_tool_registered_and_callable(
    client: TestClient, test_settings: Settings, monkeypatch
) -> None:
    tools = asyncio.run(mcp.list_tools())
    tool_names = {t.name for t in tools}
    assert "run_bid_intelligence_analysis" in tool_names

    # Point MCP settings to isolated test_settings and populate via API
    monkeypatch.setattr("app.mcp.server.get_settings", lambda: test_settings)
    project_id = "mcp-bid-proj"
    load_resp = client.post(f"/api/v1/projects/{project_id}/load-sample-switchgear")
    assert load_resp.status_code == 200

    result_dict = run_bid_intelligence_analysis(project_id=project_id)
    validated = BidIntelligenceReport.model_validate(result_dict)
    assert validated.project_id == project_id
    assert len(validated.vendors) == 3


def test_bid_intelligence_modules_do_not_hardcode_vendor_names() -> None:
    forbidden = [
        "Meridian Switchgear",
        "Apex Power Systems",
        "Solstice Electrical",
        "Northstar Grid",
        "Boreal Switchcraft",
    ]
    for path in (
        APP_DIR / "agents" / "bid_intelligence.py",
        APP_DIR / "services" / "bid_extractor.py",
    ):
        txt = path.read_text(encoding="utf-8")
        for literal in forbidden:
            assert literal not in txt, f"Hardcoded vendor name '{literal}' found in {path}"
