"""Phase 5 End-to-End Multi-Agent Workflow Orchestrator.

Pipeline:
Document Verification -> Bid Intelligence -> Technical Compliance
-> Schedule Risk Intelligence -> Decision Engine -> Human Review Queue.

Handles partial agent failures gracefully, persists timestamped workflow runs,
and writes immutable audit trail entries.
"""

from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Optional
import uuid

from app.agents.bid_intelligence import run_bid_intelligence_agent
from app.agents.decision_engine import run_decision_engine
from app.agents.schedule_risk import run_schedule_risk_agent
from app.agents.technical_compliance import run_technical_compliance_agent
from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.common import DocumentType
from app.schemas.decision import (
    AuditLogEntry,
    CompleteWorkflowRequest,
    ProcurementDecisionReport,
    WorkflowExecutionReport,
    WorkflowStepRecord,
)
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import TechnicalComplianceReport
from app.services.storage import (
    append_audit_log,
    compute_project_package_fingerprint,
    list_audit_logs,
    list_documents,
    save_workflow_run,
)


def _record_audit(
    *,
    settings: Settings,
    project_id: str,
    workflow_id: Optional[str],
    actor: str,
    actor_type: str,
    action: str,
    status: str,
    details: dict,
) -> AuditLogEntry:
    entry = AuditLogEntry(
        log_id=f"aud_{uuid.uuid4().hex[:12]}",
        project_id=project_id,
        workflow_id=workflow_id,
        actor=actor,
        actor_type=actor_type,  # type: ignore[arg-type]
        action=action,
        status=status,
        details=details,
        created_at=datetime.now(timezone.utc),
    )
    append_audit_log(settings, entry)
    return entry


def run_complete_procurement_workflow(
    *,
    settings: Settings,
    project_id: str,
    request: Optional[CompleteWorkflowRequest] = None,
    actor: str = "workflow_orchestrator",
    actor_type: str = "orchestrator",
) -> WorkflowExecutionReport:
    """Execute the full multi-agent pipeline with fault isolation and audit persistence."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    req = request or CompleteWorkflowRequest()

    workflow_id = f"wf_{uuid.uuid4().hex[:12]}"
    wf_started = datetime.now(timezone.utc)
    fingerprint = compute_project_package_fingerprint(settings, safe_project_id)

    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor=actor,
        actor_type=actor_type,
        action="WORKFLOW_STARTED",
        status="started",
        details={
            "package_fingerprint": fingerprint,
            "daily_delay_cost_usd": req.daily_delay_cost_usd,
            "what_if_delay_days": req.what_if_delay_days,
        },
    )

    steps: list[WorkflowStepRecord] = []
    failed_agents: dict[str, str] = {}

    # 1. Document & Extraction Verification
    s1_t0 = time.monotonic()
    s1_start = datetime.now(timezone.utc)
    active_docs = list_documents(settings, project_id=safe_project_id, active_only=True)
    if not active_docs:
        raise SecurityValidationError(
            f"Cannot run procurement workflow for project '{safe_project_id}': no uploaded documents found.",
            status_code=400,
        )

    doc_warnings = [
        f"{d.sanitized_filename}: {'; '.join(d.security_warnings)}"
        for d in active_docs
        if d.security_warnings
    ]
    by_type = {
        dt: sum(1 for d in active_docs if d.document_type == dt)
        for dt in (
            DocumentType.RFQ,
            DocumentType.VENDOR_QUOTATION,
            DocumentType.TECHNICAL_SUBMITTAL,
            DocumentType.PROJECT_SCHEDULE,
        )
    }
    s1_summary = (
        f"Verified {len(active_docs)} active document(s): "
        f"{by_type[DocumentType.RFQ]} RFQ, "
        f"{by_type[DocumentType.VENDOR_QUOTATION]} quotation(s), "
        f"{by_type[DocumentType.TECHNICAL_SUBMITTAL]} submittal(s), "
        f"{by_type[DocumentType.PROJECT_SCHEDULE]} schedule(s)."
    )
    if doc_warnings:
        s1_summary += f" Extraction notices: {len(doc_warnings)}."

    s1_step = WorkflowStepRecord(
        step_name="document_verification",
        status="completed",
        duration_ms=int((time.monotonic() - s1_t0) * 1000),
        summary=s1_summary,
        started_at=s1_start,
        completed_at=datetime.now(timezone.utc),
    )
    steps.append(s1_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="document_pipeline",
        actor_type="agent",
        action="DOCUMENT_VERIFICATION",
        status=s1_step.status,
        details={"active_doc_count": len(active_docs), "counts_by_type": {k.value: v for k, v in by_type.items()}},
    )

    # 2. Bid Intelligence Agent
    bid_report: Optional[BidIntelligenceReport] = None
    s2_t0 = time.monotonic()
    s2_start = datetime.now(timezone.utc)
    try:
        bid_report = run_bid_intelligence_agent(
            settings=settings,
            project_id=safe_project_id,
            rfq_document_id=req.rfq_document_id,
            use_llm_if_configured=req.use_llm_if_configured,
        )
        s2_step = WorkflowStepRecord(
            step_name="bid_intelligence",
            status=bid_report.agent_result.status,
            run_id=bid_report.run_id,
            duration_ms=int((time.monotonic() - s2_t0) * 1000),
            summary=bid_report.agent_result.summary,
            started_at=s2_start,
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        err_msg = str(exc)
        failed_agents["bid_intelligence"] = err_msg
        s2_step = WorkflowStepRecord(
            step_name="bid_intelligence",
            status="failed",
            duration_ms=int((time.monotonic() - s2_t0) * 1000),
            summary=f"Bid Intelligence failed: {err_msg}",
            error_detail=err_msg,
            started_at=s2_start,
            completed_at=datetime.now(timezone.utc),
        )
    steps.append(s2_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="bid_intelligence",
        actor_type="agent",
        action="BID_INTELLIGENCE_RUN",
        status=s2_step.status,
        details={"run_id": s2_step.run_id, "error": s2_step.error_detail},
    )

    # 3. Technical Compliance Agent
    tech_report: Optional[TechnicalComplianceReport] = None
    s3_t0 = time.monotonic()
    s3_start = datetime.now(timezone.utc)
    try:
        tech_report = run_technical_compliance_agent(
            settings=settings,
            project_id=safe_project_id,
            rfq_document_id=req.rfq_document_id,
            use_llm_if_configured=req.use_llm_if_configured,
        )
        s3_step = WorkflowStepRecord(
            step_name="technical_compliance",
            status=tech_report.agent_result.status,
            run_id=tech_report.run_id,
            duration_ms=int((time.monotonic() - s3_t0) * 1000),
            summary=tech_report.agent_result.summary,
            started_at=s3_start,
            completed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        err_msg = str(exc)
        failed_agents["technical_compliance"] = err_msg
        s3_step = WorkflowStepRecord(
            step_name="technical_compliance",
            status="failed",
            duration_ms=int((time.monotonic() - s3_t0) * 1000),
            summary=f"Technical Compliance failed: {err_msg}",
            error_detail=err_msg,
            started_at=s3_start,
            completed_at=datetime.now(timezone.utc),
        )
    steps.append(s3_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="technical_compliance",
        actor_type="agent",
        action="TECHNICAL_COMPLIANCE_RUN",
        status=s3_step.status,
        details={"run_id": s3_step.run_id, "error": s3_step.error_detail},
    )

    # 4. Schedule Risk Intelligence Agent
    schedule_report: Optional[ScheduleRiskReport] = None
    s4_t0 = time.monotonic()
    s4_start = datetime.now(timezone.utc)
    try:
        schedule_report = run_schedule_risk_agent(
            settings=settings,
            project_id=safe_project_id,
            schedule_document_id=req.schedule_document_id,
            daily_delay_cost_usd=req.daily_delay_cost_usd,
            target_completion_day_override=req.target_completion_day_override,
            what_if_delay_days=req.what_if_delay_days,
            what_if_vendor_id=req.what_if_vendor_id,
            persist=True,
        )
        s4_step = WorkflowStepRecord(
            step_name="schedule_risk",
            status=schedule_report.agent_result.status,
            run_id=schedule_report.run_id,
            duration_ms=int((time.monotonic() - s4_t0) * 1000),
            summary=schedule_report.agent_result.summary,
            started_at=s4_start,
            completed_at=datetime.now(timezone.utc),
        )
        if not schedule_report.graph_valid:
            failed_agents["schedule_risk"] = schedule_report.agent_result.summary
    except Exception as exc:
        err_msg = str(exc)
        failed_agents["schedule_risk"] = err_msg
        s4_step = WorkflowStepRecord(
            step_name="schedule_risk",
            status="failed",
            duration_ms=int((time.monotonic() - s4_t0) * 1000),
            summary=f"Schedule Risk failed: {err_msg}",
            error_detail=err_msg,
            started_at=s4_start,
            completed_at=datetime.now(timezone.utc),
        )
    steps.append(s4_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="schedule_risk",
        actor_type="agent",
        action="SCHEDULE_RISK_RUN",
        status=s4_step.status,
        details={"run_id": s4_step.run_id, "error": s4_step.error_detail},
    )

    # 5. Unified Decision Engine
    decision_report: Optional[ProcurementDecisionReport] = None
    s5_t0 = time.monotonic()
    s5_start = datetime.now(timezone.utc)
    decision_report = run_decision_engine(
        settings=settings,
        project_id=safe_project_id,
        bid_run_id=bid_report.run_id if bid_report else None,
        tech_run_id=tech_report.run_id if tech_report else None,
        schedule_run_id=schedule_report.run_id if schedule_report else None,
        daily_delay_cost_usd=req.daily_delay_cost_usd,
        failed_agents=failed_agents,
        persist=True,
    )
    s5_step = WorkflowStepRecord(
        step_name="decision_engine",
        status=decision_report.agent_result.status,
        run_id=decision_report.run_id,
        duration_ms=int((time.monotonic() - s5_t0) * 1000),
        summary=decision_report.recommendation_summary,
        started_at=s5_start,
        completed_at=datetime.now(timezone.utc),
    )
    steps.append(s5_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="decision_engine",
        actor_type="agent",
        action="DECISION_ENGINE_RUN",
        status=decision_report.recommendation_status,
        details={
            "run_id": decision_report.run_id,
            "recommended_vendor_id": decision_report.recommended_vendor_id,
            "package_integrity_status": decision_report.package_integrity_status,
        },
    )

    # 6. Human Review Queue Aggregation
    s6_start = datetime.now(timezone.utc)
    open_items = [q for q in decision_report.human_review_queue if q.review_status == "OPEN"]
    blocked_items = [
        q for q in decision_report.human_review_queue if q.review_status == "BLOCKED_MANDATORY"
    ]
    s6_step = WorkflowStepRecord(
        step_name="human_review_queue",
        status="completed",
        duration_ms=1,
        summary=(
            f"{len(decision_report.human_review_queue)} total queue item(s): "
            f"{len(open_items)} open clarification(s), {len(blocked_items)} mandatory gate lock(s)."
        ),
        started_at=s6_start,
        completed_at=datetime.now(timezone.utc),
    )
    steps.append(s6_step)
    _record_audit(
        settings=settings,
        project_id=safe_project_id,
        workflow_id=workflow_id,
        actor="human_review_queue",
        actor_type="orchestrator",
        action="HUMAN_REVIEW_QUEUE_SYNCED",
        status="completed",
        details={
            "queue_total": len(decision_report.human_review_queue),
            "open_count": len(open_items),
            "mandatory_locked_count": len(blocked_items),
        },
    )

    if len(failed_agents) == 3:
        wf_status = "FAILED"
    elif failed_agents:
        wf_status = "PARTIAL_FAILURE"
    elif decision_report.recommendation_status != "RECOMMENDED_VENDOR_IDENTIFIED" or open_items:
        wf_status = "COMPLETED_WITH_BLOCKERS"
    else:
        wf_status = "COMPLETED"

    wf_updated = datetime.now(timezone.utc)
    logs = list_audit_logs(settings, safe_project_id, limit=100)
    report = WorkflowExecutionReport(
        workflow_id=workflow_id,
        project_id=safe_project_id,
        status=wf_status,  # type: ignore[arg-type]
        package_fingerprint=fingerprint,
        daily_delay_cost_usd=req.daily_delay_cost_usd,
        steps=steps,
        bid_report=bid_report,
        technical_report=tech_report,
        schedule_report=schedule_report,
        decision_report=decision_report,
        audit_logs=logs,
        created_at=wf_started,
        updated_at=wf_updated,
    )
    save_workflow_run(settings, report)
    return report
