"""Phase 5 Pydantic schemas: Unified Decision Engine, Multi-Agent Workflow, Audit & Human Review."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.agent import AgentName, AgentResult
from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.common import (
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import TechnicalComplianceReport


class AgentRunIntegrityRef(BaseModel):
    """Links an agent analysis run to the exact document versions it evaluated."""

    agent_name: AgentName
    run_id: Optional[str] = None
    status: Literal["completed", "insufficient_evidence", "blocked", "missing", "failed"]
    generated_at: Optional[datetime] = None
    referenced_document_ids: list[str] = Field(default_factory=list)
    referenced_document_versions: dict[str, int] = Field(default_factory=dict)
    is_stale: bool = False
    stale_reasons: list[str] = Field(default_factory=list)
    error_message: Optional[str] = None


class DecisionVendorCostBreakdown(BaseModel):
    """Transparent financial and schedule exposure breakdown avoiding double-counting."""

    quoted_headline_total: Optional[float] = Field(default=None, ge=0.0)
    confirmed_base_cost: Optional[float] = Field(default=None, ge=0.0)
    estimated_commercial_adjustments: float = Field(default=0.0, ge=0.0)
    normalized_landed_cost: Optional[float] = Field(default=None, ge=0.0)
    optional_adders_excluded: float = Field(default=0.0, ge=0.0)
    unknown_commercial_cost_count: int = Field(default=0, ge=0)
    commercial_cost_status: InformationStatus = InformationStatus.MISSING
    baseline_delay_days: Optional[int] = Field(default=None, ge=0)
    target_overrun_days: Optional[int] = Field(default=None, ge=0)
    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    schedule_exposure_vs_baseline_usd: Optional[float] = Field(default=None, ge=0.0)
    schedule_exposure_vs_target_usd: Optional[float] = Field(default=None, ge=0.0)
    schedule_exposure_status: Literal[
        "CONFIRMED_ZERO_OVERRUN",
        "ESTIMATED_FROM_USER_RATE",
        "UNKNOWN_DAILY_DELAY_COST",
        "UNKNOWN_DELIVERY_COMMITMENT",
        "NOT_EVALUATED",
    ] = "NOT_EVALUATED"
    total_estimated_procurement_exposure_usd: Optional[float] = Field(
        default=None, ge=0.0
    )
    exposure_completeness_status: Literal[
        "CONFIRMED", "ESTIMATED", "PARTIAL_UNKNOWN_COSTS", "MISSING"
    ] = "MISSING"
    has_unquantified_risks: bool = False
    double_counting_guards: list[str] = Field(default_factory=list)


class DecisionVendorEvaluation(BaseModel):
    """Per-vendor synthesis from Commercial, Technical, and Schedule Risk agents."""

    vendor_id: str
    vendor_name: str
    currency: str = Field(default="USD", min_length=3, max_length=8)
    rank: Optional[int] = Field(default=None, ge=1)
    eligible: bool = False
    decision_status: Literal[
        "RECOMMENDED",
        "ELIGIBLE_ALTERNATIVE",
        "CONDITIONAL_REVIEW",
        "HOLD_MISSING_INFO",
        "DISQUALIFIED",
    ]
    disqualified_for_mandatory_non_compliance: bool = False
    price_override_blocked: bool = False
    mandatory_passed: int = Field(default=0, ge=0)
    mandatory_failed: int = Field(default=0, ge=0)
    mandatory_unverified: int = Field(default=0, ge=0)
    technical_eligibility_status: str = "NOT_EVALUATED"
    schedule_simulation_status: str = "NOT_EVALUATED"
    quoted_delivery_days: Optional[int] = None
    predicted_site_arrival_days: Optional[int] = None
    revised_project_duration_days: Optional[int] = None
    schedule_margin_days: Optional[int] = None
    cost_breakdown: DecisionVendorCostBreakdown
    applied_review_ids: list[str] = Field(default_factory=list)
    decision_reasons: list[str] = Field(default_factory=list)
    rejection_reasons: list[str] = Field(default_factory=list)
    calculation_breakdown: list[str] = Field(default_factory=list)
    human_review_flags: list[str] = Field(default_factory=list)
    confidence: ConfidenceScore
    citations: list[EvidenceCitation] = Field(default_factory=list)

    @model_validator(mode="after")
    def enforce_mandatory_gate(self) -> "DecisionVendorEvaluation":
        if self.mandatory_failed > 0:
            if not self.disqualified_for_mandatory_non_compliance:
                raise ValueError(
                    "Vendors with mandatory_failed > 0 must have disqualified_for_mandatory_non_compliance=True."
                )
            if self.eligible:
                raise ValueError("Vendors with mandatory_failed > 0 cannot be eligible.")
            if self.decision_status in {"RECOMMENDED", "ELIGIBLE_ALTERNATIVE"}:
                raise ValueError(
                    "Vendors with mandatory_failed > 0 cannot be recommended regardless of price."
                )
        if self.mandatory_unverified > 0 and self.decision_status == "RECOMMENDED":
            raise ValueError(
                "Vendors with unverified mandatory requirements cannot receive RECOMMENDED status."
            )
        return self


class HumanReviewQueueItem(BaseModel):
    """Actionable review item aggregated across all specialist agents."""

    queue_item_id: str
    source_agent: Literal[
        "bid_intelligence", "technical_compliance", "schedule_risk", "decision_engine"
    ]
    target_type: Literal[
        "BID_COST_ADJUSTMENT",
        "DELIVERY_COMMITMENT",
        "TECHNICAL_SPEC_VERIFICATION",
        "GENERAL_RISK_REVIEW",
    ]
    target_key: str
    vendor_id: str
    vendor_name: str
    severity: RiskSeverity
    title: str
    reason: str
    recommended_action: str
    original_extracted_value: Optional[str] = None
    mandatory_non_overridable: bool = False
    review_status: Literal[
        "OPEN", "RESOLVED_VERIFIED", "REJECTED_BY_REVIEWER", "BLOCKED_MANDATORY"
    ] = "OPEN"
    latest_review_id: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class HumanReviewSubmissionRequest(BaseModel):
    """Input payload allowing authorized reviewers to submit verified clarifications."""

    vendor_id: str = Field(min_length=1, max_length=64)
    target_type: Literal[
        "BID_COST_ADJUSTMENT",
        "DELIVERY_COMMITMENT",
        "TECHNICAL_SPEC_VERIFICATION",
        "GENERAL_RISK_REVIEW",
    ]
    target_key: str = Field(min_length=1, max_length=128)
    decision_action: Literal[
        "VERIFY_CORRECTION",
        "CONFIRM_HOLD",
        "CONFIRM_REJECT",
        "APPROVE_OVERRIDE",
    ]
    reviewer_name: str = Field(min_length=2, max_length=100)
    reviewer_role: str = Field(default="Procurement Engineer", min_length=2, max_length=100)
    corrected_value: Optional[str] = None
    corrected_numeric_value: Optional[float] = Field(default=None, ge=0.0)
    currency: Optional[str] = Field(default="USD", min_length=3, max_length=8)
    reason: str = Field(min_length=5, max_length=1000)
    supporting_document_id: Optional[str] = None
    supporting_page_number: Optional[int] = Field(default=None, ge=1)
    supporting_quote: Optional[str] = None
    recalculate: bool = True


class HumanReviewDecisionRecord(BaseModel):
    """Persisted audit record for human review actions and original value preservation."""

    review_id: str
    project_id: str
    vendor_id: str
    target_type: str
    target_key: str
    decision_action: str
    reviewer_name: str
    reviewer_role: str
    original_value_json: dict[str, Any] = Field(default_factory=dict)
    corrected_value_json: dict[str, Any] = Field(default_factory=dict)
    reason: str
    supporting_evidence: list[EvidenceCitation] = Field(default_factory=list)
    status: Literal[
        "APPLIED",
        "REJECTED_POLICY_BLOCK",
        "RECORDED_HOLD",
        "RECORDED_REJECTION",
    ]
    policy_block_reason: Optional[str] = None
    recalculated_workflow_id: Optional[str] = None
    created_at: datetime


class ProcurementDecisionRequest(BaseModel):
    """Optional parameters for running the Unified Decision Engine."""

    bid_run_id: Optional[str] = None
    tech_run_id: Optional[str] = None
    schedule_run_id: Optional[str] = None
    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    clear_daily_delay_cost: bool = False


class ProcurementDecisionReport(BaseModel):
    """Complete evidence-backed Decision Engine output."""

    run_id: str
    project_id: str
    package_fingerprint: str
    package_integrity_status: Literal[
        "VALID",
        "STALE_NEEDS_RERUN",
        "PARTIAL_AGENT_FAILURE",
        "INSUFFICIENT_EVIDENCE",
    ]
    any_agent_stale: bool = False
    stale_warnings: list[str] = Field(default_factory=list)
    partial_failure_warnings: list[str] = Field(default_factory=list)
    recommendation_status: Literal[
        "RECOMMENDED_VENDOR_IDENTIFIED",
        "NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR",
        "NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE",
        "NO_RECOMMENDATION_STALE_OR_PARTIAL",
    ]
    recommended_vendor_id: Optional[str] = None
    recommended_vendor_name: Optional[str] = None
    recommendation_summary: str
    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    mandatory_rule_enforced: Literal[True] = True
    confidence_epistemic_disclaimer: str = (
        "Confidence reflects evidence completeness and verified source citations only; "
        "it is not a measured prediction accuracy metric."
    )
    agent_runs: list[AgentRunIntegrityRef] = Field(default_factory=list)
    vendor_evaluations: list[DecisionVendorEvaluation] = Field(default_factory=list)
    human_review_queue: list[HumanReviewQueueItem] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    overall_confidence: ConfidenceScore
    agent_result: AgentResult
    generated_at: datetime


class WorkflowStepRecord(BaseModel):
    """Status and timing trace for a single stage of the multi-agent workflow."""

    step_name: Literal[
        "document_verification",
        "bid_intelligence",
        "technical_compliance",
        "schedule_risk",
        "decision_engine",
        "human_review_queue",
    ]
    status: Literal[
        "completed", "insufficient_evidence", "blocked", "failed", "skipped"
    ]
    run_id: Optional[str] = None
    duration_ms: int = Field(default=0, ge=0)
    summary: str
    error_detail: Optional[str] = None
    started_at: datetime
    completed_at: datetime


class AuditLogEntry(BaseModel):
    """Immutable timestamped audit trail entry for workflow and human review events."""

    log_id: str
    project_id: str
    workflow_id: Optional[str] = None
    actor: str
    actor_type: Literal["agent", "orchestrator", "human_reviewer", "mcp_client"]
    action: str
    status: str
    details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class CompleteWorkflowRequest(BaseModel):
    """Execution parameters for the end-to-end multi-agent workflow."""

    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    target_completion_day_override: Optional[int] = Field(default=None, ge=1)
    what_if_delay_days: int = Field(default=0, ge=-180, le=365)
    what_if_vendor_id: Optional[str] = None
    rfq_document_id: Optional[str] = None
    schedule_document_id: Optional[str] = None
    use_llm_if_configured: bool = True


class WorkflowExecutionReport(BaseModel):
    """Persisted multi-agent end-to-end execution result."""

    workflow_id: str
    project_id: str
    status: Literal[
        "COMPLETED",
        "COMPLETED_WITH_BLOCKERS",
        "PARTIAL_FAILURE",
        "FAILED",
    ]
    package_fingerprint: str
    daily_delay_cost_usd: Optional[float] = None
    steps: list[WorkflowStepRecord] = Field(default_factory=list)
    bid_report: Optional[BidIntelligenceReport] = None
    technical_report: Optional[TechnicalComplianceReport] = None
    schedule_report: Optional[ScheduleRiskReport] = None
    decision_report: Optional[ProcurementDecisionReport] = None
    audit_logs: list[AuditLogEntry] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
