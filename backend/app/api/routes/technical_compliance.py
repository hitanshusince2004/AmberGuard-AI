"""FastAPI routes for Phase 3 Technical Compliance Agent and Bid+Technical integration."""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from app.agents.decision_engine import run_decision_engine
from app.agents.schedule_risk import build_unified_procurement_summary
from app.agents.technical_compliance import (
    build_integrated_summary,
    run_technical_compliance_agent,
)
from app.api.deps import get_app_settings, require_public_demo_project_scope
from app.core.config import Settings
from app.core.security import SecurityValidationError
from app.schemas.technical_compliance import (
    TechnicalAnalysisRunRequest,
    TechnicalComplianceReport,
)
from app.services.storage import (
    get_latest_bid_analysis_run,
    get_latest_decision_run,
    get_latest_schedule_risk_run,
    get_latest_technical_compliance_run,
    get_latest_workflow_run,
    get_technical_compliance_run,
    list_audit_logs,
    list_human_review_decisions,
)

router = APIRouter(prefix="/api/v1", tags=["technical-compliance"])


@router.post(
    "/projects/{project_id}/technical-compliance/analyze",
    response_model=TechnicalComplianceReport,
)
def analyze_technical_compliance(
    project_id: str,
    payload: Optional[TechnicalAnalysisRunRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> TechnicalComplianceReport:
    """Run the Technical Compliance Agent against uploaded RFQ & vendor technical submittals."""
    req = payload or TechnicalAnalysisRunRequest()
    try:
        return run_technical_compliance_agent(
            settings=settings,
            project_id=project_id,
            rfq_document_id=req.rfq_document_id,
            submittal_document_ids=req.submittal_document_ids,
            use_llm_if_configured=req.use_llm_if_configured,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/technical-compliance/latest",
    response_model=TechnicalComplianceReport,
)
def get_latest_technical_compliance(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> TechnicalComplianceReport:
    """Return latest persisted Technical Compliance report refreshed with latest Bid Intelligence."""
    try:
        report = get_latest_technical_compliance_run(settings, project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"No Technical Compliance run found for project '{project_id}'.",
        )
    latest_bid = get_latest_bid_analysis_run(settings, project_id)
    if latest_bid and latest_bid.run_id != report.linked_bid_run_id:
        report = report.model_copy(
            update={
                "linked_bid_run_id": latest_bid.run_id,
                "integrated_summary": build_integrated_summary(
                    tech_vendors=report.vendors, bid_report=latest_bid
                ),
            }
        )
    return report


@router.get(
    "/projects/{project_id}/technical-compliance/runs/{run_id}",
    response_model=TechnicalComplianceReport,
)
def get_technical_compliance_by_id(
    project_id: str,
    run_id: str,
    settings: Settings = Depends(get_app_settings),
) -> TechnicalComplianceReport:
    """Retrieve a specific persisted Technical Compliance run."""
    try:
        report = get_technical_compliance_run(settings, project_id, run_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not report:
        raise HTTPException(status_code=404, detail="Technical compliance run not found.")
    return report


@router.get("/projects/{project_id}/integrated-evaluation")
def get_integrated_bid_technical_evaluation(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> dict[str, object]:
    """Return integrated Bid + Technical + Schedule + Decision view linked by project_id & vendor_id."""
    try:
        bid_report = get_latest_bid_analysis_run(settings, project_id)
        tech_report = get_latest_technical_compliance_run(settings, project_id)
        schedule_report = get_latest_schedule_risk_run(settings, project_id)
        latest_decision = get_latest_decision_run(settings, project_id)
        latest_wf = get_latest_workflow_run(settings, project_id)
        reviews = list_human_review_decisions(settings, project_id, applied_only=False)
        audit_logs = list_audit_logs(settings, project_id, limit=100)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    integrated_rows = (
        build_integrated_summary(tech_vendors=tech_report.vendors, bid_report=bid_report)
        if tech_report
        else []
    )
    unified_rows = (
        build_unified_procurement_summary(
            simulations=schedule_report.vendor_simulations if schedule_report else [],
            bid_report=bid_report,
            tech_report=tech_report,
        )
        if (bid_report or tech_report or schedule_report)
        else []
    )
    decision_report = (
        run_decision_engine(
            settings=settings,
            project_id=project_id,
            daily_delay_cost_usd=(
                latest_decision.daily_delay_cost_usd
                if latest_decision and latest_decision.daily_delay_cost_usd is not None
                else (schedule_report.daily_delay_cost_usd if schedule_report else None)
            ),
            persist=False,
        )
        if (bid_report or tech_report or schedule_report or latest_decision)
        else None
    )
    return {
        "project_id": project_id,
        "bid_report": bid_report.model_dump(mode="json") if bid_report else None,
        "technical_report": tech_report.model_dump(mode="json") if tech_report else None,
        "schedule_report": schedule_report.model_dump(mode="json") if schedule_report else None,
        "decision_report": decision_report.model_dump(mode="json") if decision_report else None,
        "workflow_report": (
            latest_wf.model_copy(
                update={
                    "decision_report": decision_report,
                    "audit_logs": audit_logs,
                }
            ).model_dump(mode="json")
            if latest_wf
            else None
        ),
        "reviews": [r.model_dump(mode="json") for r in reviews],
        "audit_logs": [a.model_dump(mode="json") for a in audit_logs],
        "integrated_summary": [r.model_dump(mode="json") for r in integrated_rows],
        "unified_summary": [r.model_dump(mode="json") for r in unified_rows],
    }
