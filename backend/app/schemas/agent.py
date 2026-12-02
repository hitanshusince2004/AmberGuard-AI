"""Shared specialist agent and Decision Engine output contracts."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)


class AgentName(str, Enum):
    """Specialist agents and unified decision engine identifiers."""

    BID_INTELLIGENCE = "bid_intelligence"
    TECHNICAL_COMPLIANCE = "technical_compliance"
    SCHEDULE_RISK = "schedule_risk"
    DECISION_ENGINE = "decision_engine"


class AgentFinding(BaseModel):
    """Normalized evidence-backed finding emitted by any specialist agent."""

    finding_id: str
    category: str
    title: str
    severity: RiskSeverity
    information_status: InformationStatus
    compliance_state: ComplianceState = ComplianceState.UNKNOWN
    summary: str
    metrics: dict[str, Any] = Field(default_factory=dict)
    citations: list[EvidenceCitation] = Field(default_factory=list)
    confidence: ConfidenceScore


class AgentResult(BaseModel):
    """Unified response contract returned by each specialist agent."""

    agent_name: AgentName
    project_id: str
    vendor_id: Optional[str] = None
    status: Literal["completed", "insufficient_evidence", "blocked"]
    summary: str
    findings: list[AgentFinding] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    confidence: ConfidenceScore
    citations: list[EvidenceCitation] = Field(default_factory=list)
    generated_at: datetime


class VendorDecisionAssessment(BaseModel):
    """Unified vendor evaluation card enforcing non-overridable mandatory rules."""

    vendor_id: str
    vendor_name: str
    normalized_total_price: Optional[float] = Field(default=None, ge=0.0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    mandatory_failures: int = Field(default=0, ge=0)
    unknown_mandatory_checks: int = Field(default=0, ge=0)
    disqualified_for_mandatory_non_compliance: bool = False
    price_override_blocked: bool = False
    schedule_margin_days: Optional[int] = None
    overall_recommendation: Literal[
        "RECOMMENDED", "CONDITIONAL", "HOLD_MISSING_INFO", "DISQUALIFIED"
    ]
    confidence: ConfidenceScore

    @model_validator(mode="after")
    def enforce_mandatory_non_override(self) -> "VendorDecisionAssessment":
        if self.mandatory_failures > 0:
            if not self.disqualified_for_mandatory_non_compliance:
                raise ValueError(
                    "Vendors with mandatory_failures > 0 must be marked disqualified_for_mandatory_non_compliance=True."
                )
            if self.overall_recommendation == "RECOMMENDED":
                raise ValueError(
                    "Vendors with mandatory_failures > 0 cannot receive RECOMMENDED status regardless of price."
                )
        return self


class DecisionEngineResult(BaseModel):
    """Final synthesized procurement recommendation across all evaluated vendors."""

    project_id: str
    evaluations: list[VendorDecisionAssessment] = Field(default_factory=list)
    recommended_vendor_id: Optional[str] = None
    mandatory_rule_enforced: Literal[True] = True
    summary: str
    generated_at: datetime
