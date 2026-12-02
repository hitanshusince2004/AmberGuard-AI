"""Deterministic generator for synthetic data center switchgear procurement dataset
and separate ground-truth JSON fixtures.

Usage:
    python -m scripts.generate_dataset
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import networkx as nx
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.common import ComplianceState, InformationStatus
from app.services.evidence_verifier import locate_citations_in_document
from app.services.pdf_extractor import extract_pdf_document

SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic" / "dc_switchgear_pkg"
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _styles():
    base = getSampleStyleSheet()
    title = ParagraphStyle(
        "AGTitle",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=8,
    )
    h2 = ParagraphStyle(
        "AGH2",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body = ParagraphStyle(
        "AGBody",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13,
        textColor=colors.HexColor("#1e293b"),
        spaceAfter=5,
    )
    cell = ParagraphStyle(
        "AGCell",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.2,
        leading=10.5,
        textColor=colors.HexColor("#0f172a"),
    )
    cell_bold = ParagraphStyle(
        "AGCellBold",
        parent=cell,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    return {"title": title, "h2": h2, "body": body, "cell": cell, "cell_bold": cell_bold}


def _styled_table(
    rows: list[list[str]],
    col_widths: list[float],
    styles: dict[str, ParagraphStyle],
    header_bg: str = "#1e293b",
) -> Table:
    formatted_rows = []
    for r_idx, row in enumerate(rows):
        style_ref = styles["cell_bold"] if r_idx == 0 else styles["cell"]
        formatted_rows.append([Paragraph(val, style_ref) for val in row])

    tbl = Table(formatted_rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#94a3b8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def _build_pdf(path: Path, story: list[Any], doc_label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(0.65 * inch, 0.42 * inch, f"AmberGuard Synthetic Dataset | {doc_label}")
        canvas.drawRightString(
            LETTER[0] - 0.65 * inch, 0.42 * inch, f"Page {doc_obj.page}"
        )
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(path),
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.70 * inch,
        invariant=1,
    )
    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)


def generate_rfq_pdf(out_path: Path) -> None:
    st = _styles()
    story = [
        Paragraph("REQUEST FOR QUOTATION: DC-SWG-2026-RFQ-001", st["title"]),
        Paragraph(
            "<b>Project:</b> Tier-III Hyperscale Data Center Phase 2 Power Distribution "
            "(Project ID: dc-ph2-swg-2026)<br/>"
            "<b>Issuing Entity:</b> NovaCore Infrastructure Partners<br/>"
            "<b>Package Scope:</b> 15 kV MV Switchgear, 480 V LV Switchgear, "
            "Cast-Resin Step-Down Transformers, FAT, and Commissioning Spares<br/>"
            "<b>Issue Date:</b> 2026-10-15 | <b>Required Delivery Window:</b> DDP Site <= Week 24 (Day 168 from NTP)",
            st["body"],
        ),
        Paragraph("1. Commercial & Schedule Instructions", st["h2"]),
        Paragraph(
            "1.1 All bidders shall quote lump-sum and itemized unit pricing in USD on a DDP Project Site "
            "(Ashburn, VA) basis, including freight, rigging coordination, and transit insurance.",
            st["body"],
        ),
        Paragraph(
            "1.2 Payment terms shall be milestone-based with maximum 20% advance against an irrevocable "
            "bank guarantee. Bid validity shall be minimum 90 calendar days from submission.",
            st["body"],
        ),
        Paragraph(
            "1.3 Warranty shall be minimum 24 months from Substation Energization Milestone M-08 (Day 210) "
            "or 30 months from site delivery, whichever occurs first.",
            st["body"],
        ),
        Paragraph(
            "1.4 Mandatory technical requirements marked MANDATORY below are strict pass/fail gates and "
            "cannot be waived or offset by lower commercial pricing.",
            st["body"],
        ),
        Spacer(1, 8),
        Paragraph("2. Bill of Quantities (BOQ)", st["h2"]),
        _styled_table(
            [
                ["Line", "Item Code", "Equipment / Service Description", "Qty", "Unit"],
                ["10", "MV-SWG-15KV", "15 kV Metal-Clad Switchgear Lineup (2000 A, Main-Tie-Main, 40 kA 1s, Type 2B)", "2", "Lineups"],
                ["20", "LV-SWG-480V", "480 V Drawout LV Switchgear Lineup (4000 A Main Bus, >= 65 kAIC, ZSI)", "4", "Lineups"],
                ["30", "TX-CR-2500", "2500 kVA Cast-Resin Dry-Type Transformer (13.8 kV / 480 V, Cu, 115C rise, K-13)", "4", "Units"],
                ["40", "FAT-PKG-01", "Factory Witness Acceptance Testing (FAT) & IEEE/NETA Submittal Package", "1", "Lot"],
                ["50", "SPR-COM-01", "5-Year Critical Spare Parts & 10-Day On-Site Field Commissioning Support", "1", "Lot"],
            ],
            [0.45 * inch, 1.05 * inch, 4.15 * inch, 0.55 * inch, 0.85 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("3. Mandatory & Preferred Technical Specification Matrix", st["h2"]),
        _styled_table(
            [
                ["Req ID", "Category", "Parameter", "Required Specification", "Criticality"],
                ["REQ-TECH-001", "MV Switchgear", "Short-Time Withstand", ">= 40 kA for 1 second (40 kA 1s)", "MANDATORY"],
                ["REQ-TECH-002", "MV Switchgear", "Arc-Resistant Class", "IEEE C37.20.7 Type 2B accessibility", "MANDATORY"],
                ["REQ-TECH-003", "LV Switchgear", "Interrupting Rating", ">= 65 kAIC at 480 V AC", "MANDATORY"],
                ["REQ-TECH-004", "Transformers", "Winding Material", "100% Copper (Cu) windings only (No Al)", "MANDATORY"],
                ["REQ-TECH-005", "Transformers", "Temperature Rise", "<= 115 C rise over 40 C ambient, K-13 rated", "MANDATORY"],
                ["REQ-TECH-006", "Certification", "NRTL Listing", "Active UL 1558 and IEEE C37.20.2 certification", "MANDATORY"],
                ["REQ-TECH-007", "Schedule", "Site Delivery (DDP)", "<= 24 weeks (168 days) from NTP; M-08 Day 210", "MANDATORY"],
                ["REQ-TECH-008", "Monitoring", "Thermal Sensors", "Integrated IR windows & wireless busbar sensors", "PREFERRED"],
                ["REQ-COMM-001", "Commercial", "Payment & Validity", "<= 20% advance with BG; >= 90 days bid validity", "MANDATORY"],
                ["REQ-COMM-002", "Commercial", "Warranty Period", ">= 24 months from energization", "MANDATORY"],
            ],
            [0.95 * inch, 0.95 * inch, 1.25 * inch, 2.85 * inch, 1.05 * inch],
            st,
        ),
        Spacer(1, 10),
        Paragraph("4. Key Milestone Schedule Constraints", st["h2"]),
        Paragraph(
            "Notice to Proceed (NTP): Day 0 | Submittal Approval Target: Day 35 | "
            "Required DDP Equipment Arrival: <= Day 168 (Week 24) | Substation Energization M-08: Day 210 (Week 30).",
            st["body"],
        ),
    ]
    _build_pdf(out_path, story, "DC-SWG-2026-RFQ-001")


def generate_vendor_pdfs() -> None:
    st = _styles()

    # ------------------------------------------------------------------
    # VENDOR 1: Meridian Switchgear Corp. (VND-001)
    # Fully compliant, medium price ($2,845,000), 20-week DDP delivery
    # ------------------------------------------------------------------
    meridian_q = [
        Paragraph("COMMERCIAL QUOTATION: MER-Q-2026-884", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Meridian Switchgear Corp. (Vendor ID: VND-001)<br/>"
            "<b>Reference RFQ:</b> DC-SWG-2026-RFQ-001 | <b>Currency:</b> USD<br/>"
            "<b>Total Quoted Price:</b> $2,845,000.00 DDP Ashburn Data Center Site",
            st["body"],
        ),
        Paragraph("1. Executive Commercial Summary", st["h2"]),
        Paragraph(
            "Meridian Switchgear Corp. offers complete supply, Factory Witness Testing (FAT), DDP delivery, "
            "and commissioning support in full compliance with RFQ DC-SWG-2026-RFQ-001. "
            "Guaranteed DDP site delivery is 20 weeks (140 calendar days) from Notice to Proceed.",
            st["body"],
        ),
        _styled_table(
            [
                ["Commercial Term", "Meridian Offer", "RFQ Alignment"],
                ["Incoterms", "DDP Project Site (Ashburn, VA)", "Compliant"],
                ["Payment Terms", "15% advance with Bank Guarantee; 65% FAT/shipment; 20% delivery/SAT", "Compliant"],
                ["Bid Validity", "90 calendar days from bid closing", "Compliant"],
                ["Warranty", "24 months from energization (30 months max from delivery)", "Compliant"],
                ["Lead Time", "20 weeks (140 days) DDP from NTP", "Compliant"],
            ],
            [1.4 * inch, 4.35 * inch, 1.3 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Itemized Pricing Schedule", st["h2"]),
        _styled_table(
            [
                ["Line", "Item Code", "Description", "Qty", "Unit Price (USD)", "Extended (USD)"],
                ["10", "MV-SWG-15KV", "15 kV Metal-Clad Switchgear Lineup (2000 A, 40 kA 1s, Type 2B)", "2", "$540,000.00", "$1,080,000.00"],
                ["20", "LV-SWG-480V", "480 V Drawout LV Switchgear Lineup (4000 A, 65 kAIC, ZSI)", "4", "$245,000.00", "$980,000.00"],
                ["30", "TX-CR-2500", "2500 kVA Cast-Resin Transformer (Cu windings, 115 C rise, K-13)", "4", "$148,750.00", "$595,000.00"],
                ["40", "FAT-PKG-01", "Factory Witness Acceptance Test & Documentation Package (Included)", "1", "$75,000.00", "$75,000.00"],
                ["50", "SPR-COM-01", "5-Year Spares & 10-Day On-Site Commissioning Support", "1", "$115,000.00", "$115,000.00"],
                ["TOTAL", "-", "Total Lump-Sum DDP Price (Lines 10-50)", "-", "-", "$2,845,000.00"],
            ],
            [0.55 * inch, 0.95 * inch, 2.85 * inch, 0.45 * inch, 1.1 * inch, 1.15 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("3. Exclusions, Assumptions & Clarifications", st["h2"]),
        Paragraph(
            "3.1 Crane unloading at site laydown pad is included via spreader bar; indoor crane rail rigging by buyer.<br/>"
            "3.2 All factory witness travel expenses for up to 4 buyer engineers are included in Line 40.<br/>"
            "3.3 No unresolved commercial deviations or hidden exclusions.",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "meridian_switchgear" / "quotation.pdf",
        meridian_q,
        "Meridian Quotation",
    )

    meridian_t = [
        Paragraph("TECHNICAL SUBMITTAL: MER-TECH-2026-884", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Meridian Switchgear Corp. (VND-001) | "
            "<b>Equipment Series:</b> VoltShield-15MC &amp; ProDraw-480",
            st["body"],
        ),
        Paragraph("1. Technical Compliance Matrix", st["h2"]),
        _styled_table(
            [
                ["Req ID", "Parameter", "Proposed Specification", "Submittal Reference"],
                ["REQ-TECH-001", "MV Short-Time Withstand", "40 kA symmetrical for 1.0 second (tested)", "Sec 2.1 / Test Rep #MV-40A"],
                ["REQ-TECH-002", "MV Arc-Resistant Class", "IEEE C37.20.7 Type 2B certified enclosure", "Sec 2.2 / Cert #ARC-2B-91"],
                ["REQ-TECH-003", "LV Interrupting Rating", "65 kAIC at 480 V AC with ZSI protection", "Sec 3.1 / UL File E482910"],
                ["REQ-TECH-004", "Transformer Windings", "100% Electrolytic Copper (Cu) HV & LV coils", "Sec 4.1 / Datasheet TX-2500"],
                ["REQ-TECH-005", "Transformer Temp Rise", "115 C rise over 40 C ambient, Class F, K-13", "Sec 4.2 / Datasheet TX-2500"],
                ["REQ-TECH-006", "NRTL Certification", "Active UL 1558 and IEEE C37.20.2 listings", "Sec 5.1 / Cert Appendix A"],
                ["REQ-TECH-007", "DDP Delivery Window", "20 weeks (140 days) DDP site from NTP", "Sec 6.1 / Schedule Bar"],
                ["REQ-TECH-008", "Thermal Monitoring", "Integrated IR windows & wireless busbar sensors included", "Sec 2.4 / Sensor Spec"],
            ],
            [0.95 * inch, 1.45 * inch, 2.75 * inch, 1.9 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Detailed Engineering Notes", st["h2"]),
        Paragraph(
            "2.1 MV Switchgear vacuum circuit breakers rated 15 kV, 95 kV BIL, 2000 A main bus, 40 kA 1s withstand.<br/>"
            "2.2 Seismic qualification report for IBC SDC-D will be finalized during 4-week post-NTP submittal package (estimated compliant by similarity).",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "meridian_switchgear" / "technical_submittal.pdf",
        meridian_t,
        "Meridian Technical Submittal",
    )

    # ------------------------------------------------------------------
    # VENDOR 2: Apex Power Systems LLC (VND-002)
    # Lowest price ($2,390,000) BUT fails mandatory tech specs,
    # omits LV kAIC, excludes FAT (est $45k), and has conflicting warranty!
    # ------------------------------------------------------------------
    apex_q = [
        Paragraph("COMMERCIAL QUOTATION: APX-BID-2026-109", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Apex Power Systems LLC (Vendor ID: VND-002)<br/>"
            "<b>Reference RFQ:</b> DC-SWG-2026-RFQ-001 | <b>Currency:</b> USD<br/>"
            "<b>Headline Total Price:</b> $2,390,000.00 EXW Factory Floor (Houston, TX)",
            st["body"],
        ),
        Paragraph("1. Commercial Summary Table", st["h2"]),
        _styled_table(
            [
                ["Commercial Term", "Apex Summary Offer", "Notes"],
                ["Incoterms", "EXW Factory Floor (Houston, TX)", "Freight & insurance NOT included"],
                ["Payment Terms", "20% advance without BG; 70% prior to ex-works release; 10% net 30", "No BG offered"],
                ["Bid Validity", "90 calendar days", "Meets minimum"],
                ["Warranty (Summary)", "24 months from delivery", "CONFLICTS with Section 3 T&Cs"],
                ["Lead Time", "18 weeks (126 days) EXW factory readiness", "Site DDP transit est. +3 weeks (21w total)"],
            ],
            [1.45 * inch, 3.25 * inch, 2.35 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Itemized Pricing Schedule", st["h2"]),
        _styled_table(
            [
                ["Line", "Item Code", "Description", "Qty", "Unit Price (USD)", "Extended (USD)"],
                ["10", "MV-SWG-15KV", "15 kV Metal-Clad Switchgear Lineup (2000 A, 31.5 kA)", "2", "$435,000.00", "$870,000.00"],
                ["20", "LV-SWG-480V", "480 V Drawout LV Switchgear Lineup (4000 A)", "4", "$210,000.00", "$840,000.00"],
                ["30", "TX-CR-2500", "2500 kVA Cast-Resin Transformer (Aluminum Winding Economy)", "4", "$132,500.00", "$530,000.00"],
                ["40", "FAT-PKG-01", "Factory Witness Testing (EXCLUDED - Third-party lab est. $45,000)", "1", "$0.00", "$0.00"],
                ["50", "SPR-COM-01", "Spares & Commissioning Support (5-day site allowance)", "1", "$150,000.00", "$150,000.00"],
                ["TOTAL", "-", "Headline EXW Subtotal (Excludes FAT & DDP Freight)", "-", "-", "$2,390,000.00"],
            ],
            [0.55 * inch, 0.95 * inch, 2.85 * inch, 0.45 * inch, 1.1 * inch, 1.15 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("3. Standard Terms & Conditions (Fine Print)", st["h2"]),
        Paragraph(
            "3.1 Freight & Rigging: Quoted price is strictly EXW Houston. Estimated dedicated flatbed freight "
            "and transit insurance to Ashburn, VA is $68,000.00 (estimated, subject to carrier spot rate).<br/>"
            "3.2 Factory Witness Test Exclusion: Line 40 FAT witness execution and third-party lab fees are "
            "excluded from base bid and billed at cost (estimated $45,000.00).<br/>"
            "3.3 Warranty Rider Conflict: Notwithstanding the Page 1 summary, Apex Standard Terms provide a "
            "12-month factory warranty from shipment date unless Buyer purchases the Extended 24-Month Warranty "
            "Rider for $62,000.00.",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "apex_power_systems" / "quotation.pdf",
        apex_q,
        "Apex Quotation",
    )

    apex_t = [
        Paragraph("TECHNICAL SUBMITTAL: APX-TECH-2026-109", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Apex Power Systems LLC (VND-002) | "
            "<b>Equipment Series:</b> EconVolt-15 &amp; CoreLine-480",
            st["body"],
        ),
        Paragraph("1. Technical Compliance Matrix", st["h2"]),
        _styled_table(
            [
                ["Req ID", "Parameter", "Proposed Specification", "Submittal Reference"],
                ["REQ-TECH-001", "MV Short-Time Withstand", "31.5 kA symmetrical for 1.0 second", "Sec 2.1 / EconVolt Datasheet"],
                ["REQ-TECH-002", "MV Arc-Resistant Class", "IEEE C37.20.7 Type 2A (front-accessible only)", "Sec 2.2 / Enclosure Spec"],
                ["REQ-TECH-003", "LV Interrupting Rating", "PENDING / NOT SPECIFIED IN SUBMITTAL", "Datasheet Sec 3.1 Blank"],
                ["REQ-TECH-004", "Transformer Windings", "High-grade electrical Aluminum (Al) windings", "Sec 4.1 / Economy TX Spec"],
                ["REQ-TECH-005", "Transformer Temp Rise", "115 C rise over 40 C ambient, K-13 rated", "Sec 4.2 / Economy TX Spec"],
                ["REQ-TECH-006", "NRTL Certification", "UL 1558 and IEEE C37.20.2 certified", "Sec 5.1 / Cert Ref"],
                ["REQ-TECH-007", "Delivery Schedule", "18 weeks EXW factory; DDP site arrival unconfirmed (~21 wks est.)", "Sec 6.1 / Ex-Works Note"],
                ["REQ-TECH-008", "Thermal Monitoring", "Not offered in base package", "Sec 2.4"],
            ],
            [0.95 * inch, 1.45 * inch, 2.75 * inch, 1.9 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Technical Deviations & Clarifications", st["h2"]),
        Paragraph(
            "2.1 EconVolt-15 bus bracing is capped at 31.5 kA; 40 kA upgrade is not available in this frame.<br/>"
            "2.2 Cast-resin transformer uses Aluminum foil LV/HV windings to achieve competitive cost reduction.<br/>"
            "2.3 LV switchgear short-circuit kAIC test sheet was omitted from this submission.",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "apex_power_systems" / "technical_submittal.pdf",
        apex_t,
        "Apex Technical Submittal",
    )

    # ------------------------------------------------------------------
    # VENDOR 3: Solstice Electrical Works Inc. (VND-003)
    # Technically superior, highest price ($3,120,000),
    # 26-week (182-day) delivery -> negative schedule float!
    # ------------------------------------------------------------------
    solstice_q = [
        Paragraph("COMMERCIAL QUOTATION: SOL-PRO-2026-442", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Solstice Electrical Works Inc. (Vendor ID: VND-003)<br/>"
            "<b>Reference RFQ:</b> DC-SWG-2026-RFQ-001 | <b>Currency:</b> USD<br/>"
            "<b>Total Quoted Price:</b> $3,120,000.00 DDP Ashburn Data Center Site",
            st["body"],
        ),
        Paragraph("1. Commercial Terms Summary", st["h2"]),
        _styled_table(
            [
                ["Commercial Term", "Solstice Offer", "RFQ Alignment"],
                ["Incoterms", "DDP Project Site (Ashburn, VA)", "Compliant"],
                ["Payment Terms", "10% advance with Bank Guarantee; 70% FAT; 20% site delivery", "Compliant"],
                ["Bid Validity", "120 calendar days", "Exceeds requirement"],
                ["Warranty", "36 months from energization", "Exceeds requirement"],
                ["Lead Time", "26 weeks (182 days) DDP due to imported vacuum bottles", "Exceeds 24-week target"],
            ],
            [1.4 * inch, 4.35 * inch, 1.3 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Itemized Pricing Schedule", st["h2"]),
        _styled_table(
            [
                ["Line", "Item Code", "Description", "Qty", "Unit Price (USD)", "Extended (USD)"],
                ["10", "MV-SWG-15KV", "15 kV Heavy-Duty Switchgear Lineup (2000 A, 50 kA 1s, Type 2B)", "2", "$610,000.00", "$1,220,000.00"],
                ["20", "LV-SWG-480V", "480 V Drawout LV Switchgear Lineup (4000 A, 85 kAIC, ZSI)", "4", "$265,000.00", "$1,060,000.00"],
                ["30", "TX-CR-2500", "2500 kVA Cast-Resin Transformer (Cu windings, 80 C low-loss rise, K-13)", "4", "$157,500.00", "$630,000.00"],
                ["40", "FAT-PKG-01", "Comprehensive Factory Witness Acceptance Testing & Reports", "1", "$65,000.00", "$65,000.00"],
                ["50", "SPR-COM-01", "5-Year Spares & 10-Day Senior Field Engineering Support", "1", "$145,000.00", "$145,000.00"],
                ["TOTAL", "-", "Total Lump-Sum DDP Base Price (Lines 10-50)", "-", "-", "$3,120,000.00"],
            ],
            [0.55 * inch, 0.95 * inch, 2.85 * inch, 0.45 * inch, 1.1 * inch, 1.15 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("3. Delivery Schedule & Optional Adders", st["h2"]),
        Paragraph(
            "3.1 Delivery Constraint: Vacuum interrupter bottles carry an 18-week sub-supplier import lead time. "
            "Confirmed DDP site delivery is 26 weeks (182 calendar days) from NTP.<br/>"
            "3.2 Optional Adder OPT-01: Wireless busbar temperature sensor kit available for +$38,500.00 (not included in base price).",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "solstice_electrical_works" / "quotation.pdf",
        solstice_q,
        "Solstice Quotation",
    )

    solstice_t = [
        Paragraph("TECHNICAL SUBMITTAL: SOL-TECH-2026-442", st["title"]),
        Paragraph(
            "<b>Vendor:</b> Solstice Electrical Works Inc. (VND-003) | "
            "<b>Equipment Series:</b> TitanArc-15X &amp; DuraBus-480",
            st["body"],
        ),
        Paragraph("1. Technical Compliance Matrix", st["h2"]),
        _styled_table(
            [
                ["Req ID", "Parameter", "Proposed Specification", "Submittal Reference"],
                ["REQ-TECH-001", "MV Short-Time Withstand", "50 kA symmetrical for 1.0 second (exceeds 40 kA)", "Sec 2.1 / Test Rep #TA-50"],
                ["REQ-TECH-002", "MV Arc-Resistant Class", "IEEE C37.20.7 Type 2B certified enclosure", "Sec 2.2 / Cert #TA-2B"],
                ["REQ-TECH-003", "LV Interrupting Rating", "85 kAIC at 480 V AC with ZSI", "Sec 3.1 / UL File E991042"],
                ["REQ-TECH-004", "Transformer Windings", "100% Copper (Cu) vacuum-cast windings", "Sec 4.1 / TX-Ultra Spec"],
                ["REQ-TECH-005", "Transformer Temp Rise", "80 C rise over 40 C ambient, K-13 rated", "Sec 4.2 / TX-Ultra Spec"],
                ["REQ-TECH-006", "NRTL Certification", "Active UL 1558 and IEEE C37.20.2 listings", "Sec 5.1 / Cert Appendix"],
                ["REQ-TECH-007", "DDP Delivery Window", "26 weeks (182 days) DDP site from NTP", "Sec 6.1 / Lead Time Chart"],
                ["REQ-TECH-008", "Thermal Monitoring", "IR viewing ports included; wireless sensors optional (+$38,500)", "Sec 2.4 / Option OPT-01"],
            ],
            [0.95 * inch, 1.45 * inch, 2.75 * inch, 1.9 * inch],
            st,
        ),
        PageBreak(),
        Paragraph("2. Sub-Supplier Lead Time Breakdown", st["h2"]),
        Paragraph(
            "2.1 Imported 50 kA vacuum interrupter bottles require 126 days (18 weeks) procurement lead time, "
            "driving total DDP arrival to Day 182 (Week 26).",
            st["body"],
        ),
    ]
    _build_pdf(
        SYNTHETIC_DIR / "vendors" / "solstice_electrical_works" / "technical_submittal.pdf",
        solstice_t,
        "Solstice Technical Submittal",
    )


def compute_cpm_from_graph(
    tasks: list[dict[str, Any]],
    edges: list[dict[str, Any]],
    target_milestone_day: int,
) -> dict[str, Any]:
    """Compute exact early/late dates, total float, free float, and critical path using NetworkX DAG."""
    graph = nx.DiGraph()
    task_map = {t["task_id"]: dict(t) for t in tasks}

    for tid, tdata in task_map.items():
        graph.add_node(tid, duration=int(tdata["duration_days"]))

    for edge in edges:
        graph.add_edge(
            edge["predecessor_id"],
            edge["successor_id"],
            dependency_type=edge.get("dependency_type", "FS"),
            lag_days=int(edge.get("lag_days", 0)),
        )

    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Schedule dependency graph contains a cycle.")

    topo_order = list(nx.topological_sort(graph))

    # Forward pass
    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    for tid in topo_order:
        preds = list(graph.predecessors(tid))
        dur = graph.nodes[tid]["duration"]
        if not preds:
            es[tid] = 0
        else:
            candidate_starts: list[int] = []
            for p in preds:
                edata = graph.edges[p, tid]
                lag = edata["lag_days"]
                dtype = edata["dependency_type"]
                if dtype == "FS":
                    candidate_starts.append(ef[p] + lag)
                elif dtype == "SS":
                    candidate_starts.append(es[p] + lag)
                elif dtype == "FF":
                    candidate_starts.append(ef[p] + lag - dur)
                elif dtype == "SF":
                    candidate_starts.append(es[p] + lag - dur)
            es[tid] = max(0, max(candidate_starts))
        ef[tid] = es[tid] + dur

    project_duration = max(ef.values()) if ef else 0
    # Target-constrained backward pass anchored to target_milestone_day so negative float surfaces deterministically!
    ls: dict[str, int] = {}
    lf: dict[str, int] = {}
    for tid in reversed(topo_order):
        succs = list(graph.successors(tid))
        dur = graph.nodes[tid]["duration"]
        if not succs:
            lf[tid] = target_milestone_day
        else:
            candidate_finishes: list[int] = []
            for s in succs:
                edata = graph.edges[tid, s]
                lag = edata["lag_days"]
                dtype = edata["dependency_type"]
                if dtype == "FS":
                    candidate_finishes.append(ls[s] - lag)
                elif dtype == "SS":
                    candidate_finishes.append(ls[s] - lag + dur)
                elif dtype == "FF":
                    candidate_finishes.append(lf[s] - lag)
                elif dtype == "SF":
                    candidate_finishes.append(lf[s] - lag + dur)
            lf[tid] = min(candidate_finishes)
        ls[tid] = lf[tid] - dur

    computed_tasks: list[dict[str, Any]] = []
    critical_ids: list[str] = []
    for tid in topo_order:
        succs = list(graph.successors(tid))
        total_float = ls[tid] - es[tid]
        if not succs:
            free_float = max(0, target_milestone_day - ef[tid]) if ef[tid] <= target_milestone_day else target_milestone_day - ef[tid]
        else:
            ff_candidates = []
            for s in succs:
                edata = graph.edges[tid, s]
                if edata["dependency_type"] == "FS":
                    ff_candidates.append(es[s] - ef[tid] - edata["lag_days"])
                else:
                    ff_candidates.append(total_float)
            free_float = min(ff_candidates)

        is_critical = total_float <= 0
        if is_critical:
            critical_ids.append(tid)

        row = dict(task_map[tid])
        row.update(
            {
                "early_start_day": es[tid],
                "early_finish_day": ef[tid],
                "late_start_day": ls[tid],
                "late_finish_day": lf[tid],
                "total_float_days": total_float,
                "free_float_days": free_float,
                "is_critical": is_critical,
            }
        )
        computed_tasks.append(row)

    # Also record pure zero-slack longest path task IDs relative to project_duration
    longest_path_ids = [
        tid
        for tid in topo_order
        if (ls[tid] - es[tid]) == (target_milestone_day - project_duration)
    ]

    return {
        "project_duration_days": project_duration,
        "target_milestone_day": target_milestone_day,
        "schedule_margin_days": target_milestone_day - project_duration,
        "has_negative_float": project_duration > target_milestone_day,
        "critical_task_ids": longest_path_ids,
        "zero_or_negative_float_task_ids": critical_ids,
        "tasks": computed_tasks,
    }


def generate_schedule_workbook(out_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate realistic multi-sheet XLSX schedule with explicit dependency edges."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    target_day = 210

    baseline_tasks = [
        {"task_id": "T-01", "wbs_code": "1.0", "name": "Notice to Proceed (NTP)", "duration_days": 0, "milestone_target_day": 0},
        {"task_id": "T-02", "wbs_code": "1.1", "name": "Engineering Submittal Preparation", "duration_days": 21, "milestone_target_day": 21},
        {"task_id": "T-03", "wbs_code": "1.2", "name": "Owner Submittal Review & Approval", "duration_days": 14, "milestone_target_day": 35},
        {"task_id": "T-04", "wbs_code": "2.1", "name": "Long-Lead Vacuum Interrupter & Relay Procurement", "duration_days": 49, "milestone_target_day": 84},
        {"task_id": "T-05", "wbs_code": "2.2", "name": "MV/LV Switchgear & Transformer Fabrication", "duration_days": 56, "milestone_target_day": 140},
        {"task_id": "T-06", "wbs_code": "2.3", "name": "Factory Witness Acceptance Test (FAT)", "duration_days": 7, "milestone_target_day": 147},
        {"task_id": "T-07", "wbs_code": "2.4", "name": "Inland/Ocean Freight & Customs to Site (DDP)", "duration_days": 14, "milestone_target_day": 161},
        {"task_id": "T-08", "wbs_code": "3.1", "name": "Data Center Electrical Room Pads & Conduits (Civil)", "duration_days": 65, "milestone_target_day": 150},
        {"task_id": "T-09", "wbs_code": "3.2", "name": "Equipment Rigging & Placement on Pads", "duration_days": 7, "milestone_target_day": 175},
        {"task_id": "T-10", "wbs_code": "3.3", "name": "MV/LV Busway & Cable Terminations", "duration_days": 14, "milestone_target_day": 189},
        {"task_id": "T-11", "wbs_code": "4.1", "name": "NETA Acceptance Testing & Protection Relay Calibration", "duration_days": 14, "milestone_target_day": 203},
        {"task_id": "T-12", "wbs_code": "4.2", "name": "Substation Energization Milestone (M-08)", "duration_days": 0, "milestone_target_day": 210},
    ]

    dependencies = [
        {"predecessor_id": "T-01", "successor_id": "T-02", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-01", "successor_id": "T-08", "dependency_type": "FS", "lag_days": 15},
        {"predecessor_id": "T-02", "successor_id": "T-03", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-03", "successor_id": "T-04", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-04", "successor_id": "T-05", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-05", "successor_id": "T-06", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-06", "successor_id": "T-07", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-07", "successor_id": "T-09", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-08", "successor_id": "T-09", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-09", "successor_id": "T-10", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-10", "successor_id": "T-11", "dependency_type": "FS", "lag_days": 0},
        {"predecessor_id": "T-11", "successor_id": "T-12", "dependency_type": "FS", "lag_days": 0},
    ]

    vendor_scenarios = [
        {
            "vendor_id": "VND-001",
            "vendor_name": "Meridian Switchgear Corp.",
            "t04_days": 42,
            "t05_days": 42,
            "t06_days": 7,
            "t07_days": 14,
            "ddp_status": "CONFIRMED",
            "notes": "20-week (140-day) guaranteed DDP arrival including FAT and transit.",
        },
        {
            "vendor_id": "VND-002",
            "vendor_name": "Apex Power Systems LLC",
            "t04_days": 40,
            "t05_days": 44,
            "t06_days": 7,
            "t07_days": 21,
            "ddp_status": "ESTIMATED",
            "notes": "Quoted 18 weeks EXW only; T-06 FAT excluded and T-07 transit estimated at 21 days.",
        },
        {
            "vendor_id": "VND-003",
            "vendor_name": "Solstice Electrical Works Inc.",
            "t04_days": 84,
            "t05_days": 42,
            "t06_days": 7,
            "t07_days": 14,
            "ddp_status": "CONFIRMED",
            "notes": "26-week (182-day) DDP arrival driven by 18-week imported vacuum interrupter bottles.",
        },
    ]

    wb = Workbook()
    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_info = wb.active
    ws_info.title = "Project_Info"
    ws_info.append(["Key", "Value"])
    for cell in ws_info[1]:
        cell.fill = header_fill
        cell.font = header_font
    info_rows = [
        ["project_id", "dc-ph2-swg-2026"],
        ["package_code", "DC-SWG-2026-001"],
        ["project_name", "Tier-III Hyperscale Data Center Phase 2 Switchgear Package"],
        ["target_ddp_day", 168],
        ["target_energization_day", target_day],
        ["calendar_unit", "calendar_days"],
    ]
    for r in info_rows:
        ws_info.append(r)

    ws_tasks = wb.create_sheet("Baseline_Tasks")
    ws_tasks.append(["task_id", "wbs_code", "name", "duration_days", "milestone_target_day"])
    for cell in ws_tasks[1]:
        cell.fill = header_fill
        cell.font = header_font
    for t in baseline_tasks:
        ws_tasks.append(
            [t["task_id"], t["wbs_code"], t["name"], t["duration_days"], t["milestone_target_day"]]
        )

    ws_deps = wb.create_sheet("Dependencies")
    ws_deps.append(["predecessor_id", "successor_id", "dependency_type", "lag_days"])
    for cell in ws_deps[1]:
        cell.fill = header_fill
        cell.font = header_font
    for d in dependencies:
        ws_deps.append(
            [d["predecessor_id"], d["successor_id"], d["dependency_type"], d["lag_days"]]
        )

    ws_vendors = wb.create_sheet("Vendor_Lead_Time_Scenarios")
    ws_vendors.append(
        ["vendor_id", "vendor_name", "T-04_days", "T-05_days", "T-06_days", "T-07_days", "ddp_status", "notes"]
    )
    for cell in ws_vendors[1]:
        cell.fill = header_fill
        cell.font = header_font
    for v in vendor_scenarios:
        ws_vendors.append(
            [
                v["vendor_id"],
                v["vendor_name"],
                v["t04_days"],
                v["t05_days"],
                v["t06_days"],
                v["t07_days"],
                v["ddp_status"],
                v["notes"],
            ]
        )

    for ws in wb.worksheets:
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 52)

    wb.save(str(out_path))
    return baseline_tasks, dependencies, vendor_scenarios


def generate_ground_truth(
    baseline_tasks: list[dict[str, Any]],
    dependencies: list[dict[str, Any]],
    vendor_scenarios: list[dict[str, Any]],
) -> None:
    """Write separate ground-truth JSON fixtures verified against real PDF extraction and CPM graph."""
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)

    # 1. RFQ Requirements Ground Truth
    rfq_pdf = SYNTHETIC_DIR / "rfq" / "DC-SWG-2026-RFQ-001.pdf"
    rfq_extracted = extract_pdf_document(rfq_pdf, "gt_rfq", _sha256_file(rfq_pdf))

    rfq_reqs = [
        {
            "requirement_id": "REQ-TECH-001",
            "category": "MV Switchgear",
            "title": "MV Short-Time Withstand Current",
            "specification_text": ">= 40 kA for 1 second (40 kA 1s)",
            "parameter_name": "mv_short_time_withstand_ka",
            "expected_operator": ">=",
            "expected_value": "40",
            "unit": "kA",
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-002",
            "category": "MV Switchgear",
            "title": "Arc-Resistant Class",
            "specification_text": "IEEE C37.20.7 Type 2B accessibility",
            "parameter_name": "arc_resistant_class",
            "expected_operator": "contains",
            "expected_value": "Type 2B",
            "unit": None,
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-003",
            "category": "LV Switchgear",
            "title": "LV Interrupting Rating",
            "specification_text": ">= 65 kAIC at 480 V AC",
            "parameter_name": "lv_interrupting_kaic",
            "expected_operator": ">=",
            "expected_value": "65",
            "unit": "kAIC",
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-004",
            "category": "Transformers",
            "title": "Transformer Winding Material",
            "specification_text": "100% Copper (Cu) windings only (No Al)",
            "parameter_name": "transformer_winding_material",
            "expected_operator": "contains",
            "expected_value": "Copper",
            "unit": None,
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-005",
            "category": "Transformers",
            "title": "Transformer Temperature Rise",
            "specification_text": "<= 115 C rise over 40 C ambient, K-13 rated",
            "parameter_name": "transformer_temp_rise_c",
            "expected_operator": "<=",
            "expected_value": "115",
            "unit": "C",
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-006",
            "category": "Certification",
            "title": "NRTL Listing",
            "specification_text": "Active UL 1558 and IEEE C37.20.2 certification",
            "parameter_name": "nrtl_listing",
            "expected_operator": "certified",
            "expected_value": "UL 1558",
            "unit": None,
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-007",
            "category": "Schedule",
            "title": "Site Delivery Window (DDP)",
            "specification_text": "<= 24 weeks (168 days) from NTP; M-08 Day 210",
            "parameter_name": "ddp_delivery_weeks",
            "expected_operator": "<=",
            "expected_value": "24",
            "unit": "weeks",
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-TECH-008",
            "category": "Monitoring",
            "title": "Thermal Sensors",
            "specification_text": "Integrated IR windows & wireless busbar sensors",
            "parameter_name": "thermal_monitoring",
            "expected_operator": "contains",
            "expected_value": "wireless",
            "unit": None,
            "is_mandatory": False,
        },
        {
            "requirement_id": "REQ-COMM-001",
            "category": "Commercial",
            "title": "Payment & Bid Validity",
            "specification_text": "<= 20% advance with BG; >= 90 days bid validity",
            "parameter_name": "payment_and_validity",
            "expected_operator": "certified",
            "expected_value": "90 days",
            "unit": None,
            "is_mandatory": True,
        },
        {
            "requirement_id": "REQ-COMM-002",
            "category": "Commercial",
            "title": "Warranty Period",
            "specification_text": ">= 24 months from energization",
            "parameter_name": "warranty_months",
            "expected_operator": ">=",
            "expected_value": "24",
            "unit": "months",
            "is_mandatory": True,
        },
    ]

    for req in rfq_reqs:
        cits = locate_citations_in_document(
            rfq_extracted, req["requirement_id"], document_name="DC-SWG-2026-RFQ-001.pdf", section_or_table="Technical Matrix"
        )
        req["source_citations"] = [c.model_dump(mode="json") for c in cits[:1]]

    (GROUND_TRUTH_DIR / "rfq_requirements.json").write_text(
        json.dumps(
            {
                "project_id": "dc-ph2-swg-2026",
                "rfq_reference": "DC-SWG-2026-RFQ-001",
                "target_energization_day": 210,
                "required_ddp_weeks": 24,
                "requirements": rfq_reqs,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Commercial Quotations Ground Truth
    commercial_gt = {
        "project_id": "dc-ph2-swg-2026",
        "currency": "USD",
        "vendors": [
            {
                "vendor_id": "VND-001",
                "vendor_name": "Meridian Switchgear Corp.",
                "quoted_subtotal": 2845000.0,
                "normalized_total_ddp": 2845000.0,
                "arithmetic_consistent": True,
                "incoterms": "DDP Project Site (Ashburn, VA)",
                "incoterms_status": InformationStatus.CONFIRMED.value,
                "warranty_months": 24,
                "warranty_status": InformationStatus.CONFIRMED.value,
                "bid_validity_days": 90,
                "quoted_lead_time_weeks": 20.0,
                "estimated_additions": [],
                "conflicts": [],
                "missing_items": [],
                "overall_status": InformationStatus.CONFIRMED.value,
            },
            {
                "vendor_id": "VND-002",
                "vendor_name": "Apex Power Systems LLC",
                "quoted_subtotal": 2390000.0,
                "normalized_total_ddp": 2565000.0,
                "arithmetic_consistent": True,
                "incoterms": "EXW Factory Floor (Houston, TX)",
                "incoterms_status": InformationStatus.CONFIRMED.value,
                "warranty_months": None,
                "warranty_status": InformationStatus.CONFLICTING.value,
                "bid_validity_days": 90,
                "quoted_lead_time_weeks": 18.0,
                "estimated_additions": [
                    {"item": "Estimated DDP Freight & Insurance", "amount": 68000.0, "status": InformationStatus.ESTIMATED.value},
                    {"item": "Excluded FAT Lab & Witness Allowance", "amount": 45000.0, "status": InformationStatus.ESTIMATED.value},
                    {"item": "Extended 24-Month Warranty Rider", "amount": 62000.0, "status": InformationStatus.CONFLICTING.value},
                ],
                "conflicts": [
                    "Page 1 Summary states '24 months from delivery' while Section 3.3 fine print restricts standard warranty to 12 months unless $62,000 rider is purchased."
                ],
                "missing_items": ["Guaranteed DDP arrival date", "Bank Guarantee for 20% advance"],
                "overall_status": InformationStatus.CONFLICTING.value,
            },
            {
                "vendor_id": "VND-003",
                "vendor_name": "Solstice Electrical Works Inc.",
                "quoted_subtotal": 3120000.0,
                "normalized_total_ddp": 3120000.0,
                "arithmetic_consistent": True,
                "incoterms": "DDP Project Site (Ashburn, VA)",
                "incoterms_status": InformationStatus.CONFIRMED.value,
                "warranty_months": 36,
                "warranty_status": InformationStatus.CONFIRMED.value,
                "bid_validity_days": 120,
                "quoted_lead_time_weeks": 26.0,
                "estimated_additions": [
                    {"item": "Optional Wireless Busbar Sensors (OPT-01)", "amount": 38500.0, "status": InformationStatus.ESTIMATED.value}
                ],
                "conflicts": [],
                "missing_items": [],
                "overall_status": InformationStatus.CONFIRMED.value,
            },
        ],
    }
    (GROUND_TRUTH_DIR / "commercial_quotations.json").write_text(
        json.dumps(commercial_gt, indent=2), encoding="utf-8"
    )

    # 3. Technical Compliance Ground Truth
    technical_gt = {
        "project_id": "dc-ph2-swg-2026",
        "mandatory_price_override_allowed": False,
        "default_compliance_state": ComplianceState.UNKNOWN.value,
        "vendors": [
            {
                "vendor_id": "VND-001",
                "vendor_name": "Meridian Switchgear Corp.",
                "mandatory_failures": 0,
                "disqualified_for_mandatory_non_compliance": False,
                "checks": [
                    {"requirement_id": "REQ-TECH-001", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "40 kA 1s"},
                    {"requirement_id": "REQ-TECH-002", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "IEEE C37.20.7 Type 2B"},
                    {"requirement_id": "REQ-TECH-003", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "65 kAIC"},
                    {"requirement_id": "REQ-TECH-004", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "100% Copper"},
                    {"requirement_id": "REQ-TECH-005", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "115 C rise, K-13"},
                    {"requirement_id": "REQ-TECH-006", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "UL 1558 & IEEE C37.20.2"},
                    {"requirement_id": "REQ-TECH-007", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "20 weeks DDP"},
                    {"requirement_id": "REQ-TECH-008", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "IR windows & wireless sensors included"},
                ],
            },
            {
                "vendor_id": "VND-002",
                "vendor_name": "Apex Power Systems LLC",
                "mandatory_failures": 3,
                "disqualified_for_mandatory_non_compliance": True,
                "note": "Lowest headline price ($2,390,000) CANNOT override 3 mandatory technical failures and 1 missing/UNKNOWN mandatory rating.",
                "checks": [
                    {"requirement_id": "REQ-TECH-001", "compliance_state": ComplianceState.NON_COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "31.5 kA 1s"},
                    {"requirement_id": "REQ-TECH-002", "compliance_state": ComplianceState.NON_COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "Type 2A (front only)"},
                    {"requirement_id": "REQ-TECH-003", "compliance_state": ComplianceState.UNKNOWN.value, "status": InformationStatus.MISSING.value, "proposed": None},
                    {"requirement_id": "REQ-TECH-004", "compliance_state": ComplianceState.NON_COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "Aluminum (Al) windings"},
                    {"requirement_id": "REQ-TECH-005", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "115 C rise, K-13"},
                    {"requirement_id": "REQ-TECH-006", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "UL 1558 & IEEE C37.20.2"},
                    {"requirement_id": "REQ-TECH-007", "compliance_state": ComplianceState.UNKNOWN.value, "status": InformationStatus.ESTIMATED.value, "proposed": "~21 weeks est. DDP"},
                    {"requirement_id": "REQ-TECH-008", "compliance_state": ComplianceState.NON_COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "Not offered (preferred item)"},
                ],
            },
            {
                "vendor_id": "VND-003",
                "vendor_name": "Solstice Electrical Works Inc.",
                "mandatory_failures": 1,
                "disqualified_for_mandatory_non_compliance": True,
                "checks": [
                    {"requirement_id": "REQ-TECH-001", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "50 kA 1s"},
                    {"requirement_id": "REQ-TECH-002", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "IEEE C37.20.7 Type 2B"},
                    {"requirement_id": "REQ-TECH-003", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "85 kAIC"},
                    {"requirement_id": "REQ-TECH-004", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "100% Copper"},
                    {"requirement_id": "REQ-TECH-005", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "80 C rise, K-13"},
                    {"requirement_id": "REQ-TECH-006", "compliance_state": ComplianceState.COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "UL 1558 & IEEE C37.20.2"},
                    {"requirement_id": "REQ-TECH-007", "compliance_state": ComplianceState.NON_COMPLIANT.value, "status": InformationStatus.CONFIRMED.value, "proposed": "26 weeks (182 days) DDP"},
                    {"requirement_id": "REQ-TECH-008", "compliance_state": ComplianceState.PARTIAL.value, "status": InformationStatus.CONFIRMED.value, "proposed": "IR ports included; wireless sensors optional (+$38,500)"},
                ],
            },
        ],
    }
    (GROUND_TRUTH_DIR / "technical_compliance.json").write_text(
        json.dumps(technical_gt, indent=2), encoding="utf-8"
    )

    # 4. Schedule Baseline & Vendor CPM Ground Truth (Derived directly via NetworkX DAG!)
    baseline_cpm = compute_cpm_from_graph(baseline_tasks, dependencies, target_milestone_day=210)
    vendor_cpm_results: dict[str, Any] = {}
    for scen in vendor_scenarios:
        v_tasks = [dict(t) for t in baseline_tasks]
        for t in v_tasks:
            if t["task_id"] == "T-04":
                t["duration_days"] = scen["t04_days"]
            elif t["task_id"] == "T-05":
                t["duration_days"] = scen["t05_days"]
            elif t["task_id"] == "T-06":
                t["duration_days"] = scen["t06_days"]
            elif t["task_id"] == "T-07":
                t["duration_days"] = scen["t07_days"]
        cpm = compute_cpm_from_graph(v_tasks, dependencies, target_milestone_day=210)
        cpm["vendor_name"] = scen["vendor_name"]
        cpm["ddp_status"] = scen["ddp_status"]
        vendor_cpm_results[scen["vendor_id"]] = cpm

    (GROUND_TRUTH_DIR / "schedule_baseline.json").write_text(
        json.dumps(
            {
                "project_id": "dc-ph2-swg-2026",
                "derived_from_dependency_graph": True,
                "baseline_cpm": baseline_cpm,
                "vendor_cpm_scenarios": vendor_cpm_results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    # 5. Expected Evidence Checks Ground Truth (Real measured pages + bboxes from synthetic PDFs)
    evidence_probes = [
        ("meridian_quotation", SYNTHETIC_DIR / "vendors" / "meridian_switchgear" / "quotation.pdf", "$2,845,000.00", "2,845,000.00"),
        ("meridian_tech", SYNTHETIC_DIR / "vendors" / "meridian_switchgear" / "technical_submittal.pdf", "40 kA symmetrical", "40 kA"),
        ("apex_quotation", SYNTHETIC_DIR / "vendors" / "apex_power_systems" / "quotation.pdf", "12-month factory warranty", "12-month"),
        ("apex_tech", SYNTHETIC_DIR / "vendors" / "apex_power_systems" / "technical_submittal.pdf", "Aluminum (Al) windings", "Aluminum"),
        ("solstice_quotation", SYNTHETIC_DIR / "vendors" / "solstice_electrical_works" / "quotation.pdf", "26 weeks (182 calendar days)", "182"),
        ("solstice_tech", SYNTHETIC_DIR / "vendors" / "solstice_electrical_works" / "technical_submittal.pdf", "50 kA symmetrical", "50 kA"),
    ]
    positive_checks = []
    for label, pdf_file, query, key_val in evidence_probes:
        ext = extract_pdf_document(pdf_file, label, _sha256_file(pdf_file))
        cits = locate_citations_in_document(ext, query, document_name=pdf_file.name)
        if not cits:
            raise RuntimeError(f"Failed to locate expected ground-truth quote '{query}' in {pdf_file}")
        positive_checks.append(
            {
                "probe_id": label,
                "relative_pdf_path": str(pdf_file.relative_to(REPO_ROOT)).replace("\\", "/"),
                "expected_numeric_or_key": key_val,
                "citation": cits[0].model_dump(mode="json"),
            }
        )

    (GROUND_TRUTH_DIR / "expected_evidence_checks.json").write_text(
        json.dumps(
            {
                "project_id": "dc-ph2-swg-2026",
                "positive_checks": positive_checks,
                "negative_checks": [
                    {
                        "probe_id": "fabricated_quote",
                        "relative_pdf_path": "data/synthetic/dc_switchgear_pkg/vendors/apex_power_systems/technical_submittal.pdf",
                        "page_number": 1,
                        "quoted_text": "80 kA symmetrical withstand certified for 3 seconds",
                        "expected_outcome": "UNVERIFIED_MISSING_QUOTE",
                    },
                    {
                        "probe_id": "wrong_page_citation",
                        "relative_pdf_path": "data/synthetic/dc_switchgear_pkg/vendors/meridian_switchgear/quotation.pdf",
                        "page_number": 1,
                        "quoted_text": "No unresolved commercial deviations or hidden exclusions",
                        "expected_outcome": "MISMATCHED_PAGE",
                    },
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def main() -> None:
    generate_rfq_pdf(SYNTHETIC_DIR / "rfq" / "DC-SWG-2026-RFQ-001.pdf")
    generate_vendor_pdfs()
    tasks, deps, scenarios = generate_schedule_workbook(
        SYNTHETIC_DIR / "schedule" / "master_project_schedule.xlsx"
    )
    generate_ground_truth(tasks, deps, scenarios)
    print(f"Generated synthetic procurement dataset in {SYNTHETIC_DIR}")
    print(f"Generated ground truth fixtures in {GROUND_TRUTH_DIR}")


if __name__ == "__main__":
    main()
