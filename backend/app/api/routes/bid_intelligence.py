"""FastAPI routes for Phase 2 Bid Intelligence Agent execution and retrieval."""

import hashlib
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.agents.bid_intelligence import run_bid_intelligence_agent
from app.api.deps import get_app_settings, require_public_demo_project_scope
from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.bid_intelligence import BidAnalysisRunRequest, BidIntelligenceReport
from app.schemas.common import DocumentType
from app.schemas.project import DocumentListResponse
from app.services.storage import (
    get_bid_analysis_run,
    get_latest_bid_analysis_run,
    ingest_uploaded_document,
    list_documents,
)

router = APIRouter(prefix="/api/v1", tags=["bid-intelligence"])


@router.post(
    "/projects/{project_id}/bid-intelligence/analyze",
    response_model=BidIntelligenceReport,
)
def analyze_project_bids(
    project_id: str,
    payload: Optional[BidAnalysisRunRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> BidIntelligenceReport:
    """Run the Bid Intelligence Agent across uploaded RFQ and vendor quotations."""
    req = payload or BidAnalysisRunRequest()
    try:
        return run_bid_intelligence_agent(
            settings=settings,
            project_id=project_id,
            rfq_document_id=req.rfq_document_id,
            quotation_document_ids=req.quotation_document_ids,
            use_llm_if_configured=req.use_llm_if_configured,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/bid-intelligence/latest",
    response_model=BidIntelligenceReport,
)
def get_latest_bid_analysis(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> BidIntelligenceReport:
    """Return the latest persisted Bid Intelligence analysis report for a project."""
    try:
        report = get_latest_bid_analysis_run(settings, project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"No Bid Intelligence analysis run found for project '{project_id}'.",
        )
    return report


@router.get(
    "/projects/{project_id}/bid-intelligence/runs/{run_id}",
    response_model=BidIntelligenceReport,
)
def get_bid_analysis_by_id(
    project_id: str,
    run_id: str,
    settings: Settings = Depends(get_app_settings),
) -> BidIntelligenceReport:
    """Retrieve a specific persisted Bid Intelligence run."""
    try:
        report = get_bid_analysis_run(settings, project_id, run_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(status_code=404, detail="Bid analysis run not found.")
    return report


@router.post(
    "/projects/{project_id}/load-sample-switchgear",
    response_model=DocumentListResponse,
)
def load_sample_switchgear_package(
    project_id: str,
    include_technical: bool = Query(default=False),
    include_schedule: bool = Query(default=False),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> DocumentListResponse:
    """Ingest the synthetic switchgear RFQ + vendor PDFs through real document extraction."""
    try:
        safe_project_id = validate_safe_identifier(project_id, "project_id")
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    pkg_dir = settings.resolved_data_dir / "synthetic" / "dc_switchgear_pkg"
    if not pkg_dir.exists():
        raise HTTPException(
            status_code=404,
            detail="Synthetic switchgear dataset directory not found.",
        )

    existing_docs = list_documents(settings, project_id=safe_project_id)
    existing_hashes = {d.sha256 for d in existing_docs}

    sample_specs: list[tuple[DocumentType, str, object]] = []
    for rfq_file in sorted((pkg_dir / "rfq").glob("*.pdf")):
        sample_specs.append((DocumentType.RFQ, rfq_file.name, rfq_file))
    for quote_file in sorted((pkg_dir / "vendors").glob("*/quotation.pdf")):
        upload_name = f"{quote_file.parent.name}_{quote_file.name}"
        sample_specs.append((DocumentType.VENDOR_QUOTATION, upload_name, quote_file))
    if include_technical:
        for tech_file in sorted((pkg_dir / "vendors").glob("*/technical_submittal.pdf")):
            upload_name = f"{tech_file.parent.name}_{tech_file.name}"
            sample_specs.append((DocumentType.TECHNICAL_SUBMITTAL, upload_name, tech_file))
    if include_schedule:
        for sched_file in sorted((pkg_dir / "schedule").glob("*.xlsx")):
            sample_specs.append((DocumentType.PROJECT_SCHEDULE, sched_file.name, sched_file))

    for doc_type, upload_name, path_obj in sample_specs:
        if not path_obj.is_file():
            continue
        raw_bytes = path_obj.read_bytes()
        sha = hashlib.sha256(raw_bytes).hexdigest()
        if sha in existing_hashes:
            continue
        mime = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if path_obj.suffix.lower() == ".xlsx"
            else "application/pdf"
        )
        ingest_uploaded_document(
            settings=settings,
            project_id=safe_project_id,
            document_type=doc_type,
            raw_filename=upload_name,
            content=raw_bytes,
            mime_type=mime,
            vendor_id=None,
        )
        existing_hashes.add(sha)

    docs = list_documents(settings, project_id=safe_project_id)
    return DocumentListResponse(project_id=safe_project_id, count=len(docs), documents=docs)
