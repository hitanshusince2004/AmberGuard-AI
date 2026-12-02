"""FastMCP server exposing AmberGuard AI procurement intelligence tools (Phases 1-5).

Canonical Phase 5 interoperable tools:
- analyze_vendor_bids
- audit_technical_compliance
- analyze_schedule_risk
- generate_procurement_recommendation
- retrieve_source_evidence

Preserves foundation/legacy Phase 1-4 tool aliases via shared deterministic handlers.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastmcp import FastMCP

from app.agents.bid_intelligence import run_bid_intelligence_agent
from app.agents.decision_engine import run_decision_engine
from app.agents.schedule_risk import run_schedule_risk_agent
from app.agents.technical_compliance import run_technical_compliance_agent
from app.agents.workflow import run_complete_procurement_workflow
from app.core.config import get_settings
from app.core.database import check_database_health, init_database
from app.core.security import SecurityValidationError
from app.schemas.common import BoundingBox, EvidenceCitation
from app.schemas.decision import AuditLogEntry, CompleteWorkflowRequest
from app.schemas.verification import EvidenceVerificationRequest
from app.services.evidence_verifier import (
    locate_citations_in_document,
    normalize_text,
    verify_citation,
)
from app.services.storage import (
    append_audit_log,
    get_document_record,
    list_documents,
    load_extracted_document,
)

mcp = FastMCP("amberguard-ai")


def _mcp_error(error_code: str, detail: str, status_code: int = 400) -> dict[str, object]:
    return {
        "error": True,
        "error_code": error_code,
        "status_code": status_code,
        "detail": detail,
    }


def _execute_bid_analysis(
    *,
    project_id: str,
    rfq_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        report = run_bid_intelligence_agent(
            settings=settings,
            project_id=project_id,
            rfq_document_id=rfq_document_id,
            quotation_document_ids=quotation_document_ids,
        )
        append_audit_log(
            settings,
            AuditLogEntry(
                log_id=f"aud_{uuid.uuid4().hex[:12]}",
                project_id=report.project_id,
                actor="fastmcp:analyze_vendor_bids",
                actor_type="mcp_client",
                action="MCP_BID_ANALYSIS",
                status=report.agent_result.status,
                details={"run_id": report.run_id, "vendor_count": len(report.vendors)},
                created_at=datetime.now(timezone.utc),
            ),
        )
        return report.model_dump(mode="json")
    except SecurityValidationError as exc:
        return _mcp_error("BID_ANALYSIS_FAILED", str(exc), exc.status_code)


def _execute_technical_audit(
    *,
    project_id: str,
    rfq_document_id: Optional[str] = None,
    submittal_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        report = run_technical_compliance_agent(
            settings=settings,
            project_id=project_id,
            rfq_document_id=rfq_document_id,
            submittal_document_ids=submittal_document_ids,
        )
        append_audit_log(
            settings,
            AuditLogEntry(
                log_id=f"aud_{uuid.uuid4().hex[:12]}",
                project_id=report.project_id,
                actor="fastmcp:audit_technical_compliance",
                actor_type="mcp_client",
                action="MCP_TECHNICAL_AUDIT",
                status=report.agent_result.status,
                details={
                    "run_id": report.run_id,
                    "eligible_vendor_ids": report.eligible_vendor_ids,
                    "blocked_vendor_ids": report.blocked_vendor_ids,
                },
                created_at=datetime.now(timezone.utc),
            ),
        )
        return report.model_dump(mode="json")
    except SecurityValidationError as exc:
        return _mcp_error("TECHNICAL_COMPLIANCE_FAILED", str(exc), exc.status_code)


def _execute_schedule_analysis(
    *,
    project_id: str,
    schedule_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
    daily_delay_cost_usd: Optional[float] = None,
    what_if_delay_days: int = 0,
    what_if_vendor_id: Optional[str] = None,
) -> dict[str, object]:
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        report = run_schedule_risk_agent(
            settings=settings,
            project_id=project_id,
            schedule_document_id=schedule_document_id,
            quotation_document_ids=quotation_document_ids,
            daily_delay_cost_usd=daily_delay_cost_usd,
            what_if_delay_days=what_if_delay_days,
            what_if_vendor_id=what_if_vendor_id,
            persist=True,
        )
        append_audit_log(
            settings,
            AuditLogEntry(
                log_id=f"aud_{uuid.uuid4().hex[:12]}",
                project_id=report.project_id,
                actor="fastmcp:analyze_schedule_risk",
                actor_type="mcp_client",
                action="MCP_SCHEDULE_RISK",
                status=report.agent_result.status,
                details={
                    "run_id": report.run_id,
                    "graph_valid": report.graph_valid,
                    "what_if_delay_days": what_if_delay_days,
                },
                created_at=datetime.now(timezone.utc),
            ),
        )
        return report.model_dump(mode="json")
    except SecurityValidationError as exc:
        return _mcp_error("SCHEDULE_RISK_FAILED", str(exc), exc.status_code)


@mcp.tool
def health_check() -> dict[str, object]:
    """Return AmberGuard AI service, Phase 5 agent registry, and SQLite readiness."""
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    db_ok = check_database_health(settings.resolved_sqlite_path)
    return {
        "service": "amberguard-ai",
        "phase": "phase-5-decision-engine-and-mcp",
        "database_ok": db_ok,
        "allowed_extensions": sorted(settings.allowed_extensions_set),
    }


@mcp.tool
def list_project_documents(project_id: Optional[str] = None) -> dict[str, object]:
    """List ingested procurement documents with version, vendor links, and SHA-256 metadata."""
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        docs = list_documents(settings, project_id=project_id)
    except SecurityValidationError as exc:
        return _mcp_error("INVALID_PROJECT_ID", str(exc), exc.status_code)
    return {
        "project_id": project_id,
        "count": len(docs),
        "documents": [d.model_dump(mode="json") for d in docs],
    }


@mcp.tool
def analyze_vendor_bids(
    project_id: str,
    rfq_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    """Analyze uploaded vendor quotations against the RFQ baseline to normalize landed costs and flag hidden costs or conflicts."""
    return _execute_bid_analysis(
        project_id=project_id,
        rfq_document_id=rfq_document_id,
        quotation_document_ids=quotation_document_ids,
    )


@mcp.tool
def audit_technical_compliance(
    project_id: str,
    rfq_document_id: Optional[str] = None,
    submittal_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    """Audit vendor technical submittals against RFQ specifications using unit normalization and non-overridable mandatory gates."""
    return _execute_technical_audit(
        project_id=project_id,
        rfq_document_id=rfq_document_id,
        submittal_document_ids=submittal_document_ids,
    )


@mcp.tool
def analyze_schedule_risk(
    project_id: str,
    schedule_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
    daily_delay_cost_usd: Optional[float] = None,
    what_if_delay_days: int = 0,
    what_if_vendor_id: Optional[str] = None,
) -> dict[str, object]:
    """Build a NetworkX CPM schedule dependency graph and simulate vendor delivery delays, float absorption, and financial exposure."""
    return _execute_schedule_analysis(
        project_id=project_id,
        schedule_document_id=schedule_document_id,
        quotation_document_ids=quotation_document_ids,
        daily_delay_cost_usd=daily_delay_cost_usd,
        what_if_delay_days=what_if_delay_days,
        what_if_vendor_id=what_if_vendor_id,
    )


@mcp.tool
def generate_procurement_recommendation(
    project_id: str,
    daily_delay_cost_usd: Optional[float] = None,
    bid_run_id: Optional[str] = None,
    tech_run_id: Optional[str] = None,
    schedule_run_id: Optional[str] = None,
    run_full_workflow: bool = False,
) -> dict[str, object]:
    """Synthesize Bid Intelligence, Technical Compliance, and Schedule Risk outputs into a ranked procurement decision report."""
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        if run_full_workflow:
            wf = run_complete_procurement_workflow(
                settings=settings,
                project_id=project_id,
                request=CompleteWorkflowRequest(daily_delay_cost_usd=daily_delay_cost_usd),
                actor="fastmcp:generate_procurement_recommendation",
                actor_type="mcp_client",
            )
            return wf.model_dump(mode="json")

        decision = run_decision_engine(
            settings=settings,
            project_id=project_id,
            bid_run_id=bid_run_id,
            tech_run_id=tech_run_id,
            schedule_run_id=schedule_run_id,
            daily_delay_cost_usd=daily_delay_cost_usd,
            persist=True,
        )
        append_audit_log(
            settings,
            AuditLogEntry(
                log_id=f"aud_{uuid.uuid4().hex[:12]}",
                project_id=decision.project_id,
                actor="fastmcp:generate_procurement_recommendation",
                actor_type="mcp_client",
                action="MCP_DECISION_GENERATED",
                status=decision.recommendation_status,
                details={
                    "run_id": decision.run_id,
                    "recommended_vendor_id": decision.recommended_vendor_id,
                    "package_integrity_status": decision.package_integrity_status,
                },
                created_at=datetime.now(timezone.utc),
            ),
        )
        return decision.model_dump(mode="json")
    except SecurityValidationError as exc:
        return _mcp_error("DECISION_GENERATION_FAILED", str(exc), exc.status_code)


@mcp.tool
def retrieve_source_evidence(
    document_id: str,
    page_number: Optional[int] = None,
    query_text: Optional[str] = None,
    quoted_text: Optional[str] = None,
    x0: Optional[float] = None,
    y0: Optional[float] = None,
    x1: Optional[float] = None,
    y1: Optional[float] = None,
    expected_numeric_or_key: Optional[str] = None,
) -> dict[str, object]:
    """Retrieve and deterministically verify source citations, page snippets, tables, and bounding boxes from an uploaded document."""
    settings = get_settings()
    init_database(settings.resolved_sqlite_path)
    try:
        doc_record = get_document_record(settings, document_id)
        extracted = load_extracted_document(settings, document_id)
    except SecurityValidationError as exc:
        return _mcp_error("INVALID_DOCUMENT_ID", str(exc), exc.status_code)

    if not doc_record or not extracted:
        return _mcp_error(
            "DOCUMENT_NOT_FOUND",
            f"No extracted artifact found for document_id '{document_id}'.",
            404,
        )

    if quoted_text:
        target_page = page_number or 1
        bbox = None
        if None not in (x0, y0, x1, y1):
            try:
                bbox = BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)
            except Exception as exc:
                return _mcp_error("INVALID_BBOX", f"Invalid bounding box coordinates: {exc}", 400)

        cit = EvidenceCitation(
            citation_id=f"mcp_ev_{document_id}_p{target_page}",
            document_id=document_id,
            document_name=extracted.filename,
            page_number=target_page,
            bbox=bbox,
            quoted_text=quoted_text,
        )
        verification = verify_citation(
            extracted,
            EvidenceVerificationRequest(
                document_id=document_id,
                citation=cit,
                expected_numeric_or_key=expected_numeric_or_key,
            ),
        )
        matched_citations = (
            locate_citations_in_document(extracted, quoted_text, extracted.filename)
            if not verification.verified
            else [
                cit.model_copy(
                    update={
                        "bbox": verification.matched_bbox or cit.bbox,
                        "verified": verification.verified,
                        "verification_score": verification.verification_score,
                    }
                )
            ]
        )
        return {
            "document": doc_record.model_dump(mode="json"),
            "verification": verification.model_dump(mode="json"),
            "citations": [c.model_dump(mode="json") for c in matched_citations],
        }

    if query_text:
        located = locate_citations_in_document(extracted, query_text, extracted.filename)
        if page_number is not None:
            located = [c for c in located if c.page_number == page_number]
        return {
            "document": doc_record.model_dump(mode="json"),
            "query_text": normalize_text(query_text),
            "match_count": len(located),
            "citations": [c.model_dump(mode="json") for c in located[:20]],
        }

    # Return structured page or spreadsheet overview if no specific query was provided
    if page_number is not None:
        if page_number < 1 or (extracted.pages and page_number > len(extracted.pages)):
            return _mcp_error(
                "PAGE_OUT_OF_RANGE",
                f"Page {page_number} is out of range for '{extracted.filename}' (pages={extracted.page_count}).",
                400,
            )
        if extracted.pages:
            pg = extracted.pages[page_number - 1]
            return {
                "document": doc_record.model_dump(mode="json"),
                "page_number": pg.page_number,
                "text_excerpt": normalize_text(pg.full_text)[:3000],
                "span_count": pg.span_count,
                "table_count": pg.table_count,
                "tables": [
                    {
                        "table_index": t.table_index,
                        "headers": t.headers,
                        "rows": t.rows[:25],
                        "bbox": t.bbox.model_dump(mode="json") if t.bbox else None,
                    }
                    for t in pg.tables
                ],
            }

    return {
        "document": doc_record.model_dump(mode="json"),
        "page_count": extracted.page_count,
        "searchable_pages": extracted.searchable_pages,
        "spreadsheet_sheets": [
            {
                "sheet_name": s.sheet_name,
                "headers": s.headers,
                "row_count": s.row_count,
                "rows_preview": s.rows_preview[:15],
            }
            for s in extracted.spreadsheet_sheets
        ],
    }


# Backwards-compatible Phase 1-4 tool aliases (delegating directly to shared implementations)
@mcp.tool
def verify_document_citation(
    document_id: str,
    page_number: int,
    quoted_text: str,
    x0: Optional[float] = None,
    y0: Optional[float] = None,
    x1: Optional[float] = None,
    y1: Optional[float] = None,
    expected_numeric_or_key: Optional[str] = None,
) -> dict[str, object]:
    """Deterministically verify a quoted citation and optional bbox against an extracted PDF."""
    settings = get_settings()
    extracted = load_extracted_document(settings, document_id)
    if not extracted:
        return {
            "verified": False,
            "outcome": "DOCUMENT_NOT_FOUND",
            "reason": f"No extracted artifact found for document_id '{document_id}'.",
        }
    bbox = None
    if None not in (x0, y0, x1, y1):
        bbox = BoundingBox(x0=x0, y0=y0, x1=x1, y1=y1)
    citation = EvidenceCitation(
        citation_id=f"mcp_chk_{document_id}_p{page_number}",
        document_id=document_id,
        document_name=extracted.filename,
        page_number=page_number,
        bbox=bbox,
        quoted_text=quoted_text,
    )
    return verify_citation(
        extracted,
        EvidenceVerificationRequest(
            document_id=document_id,
            citation=citation,
            expected_numeric_or_key=expected_numeric_or_key,
        ),
    ).model_dump(mode="json")


@mcp.tool
def run_bid_intelligence_analysis(
    project_id: str,
    rfq_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    """Alias for analyze_vendor_bids: run the Bid Intelligence Agent for a project."""
    return _execute_bid_analysis(
        project_id=project_id,
        rfq_document_id=rfq_document_id,
        quotation_document_ids=quotation_document_ids,
    )


@mcp.tool
def run_technical_compliance_analysis(
    project_id: str,
    rfq_document_id: Optional[str] = None,
    submittal_document_ids: Optional[list[str]] = None,
) -> dict[str, object]:
    """Alias for audit_technical_compliance: run the Technical Compliance Agent."""
    return _execute_technical_audit(
        project_id=project_id,
        rfq_document_id=rfq_document_id,
        submittal_document_ids=submittal_document_ids,
    )


@mcp.tool
def run_schedule_risk_analysis(
    project_id: str,
    schedule_document_id: Optional[str] = None,
    daily_delay_cost_usd: Optional[float] = None,
    what_if_delay_days: int = 0,
    what_if_vendor_id: Optional[str] = None,
) -> dict[str, object]:
    """Alias for analyze_schedule_risk: run deterministic NetworkX CPM Schedule Risk Intelligence."""
    return _execute_schedule_analysis(
        project_id=project_id,
        schedule_document_id=schedule_document_id,
        daily_delay_cost_usd=daily_delay_cost_usd,
        what_if_delay_days=what_if_delay_days,
        what_if_vendor_id=what_if_vendor_id,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AmberGuard AI FastMCP server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="MCP transport mode",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    if args.transport == "streamable-http":
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run(transport="stdio")
