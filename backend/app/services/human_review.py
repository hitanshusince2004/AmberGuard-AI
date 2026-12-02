"""Phase 5 Human Review & Trustworthiness Service.

Enforces evidence-backed reviewer clarifications, preserves original extracted values,
blocks arbitrary overrides of failed or unverified mandatory technical requirements,
logs immutable audit events, and recalculates affected workflows cleanly.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
import uuid

from app.agents.workflow import run_complete_procurement_workflow
from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.common import ComplianceState, EvidenceCitation
from app.schemas.decision import (
    AuditLogEntry,
    CompleteWorkflowRequest,
    HumanReviewDecisionRecord,
    HumanReviewSubmissionRequest,
    WorkflowExecutionReport,
)
from app.schemas.verification import EvidenceVerificationRequest
from app.services.evidence_verifier import verify_citation
from app.services.storage import (
    append_audit_log,
    get_document_record,
    get_latest_bid_analysis_run,
    get_latest_decision_run,
    get_latest_schedule_risk_run,
    get_latest_technical_compliance_run,
    load_extracted_document,
    save_human_review_decision,
    update_human_review_workflow_link,
)


def _capture_original_value(
    settings: Settings,
    project_id: str,
    submission: HumanReviewSubmissionRequest,
) -> tuple[dict[str, Any], bool, bool]:
    """Capture original extracted fact + inspect mandatory non-overridable technical flags."""
    orig: dict[str, Any] = {}
    is_mandatory_failed = False
    is_mandatory_unverified = False

    if submission.target_type == "BID_COST_ADJUSTMENT":
        bid_rep = get_latest_bid_analysis_run(settings, project_id)
        if bid_rep:
            bv = next((v for v in bid_rep.vendors if v.vendor_id == submission.vendor_id), None)
            if bv:
                hc = next(
                    (h for h in bv.hidden_costs if h.item_id == submission.target_key),
                    None,
                )
                if hc:
                    orig = {
                        "item_id": hc.item_id,
                        "title": hc.title,
                        "cost_classification": hc.cost_classification.value,
                        "estimated_amount": hc.estimated_amount,
                        "currency": hc.currency,
                    }
                else:
                    orig = {
                        "confirmed_base_cost": bv.confirmed_base_cost,
                        "normalized_total": bv.normalized_total_known_and_estimated,
                        "currency": bv.currency,
                    }
    elif submission.target_type == "TECHNICAL_SPEC_VERIFICATION":
        tech_rep = get_latest_technical_compliance_run(settings, project_id)
        if tech_rep:
            tv = next((v for v in tech_rep.vendors if v.vendor_id == submission.vendor_id), None)
            if tv:
                chk = next(
                    (c for c in tv.checks if c.requirement_id == submission.target_key),
                    None,
                )
                if chk:
                    orig = {
                        "requirement_id": chk.requirement_id,
                        "title": chk.title,
                        "is_mandatory": chk.is_mandatory,
                        "expected_raw": chk.expected_raw,
                        "proposed_raw": chk.proposed_raw,
                        "compliance_state": chk.compliance_state.value,
                        "classification": chk.classification.value,
                    }
                    is_mandatory_failed = bool(
                        chk.is_mandatory
                        and chk.compliance_state == ComplianceState.NON_COMPLIANT
                    )
                    is_mandatory_unverified = bool(
                        chk.is_mandatory
                        and chk.compliance_state != ComplianceState.COMPLIANT
                        and not is_mandatory_failed
                    )
    elif submission.target_type == "DELIVERY_COMMITMENT":
        sched_rep = get_latest_schedule_risk_run(settings, project_id)
        if sched_rep:
            sv = next(
                (s for s in sched_rep.vendor_simulations if s.vendor_id == submission.vendor_id),
                None,
            )
            if sv:
                orig = {
                    "quoted_delivery_days": sv.commitment.quoted_delivery_days,
                    "predicted_site_arrival_days": sv.commitment.predicted_site_arrival_days,
                    "quoted_delivery_basis": sv.commitment.quoted_delivery_basis,
                    "delivery_status": sv.commitment.delivery_status.value,
                    "simulation_status": sv.simulation_status,
                }

    return orig, is_mandatory_failed, is_mandatory_unverified


def submit_human_review_decision(
    *,
    settings: Settings,
    project_id: str,
    submission: HumanReviewSubmissionRequest,
) -> tuple[HumanReviewDecisionRecord, Optional[WorkflowExecutionReport]]:
    """Validate, audit, persist, and recalculate workflow for a human review decision."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    safe_vendor_id = validate_safe_identifier(submission.vendor_id, "vendor_id")
    now = datetime.now(timezone.utc)
    review_id = f"rev_{uuid.uuid4().hex[:12]}"

    orig_val, is_mandatory_failed, is_mandatory_unverified = _capture_original_value(
        settings, safe_project_id, submission
    )

    def _log_block(block_reason: str) -> HumanReviewDecisionRecord:
        blocked = HumanReviewDecisionRecord(
            review_id=review_id,
            project_id=safe_project_id,
            vendor_id=safe_vendor_id,
            target_type=submission.target_type,
            target_key=submission.target_key,
            decision_action=submission.decision_action,
            reviewer_name=submission.reviewer_name,
            reviewer_role=submission.reviewer_role,
            original_value_json=orig_val,
            corrected_value_json={
                "corrected_value": submission.corrected_value,
                "corrected_numeric_value": submission.corrected_numeric_value,
            },
            reason=submission.reason,
            supporting_evidence=[],
            status="REJECTED_POLICY_BLOCK",
            policy_block_reason=block_reason,
            created_at=now,
        )
        save_human_review_decision(settings, blocked)
        append_audit_log(
            settings,
            AuditLogEntry(
                log_id=f"aud_{uuid.uuid4().hex[:12]}",
                project_id=safe_project_id,
                actor=submission.reviewer_name,
                actor_type="human_reviewer",
                action="HUMAN_REVIEW_POLICY_BLOCK",
                status="blocked",
                details={
                    "review_id": review_id,
                    "vendor_id": safe_vendor_id,
                    "target_type": submission.target_type,
                    "target_key": submission.target_key,
                    "reason": block_reason,
                },
                created_at=now,
            ),
        )
        raise SecurityValidationError(block_reason, status_code=400)

    # Hard Guard 1: Never allow arbitrary approval overrides
    if submission.decision_action == "APPROVE_OVERRIDE":
        _log_block(
            "Arbitrary approval overrides are forbidden. Submit verified supporting evidence (VERIFY_CORRECTION) or upload a revised vendor document."
        )

    # Hard Guard 2: Never allow human review to clear failed mandatory technical specs
    if is_mandatory_failed and submission.decision_action == "VERIFY_CORRECTION":
        _log_block(
            f"Mandatory technical requirement '{submission.target_key}' FAILED (NON_COMPLIANT) on vendor '{safe_vendor_id}'. "
            "Human review cannot waive failed mandatory requirements; upload a revised compliant technical submittal instead."
        )

    # Verify supporting document quote deterministically if supplied (mandatory for technical clarifications)
    verified_cits: list[EvidenceCitation] = []
    if submission.supporting_document_id and submission.supporting_quote:
        doc_rec = get_document_record(settings, submission.supporting_document_id)
        extracted = load_extracted_document(settings, submission.supporting_document_id)
        if not doc_rec or doc_rec.project_id != safe_project_id or not extracted:
            _log_block(
                f"Supporting document '{submission.supporting_document_id}' not found in project '{safe_project_id}'."
            )
        page_num = submission.supporting_page_number or 1
        candidate_cit = EvidenceCitation(
            citation_id=f"revcit_{uuid.uuid4().hex[:10]}",
            document_id=submission.supporting_document_id,
            document_name=extracted.filename,
            page_number=page_num,
            quoted_text=submission.supporting_quote,
        )
        ver_res = verify_citation(
            extracted,
            EvidenceVerificationRequest(
                document_id=submission.supporting_document_id,
                citation=candidate_cit,
            ),
        )
        if not ver_res.verified:
            _log_block(
                f"Supporting citation could not be verified in '{extracted.filename}' page {page_num}: {ver_res.reason}"
            )
        verified_cits.append(
            candidate_cit.model_copy(
                update={
                    "verified": True,
                    "verification_score": ver_res.verification_score,
                    "bbox": ver_res.matched_bbox,
                }
            )
        )

    if (
        submission.target_type == "TECHNICAL_SPEC_VERIFICATION"
        and submission.decision_action == "VERIFY_CORRECTION"
    ):
        if not submission.corrected_value or not verified_cits:
            _log_block(
                "Technical specification verification requires both a concrete corrected_value and a verified supporting_document_id + supporting_quote."
            )

    if submission.decision_action == "VERIFY_CORRECTION":
        if (
            submission.target_type in {"BID_COST_ADJUSTMENT", "DELIVERY_COMMITMENT"}
            and submission.corrected_numeric_value is None
        ):
            _log_block(
                f"{submission.target_type} correction requires a non-negative corrected_numeric_value."
            )
        status = "APPLIED"
    elif submission.decision_action == "CONFIRM_REJECT":
        status = "RECORDED_REJECTION"
    else:
        status = "RECORDED_HOLD"

    record = HumanReviewDecisionRecord(
        review_id=review_id,
        project_id=safe_project_id,
        vendor_id=safe_vendor_id,
        target_type=submission.target_type,
        target_key=submission.target_key,
        decision_action=submission.decision_action,
        reviewer_name=submission.reviewer_name,
        reviewer_role=submission.reviewer_role,
        original_value_json=orig_val,
        corrected_value_json={
            "corrected_value": submission.corrected_value,
            "corrected_numeric_value": submission.corrected_numeric_value,
            "currency": submission.currency,
        },
        reason=submission.reason,
        supporting_evidence=verified_cits,
        status=status,  # type: ignore[arg-type]
        created_at=now,
    )
    save_human_review_decision(settings, record)
    append_audit_log(
        settings,
        AuditLogEntry(
            log_id=f"aud_{uuid.uuid4().hex[:12]}",
            project_id=safe_project_id,
            actor=f"{submission.reviewer_name} ({submission.reviewer_role})",
            actor_type="human_reviewer",
            action=f"HUMAN_REVIEW_{submission.decision_action}",
            status=status,
            details={
                "review_id": review_id,
                "vendor_id": safe_vendor_id,
                "target_type": submission.target_type,
                "target_key": submission.target_key,
                "original_value": orig_val,
                "corrected_value": record.corrected_value_json,
                "mandatory_unverified_at_time": is_mandatory_unverified,
            },
            created_at=now,
        ),
    )

    workflow_report: Optional[WorkflowExecutionReport] = None
    if submission.recalculate and status in {"APPLIED", "RECORDED_REJECTION"}:
        sched_rep = get_latest_schedule_risk_run(settings, safe_project_id)
        dec_rep = get_latest_decision_run(settings, safe_project_id)
        if dec_rep is not None and (
            sched_rep is None or dec_rep.generated_at >= sched_rep.generated_at
        ):
            prev_daily_cost = dec_rep.daily_delay_cost_usd
        else:
            prev_daily_cost = sched_rep.daily_delay_cost_usd if sched_rep else None
        workflow_report = run_complete_procurement_workflow(
            settings=settings,
            project_id=safe_project_id,
            request=CompleteWorkflowRequest(daily_delay_cost_usd=prev_daily_cost),
            actor=f"reviewer:{submission.reviewer_name}",
            actor_type="human_reviewer",
        )
        update_human_review_workflow_link(settings, review_id, workflow_report.workflow_id)
        record = record.model_copy(
            update={"recalculated_workflow_id": workflow_report.workflow_id}
        )

    return record, workflow_report
