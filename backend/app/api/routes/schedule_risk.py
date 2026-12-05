"""FastAPI routes for Phase 4 Schedule Risk Intelligence Agent & what-if simulations."""

import hashlib
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from app.agents.schedule_risk import (
    build_unified_procurement_summary,
    run_schedule_risk_agent,
)
from app.api.deps import get_app_settings, require_public_demo_project_scope
from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.common import DocumentType
from app.schemas.project import DocumentListResponse
from app.schemas.schedule_risk import ScheduleAnalysisRunRequest, ScheduleRiskReport
from app.services.storage import (
    get_latest_bid_analysis_run,
    get_latest_schedule_risk_run,
    get_latest_technical_compliance_run,
    get_schedule_risk_run,
    ingest_uploaded_document,
    list_documents,
)

router = APIRouter(prefix="/api/v1", tags=["schedule-risk"])


@router.post(
    "/projects/{project_id}/schedule-risk/analyze",
    response_model=ScheduleRiskReport,
)
def analyze_project_schedule_risk(
    project_id: str,
    payload: Optional[ScheduleAnalysisRunRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> ScheduleRiskReport:
    """Run deterministic NetworkX CPM & vendor schedule risk analysis and persist the run."""
    req = payload or ScheduleAnalysisRunRequest()
    try:
        return run_schedule_risk_agent(
            settings=settings,
            project_id=project_id,
            schedule_document_id=req.schedule_document_id,
            quotation_document_ids=req.quotation_document_ids,
            daily_delay_cost_usd=req.daily_delay_cost_usd,
            target_completion_day_override=req.target_completion_day_override,
            what_if_delay_days=req.what_if_delay_days,
            what_if_vendor_id=req.what_if_vendor_id,
            persist=True,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/projects/{project_id}/schedule-risk/simulate",
    response_model=ScheduleRiskReport,
)
def simulate_what_if_schedule(
    project_id: str,
    payload: Optional[ScheduleAnalysisRunRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> ScheduleRiskReport:
    """Non-destructive interactive what-if simulation for delivery delays & daily delay cost."""
    req = payload or ScheduleAnalysisRunRequest()
    try:
        return run_schedule_risk_agent(
            settings=settings,
            project_id=project_id,
            schedule_document_id=req.schedule_document_id,
            quotation_document_ids=req.quotation_document_ids,
            daily_delay_cost_usd=req.daily_delay_cost_usd,
            target_completion_day_override=req.target_completion_day_override,
            what_if_delay_days=req.what_if_delay_days,
            what_if_vendor_id=req.what_if_vendor_id,
            persist=False,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/schedule-risk/latest",
    response_model=ScheduleRiskReport,
)
def get_latest_schedule_risk(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> ScheduleRiskReport:
    """Fetch latest persisted Schedule Risk report refreshed with latest Bid/Technical runs."""
    try:
        report = get_latest_schedule_risk_run(settings, project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"No Schedule Risk analysis run found for project '{project_id}'.",
        )

    latest_bid = get_latest_bid_analysis_run(settings, project_id)
    latest_tech = get_latest_technical_compliance_run(settings, project_id)
    bid_id = latest_bid.run_id if latest_bid else None
    tech_id = latest_tech.run_id if latest_tech else None
    if bid_id != report.linked_bid_run_id or tech_id != report.linked_tech_run_id:
        report = report.model_copy(
            update={
                "linked_bid_run_id": bid_id,
                "linked_tech_run_id": tech_id,
                "unified_summary": build_unified_procurement_summary(
                    simulations=report.vendor_simulations,
                    bid_report=latest_bid,
                    tech_report=latest_tech,
                ),
            }
        )
    return report


@router.get(
    "/projects/{project_id}/schedule-risk/runs/{run_id}",
    response_model=ScheduleRiskReport,
)
def get_schedule_risk_by_id(
    project_id: str,
    run_id: str,
    settings: Settings = Depends(get_app_settings),
) -> ScheduleRiskReport:
    """Retrieve a specific persisted Schedule Risk run."""
    try:
        report = get_schedule_risk_run(settings, project_id, run_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(status_code=404, detail="Schedule risk run not found.")
    return report


@router.post(
    "/projects/{project_id}/load-sample-schedule",
    response_model=DocumentListResponse,
)
def load_sample_project_schedule(
    project_id: str,
    settings: Settings = Depends(require_public_demo_project_scope),
) -> DocumentListResponse:
    """Ingest the synthetic master_project_schedule.xlsx file through real ingestion validation."""
    try:
        safe_project_id = validate_safe_identifier(project_id, "project_id")
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    sched_path = (
        settings.resolved_data_dir
        / "synthetic"
        / "dc_switchgear_pkg"
        / "schedule"
        / "master_project_schedule.xlsx"
    )
    if not sched_path.is_file():
        raise HTTPException(status_code=404, detail="Sample project schedule not found.")

    existing_docs = list_documents(settings, project_id=safe_project_id)
    existing_hashes = {d.sha256 for d in existing_docs}
    raw_bytes = sched_path.read_bytes()
    sha = hashlib.sha256(raw_bytes).hexdigest()

    if sha not in existing_hashes:
        ingest_uploaded_document(
            settings=settings,
            project_id=safe_project_id,
            document_type=DocumentType.PROJECT_SCHEDULE,
            raw_filename=sched_path.name,
            content=raw_bytes,
            mime_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            vendor_id=None,
        )

    docs = list_documents(settings, project_id=safe_project_id)
    return DocumentListResponse(project_id=safe_project_id, count=len(docs), documents=docs)
