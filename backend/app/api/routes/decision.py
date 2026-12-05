"""FastAPI routes for Phase 5 Unified Decision Engine, Multi-Agent Workflow,
Human Review & Audit Trail, and MCP tool discovery.
"""

from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query

from app.agents.decision_engine import run_decision_engine
from app.agents.workflow import run_complete_procurement_workflow
from app.api.deps import (
    get_app_settings,
    require_public_demo_project_scope,
    require_public_demo_write_access,
)
from app.core.config import REPO_ROOT, Settings
from app.core.security import SecurityValidationError
from app.mcp.server import mcp
from app.schemas.decision import (
    AuditLogEntry,
    CompleteWorkflowRequest,
    HumanReviewDecisionRecord,
    HumanReviewSubmissionRequest,
    ProcurementDecisionReport,
    ProcurementDecisionRequest,
    WorkflowExecutionReport,
)
from app.services.human_review import submit_human_review_decision
from app.services.storage import (
    get_latest_bid_analysis_run,
    get_latest_decision_run,
    get_latest_schedule_risk_run,
    get_latest_technical_compliance_run,
    get_latest_workflow_run,
    get_workflow_run,
    list_audit_logs,
    list_human_review_decisions,
)

router = APIRouter(prefix="/api/v1", tags=["decision-engine-and-workflow"])


@router.post(
    "/projects/{project_id}/workflow/run",
    response_model=WorkflowExecutionReport,
)
def run_project_complete_workflow(
    project_id: str,
    payload: Optional[CompleteWorkflowRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> WorkflowExecutionReport:
    """Execute Document Check -> Bid -> Compliance -> Schedule -> Decision -> Review."""
    try:
        return run_complete_procurement_workflow(
            settings=settings,
            project_id=project_id,
            request=payload,
            actor="api:workflow_orchestrator",
            actor_type="orchestrator",
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/workflow/latest",
    response_model=WorkflowExecutionReport,
)
def get_project_latest_workflow(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> WorkflowExecutionReport:
    """Fetch latest multi-agent workflow report with live staleness check."""
    try:
        wf = get_latest_workflow_run(settings, project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not wf:
        raise HTTPException(
            status_code=404,
            detail=f"No complete workflow run found for project '{project_id}'.",
        )
    fresh_decision = run_decision_engine(
        settings=settings,
        project_id=project_id,
        bid_run_id=wf.bid_report.run_id if wf.bid_report else None,
        tech_run_id=wf.technical_report.run_id if wf.technical_report else None,
        schedule_run_id=wf.schedule_report.run_id if wf.schedule_report else None,
        daily_delay_cost_usd=wf.daily_delay_cost_usd,
        persist=False,
    )
    return wf.model_copy(
        update={
            "decision_report": fresh_decision,
            "audit_logs": list_audit_logs(settings, project_id, limit=100),
        }
    )


@router.get(
    "/projects/{project_id}/workflow/runs/{workflow_id}",
    response_model=WorkflowExecutionReport,
)
def get_project_workflow_by_id(
    project_id: str,
    workflow_id: str,
    settings: Settings = Depends(get_app_settings),
) -> WorkflowExecutionReport:
    """Retrieve a specific persisted workflow run by ID."""
    try:
        wf = get_workflow_run(settings, project_id, workflow_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow run not found.")
    return wf


@router.post(
    "/projects/{project_id}/decision/evaluate",
    response_model=ProcurementDecisionReport,
)
def evaluate_procurement_decision(
    project_id: str,
    payload: Optional[ProcurementDecisionRequest] = Body(default=None),
    settings: Settings = Depends(require_public_demo_project_scope),
) -> ProcurementDecisionReport:
    """Run or re-evaluate the Unified Decision Engine on persisted specialist outputs."""
    req = payload or ProcurementDecisionRequest()
    try:
        return run_decision_engine(
            settings=settings,
            project_id=project_id,
            bid_run_id=req.bid_run_id,
            tech_run_id=req.tech_run_id,
            schedule_run_id=req.schedule_run_id,
            daily_delay_cost_usd=req.daily_delay_cost_usd,
            clear_daily_delay_cost=req.clear_daily_delay_cost,
            persist=True,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/decision/latest",
    response_model=ProcurementDecisionReport,
)
def get_latest_decision(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> ProcurementDecisionReport:
    """Return latest Decision Engine report evaluated live for document/review staleness."""
    try:
        latest_saved = get_latest_decision_run(settings, project_id)
        bid_rep = get_latest_bid_analysis_run(settings, project_id)
        tech_rep = get_latest_technical_compliance_run(settings, project_id)
        sched_rep = get_latest_schedule_risk_run(settings, project_id)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    if not latest_saved and not (bid_rep or tech_rep or sched_rep):
        raise HTTPException(
            status_code=404,
            detail=f"No specialist runs or decision report found for project '{project_id}'.",
        )

    return run_decision_engine(
        settings=settings,
        project_id=project_id,
        daily_delay_cost_usd=(
            latest_saved.daily_delay_cost_usd
            if latest_saved and latest_saved.daily_delay_cost_usd is not None
            else (sched_rep.daily_delay_cost_usd if sched_rep else None)
        ),
        persist=False,
    )


@router.get(
    "/projects/{project_id}/reviews",
    response_model=list[HumanReviewDecisionRecord],
)
def get_project_reviews(
    project_id: str,
    settings: Settings = Depends(get_app_settings),
) -> list[HumanReviewDecisionRecord]:
    """List persisted human review decisions and policy block logs for a project."""
    try:
        return list_human_review_decisions(settings, project_id, applied_only=False)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post("/projects/{project_id}/reviews")
def post_project_review(
    project_id: str,
    payload: HumanReviewSubmissionRequest,
    settings: Settings = Depends(require_public_demo_write_access),
) -> dict[str, object]:
    """Submit a verified human review clarification, hold, or rejection (mandatory gates locked)."""
    try:
        review_rec, wf_rec = submit_human_review_decision(
            settings=settings,
            project_id=project_id,
            submission=payload,
        )
        return {
            "review": review_rec.model_dump(mode="json"),
            "workflow": wf_rec.model_dump(mode="json") if wf_rec else None,
        }
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/projects/{project_id}/audit-logs",
    response_model=list[AuditLogEntry],
)
def get_project_audit_logs(
    project_id: str,
    limit: int = Query(default=100, ge=1, le=500),
    settings: Settings = Depends(get_app_settings),
) -> list[AuditLogEntry]:
    """Retrieve immutable timestamped audit logs for multi-agent and human review activity."""
    try:
        return list_audit_logs(settings, project_id, limit=limit)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/mcp/tools")
async def list_registered_mcp_tools() -> dict[str, object]:
    """Expose actual registered FastMCP tools and client connection configuration."""
    tools = await mcp.list_tools()
    canonical_names = {
        "analyze_vendor_bids",
        "audit_technical_compliance",
        "analyze_schedule_risk",
        "generate_procurement_recommendation",
        "retrieve_source_evidence",
    }
    return {
        "server_name": mcp.name,
        "transport_modes": ["stdio", "streamable-http"],
        "command": f"{(REPO_ROOT / 'backend' / '.venv' / 'Scripts' / 'python.exe')} -m app.mcp.server",
        "cwd": str(REPO_ROOT / "backend"),
        "tools": [
            {
                "name": t.name,
                "canonical_phase5": t.name in canonical_names,
                "description": (t.description or "").strip(),
                "parameters": t.parameters,
            }
            for t in tools
        ],
    }
