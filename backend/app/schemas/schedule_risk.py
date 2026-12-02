"""Pydantic schemas for Phase 4 Schedule Risk Intelligence Agent."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResult
from app.schemas.common import (
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.schedule import ScheduleDependency


class ScheduleValidationIssue(BaseModel):
    """Detected structural or calendar issue inside an uploaded schedule."""

    issue_id: str
    issue_type: Literal[
        "CYCLIC_DEPENDENCY",
        "MISSING_PREDECESSOR",
        "INVALID_DURATION",
        "INCOMPLETE_SCHEDULE",
        "DUPLICATE_TASK_ID",
        "UNPARSEABLE_FILE",
    ]
    severity: RiskSeverity
    message: str
    affected_task_ids: list[str] = Field(default_factory=list)


class ScheduleActivityResult(BaseModel):
    """CPM-computed schedule node with early/late dates, float, and dependencies."""

    task_id: str
    wbs_code: str = "1.0"
    name: str
    equipment_ref: Optional[str] = None
    is_delivery_milestone: bool = False
    duration_days: int = Field(ge=0)
    early_start_day: int = Field(ge=0)
    early_finish_day: int = Field(ge=0)
    late_start_day: int
    late_finish_day: int
    total_float_days: int
    free_float_days: int
    is_critical: bool
    predecessors: list[ScheduleDependency] = Field(default_factory=list)


class AffectedDownstreamActivity(BaseModel):
    """Downstream activity impacted by equipment delivery shift."""

    task_id: str
    name: str
    baseline_early_start_day: int
    baseline_early_finish_day: int
    revised_early_start_day: int
    revised_early_finish_day: int
    start_slip_days: int
    finish_slip_days: int
    baseline_is_critical: bool
    revised_is_critical: bool
    became_critical: bool


class ScheduleMitigationOption(BaseModel):
    """Evidence-backed schedule risk mitigation action."""

    mitigation_id: str
    title: str
    description: str
    target_task_ids: list[str] = Field(default_factory=list)
    potential_days_recoverable: Optional[int] = Field(default=None, ge=0)
    evidence_basis: str
    citations: list[EvidenceCitation] = Field(default_factory=list)


class VendorDeliveryCommitment(BaseModel):
    """Delivery commitment extracted from vendor quotation with quoted vs predicted distinction."""

    vendor_id: str
    vendor_name: str
    quotation_document_id: str
    quotation_filename: str
    incoterms: Optional[str] = None
    quoted_delivery_weeks: Optional[float] = None
    quoted_delivery_days: Optional[int] = None
    quoted_delivery_basis: str
    predicted_site_arrival_days: Optional[int] = None
    predicted_is_estimated: bool = False
    delivery_status: InformationStatus = InformationStatus.MISSING
    citations: list[EvidenceCitation] = Field(default_factory=list)


class VendorScheduleSimulation(BaseModel):
    """CPM simulation result for a single vendor delivery commitment (or what-if delay)."""

    vendor_id: str
    vendor_name: str
    commitment: VendorDeliveryCommitment
    simulation_status: Literal[
        "SIMULATED", "MISSING_DELIVERY_COMMITMENT", "BLOCKED_INVALID_SCHEDULE"
    ]
    risk_level: RiskSeverity
    target_delivery_task_id: Optional[str] = None
    baseline_delivery_finish_day: Optional[int] = None
    revised_delivery_finish_day: Optional[int] = None
    delivery_delta_vs_baseline_days: Optional[int] = None
    available_branch_float_days: Optional[int] = None
    delay_absorbed_by_float_days: Optional[int] = None
    baseline_project_duration_days: int = Field(ge=0)
    revised_project_duration_days: Optional[int] = None
    project_delay_vs_baseline_days: Optional[int] = None
    project_delay_vs_target_days: Optional[int] = None
    target_completion_day: Optional[int] = None
    revised_schedule_margin_days: Optional[int] = None
    has_negative_float: bool = False
    critical_path_shifted: bool = False
    baseline_critical_path_ids: list[str] = Field(default_factory=list)
    revised_critical_path_ids: list[str] = Field(default_factory=list)
    revised_tasks: list[ScheduleActivityResult] = Field(default_factory=list)
    affected_downstream_activities: list[AffectedDownstreamActivity] = Field(
        default_factory=list
    )
    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    estimated_financial_exposure_vs_target_usd: Optional[float] = Field(
        default=None, ge=0.0
    )
    estimated_financial_exposure_vs_baseline_usd: Optional[float] = Field(
        default=None, ge=0.0
    )
    financial_exposure_is_estimate: bool = True
    financial_exposure_note: str
    mitigation_options: list[ScheduleMitigationOption] = Field(default_factory=list)
    flag_for_human_review: bool = False
    human_review_reasons: list[str] = Field(default_factory=list)
    confidence: ConfidenceScore


class ScheduleHumanReviewAlert(BaseModel):
    """Alert flagging missing delivery commitments, negative float, or schedule anomalies."""

    alert_id: str
    vendor_id: str
    vendor_name: str
    severity: RiskSeverity
    reason: str
    recommended_action: str
    citations: list[EvidenceCitation] = Field(default_factory=list)


class UnifiedProcurementVendorSummary(BaseModel):
    """Combined Commercial + Technical + Schedule summary linked by project_id & vendor_id."""

    vendor_id: str
    vendor_name: str
    currency: str = "USD"
    quoted_headline_total: Optional[float] = None
    normalized_total_known_and_estimated: Optional[float] = None
    unknown_cost_item_count: int = 0
    mandatory_passed: int = 0
    mandatory_failed: int = 0
    mandatory_unverified: int = 0
    technical_eligibility_status: str = "NOT_EVALUATED"
    auto_recommendation_blocked: bool = True
    price_override_blocked: bool = False
    quoted_delivery_days: Optional[int] = None
    predicted_site_arrival_days: Optional[int] = None
    revised_project_duration_days: Optional[int] = None
    project_delay_vs_target_days: Optional[int] = None
    schedule_margin_days: Optional[int] = None
    schedule_risk_level: Optional[RiskSeverity] = None
    estimated_financial_exposure_vs_target_usd: Optional[float] = None
    unified_status: Literal[
        "ELIGIBLE_ON_SCHEDULE",
        "ELIGIBLE_TECH_WITH_SCHEDULE_DELAY",
        "DISQUALIFIED_MANDATORY_TECH_FAILURE",
        "BLOCKED_UNVERIFIED_SPECS_OR_DELIVERY",
    ]
    summary_note: str


class ScheduleAnalysisRunRequest(BaseModel):
    """Payload to run the Phase 4 Schedule Risk Intelligence Agent."""

    schedule_document_id: Optional[str] = None
    quotation_document_ids: Optional[list[str]] = None
    daily_delay_cost_usd: Optional[float] = Field(default=None, ge=0.0)
    target_completion_day_override: Optional[int] = Field(default=None, ge=0)
    what_if_delay_days: int = 0
    what_if_vendor_id: Optional[str] = None


class ScheduleRiskReport(BaseModel):
    """Validated structured JSON returned by the Schedule Risk Intelligence Agent."""

    run_id: str
    project_id: str
    schedule_document_id: str
    schedule_filename: str
    source_format: Literal["xlsx", "csv", "json"]
    calendar_unit: Literal["calendar_days"] = "calendar_days"
    assumptions: list[str] = Field(default_factory=list)
    graph_valid: bool
    validation_issues: list[ScheduleValidationIssue] = Field(default_factory=list)
    target_completion_day: Optional[int] = None
    baseline_project_duration_days: Optional[int] = None
    baseline_schedule_margin_days: Optional[int] = None
    baseline_critical_path_ids: list[str] = Field(default_factory=list)
    baseline_tasks: list[ScheduleActivityResult] = Field(default_factory=list)
    dependencies: list[ScheduleDependency] = Field(default_factory=list)
    vendor_simulations: list[VendorScheduleSimulation] = Field(default_factory=list)
    unified_summary: list[UnifiedProcurementVendorSummary] = Field(default_factory=list)
    linked_bid_run_id: Optional[str] = None
    linked_tech_run_id: Optional[str] = None
    daily_delay_cost_usd: Optional[float] = None
    what_if_delay_days_applied: int = 0
    human_review_alerts: list[ScheduleHumanReviewAlert] = Field(default_factory=list)
    overall_confidence: ConfidenceScore
    agent_result: AgentResult
    generated_at: datetime
