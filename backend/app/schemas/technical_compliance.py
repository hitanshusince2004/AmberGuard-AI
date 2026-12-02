"""Pydantic schemas for Phase 3 Technical Compliance Agent."""

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.agent import AgentResult
from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)


class RequirementClassification(str, Enum):
    """Granular Phase 3 compliance classification paired with ComplianceState."""

    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    MISSING = "MISSING"
    CONFLICTING = "CONFLICTING"
    UNCERTAIN = "UNCERTAIN"
    UNKNOWN = "UNKNOWN"


class NormalizedSpecValue(BaseModel):
    """Deterministically normalized engineering measurement or canonical token."""

    raw_text: str
    numeric_value: Optional[float] = None
    canonical_unit: Optional[str] = None
    normalized_label: Optional[str] = None
    dimension: Optional[str] = None


class ExtractedRFQTechnicalSpec(BaseModel):
    """Technical requirement parsed from an RFQ PDF/XLSX with verified source citations."""

    requirement_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    title: str = Field(min_length=1)
    specification_text: str = Field(min_length=1)
    parameter_name: str = Field(min_length=1)
    expected_operator: Literal[">=", "<=", "==", "contains", "certified"]
    expected_value: str = Field(min_length=1)
    unit: Optional[str] = None
    is_mandatory: bool = True
    normalized_expected: Optional[NormalizedSpecValue] = None
    source_citations: list[EvidenceCitation] = Field(default_factory=list)


class TechnicalRequirementCheck(BaseModel):
    """Requirement-level technical evaluation defaulting strictly to UNKNOWN."""

    check_id: str
    requirement_id: str
    category: str
    title: str
    parameter_name: str
    is_mandatory: bool = True
    expected_operator: Literal[">=", "<=", "==", "contains", "certified"]
    expected_raw: str
    normalized_expected: Optional[NormalizedSpecValue] = None
    proposed_raw: Optional[str] = None
    normalized_proposed: Optional[NormalizedSpecValue] = None
    compliance_state: ComplianceState = ComplianceState.UNKNOWN
    classification: RequirementClassification = RequirementClassification.UNKNOWN
    information_status: InformationStatus = InformationStatus.MISSING
    comparison_rule_applied: str
    explanation: str
    rfq_citations: list[EvidenceCitation] = Field(default_factory=list)
    vendor_citations: list[EvidenceCitation] = Field(default_factory=list)
    flag_for_human_review: bool = False
    confidence: ConfidenceScore

    @model_validator(mode="after")
    def enforce_epistemic_compliance_invariants(self) -> "TechnicalRequirementCheck":
        if self.compliance_state == ComplianceState.COMPLIANT:
            if self.information_status == InformationStatus.MISSING:
                raise ValueError("MISSING technical requirement cannot be marked COMPLIANT.")
            if not self.vendor_citations:
                raise ValueError("COMPLIANT finding requires verified vendor_citations.")
        if self.classification == RequirementClassification.MISSING and (
            self.compliance_state == ComplianceState.COMPLIANT
        ):
            raise ValueError("MISSING classification cannot have COMPLIANT compliance_state.")
        return self


class TechnicalHumanReviewAlert(BaseModel):
    """Alert flagging failed, conflicting, missing, or uncertain technical checks."""

    alert_id: str
    vendor_id: str
    vendor_name: str
    requirement_id: Optional[str] = None
    severity: RiskSeverity
    reason: str
    recommended_action: str
    citations: list[EvidenceCitation] = Field(default_factory=list)


class TechnicalVendorEvaluation(BaseModel):
    """Vendor-level technical compliance evaluation with mandatory recommendation gating."""

    vendor_id: str
    vendor_name: str
    submittal_document_id: str
    submittal_filename: str
    extraction_method: str
    checks: list[TechnicalRequirementCheck] = Field(default_factory=list)
    mandatory_total: int = Field(default=0, ge=0)
    mandatory_passed: int = Field(default=0, ge=0)
    mandatory_failed: int = Field(default=0, ge=0)
    mandatory_missing: int = Field(default=0, ge=0)
    mandatory_conflicting: int = Field(default=0, ge=0)
    mandatory_uncertain: int = Field(default=0, ge=0)
    optional_total: int = Field(default=0, ge=0)
    optional_passed: int = Field(default=0, ge=0)
    optional_failed: int = Field(default=0, ge=0)
    optional_uncertain: int = Field(default=0, ge=0)
    auto_recommendation_blocked: bool = True
    eligibility_status: Literal[
        "ELIGIBLE", "BLOCKED_UNVERIFIED_MANDATORY", "DISQUALIFIED_MANDATORY_FAILURE"
    ] = "BLOCKED_UNVERIFIED_MANDATORY"
    blocking_reasons: list[str] = Field(default_factory=list)
    flag_for_human_review: bool = False
    human_review_reasons: list[str] = Field(default_factory=list)
    confidence: ConfidenceScore
    rfq_citations: list[EvidenceCitation] = Field(default_factory=list)
    vendor_citations: list[EvidenceCitation] = Field(default_factory=list)

    @model_validator(mode="after")
    def enforce_mandatory_gate(self) -> "TechnicalVendorEvaluation":
        unverified = (
            self.mandatory_missing
            + self.mandatory_conflicting
            + self.mandatory_uncertain
        )
        if self.mandatory_failed > 0:
            if not self.auto_recommendation_blocked:
                raise ValueError("Vendor with mandatory_failed > 0 must block recommendation.")
            if self.eligibility_status != "DISQUALIFIED_MANDATORY_FAILURE":
                raise ValueError(
                    "Vendor with mandatory_failed > 0 must have DISQUALIFIED_MANDATORY_FAILURE status."
                )
        elif unverified > 0:
            if not self.auto_recommendation_blocked:
                raise ValueError(
                    "Vendor with unverified mandatory specs must block automatic recommendation."
                )
            if self.eligibility_status == "ELIGIBLE":
                raise ValueError(
                    "Vendor with unverified mandatory specs cannot be ELIGIBLE."
                )
        return self


class IntegratedBidTechnicalVendorRow(BaseModel):
    """Combined Commercial (Bid Intelligence) + Technical Compliance summary by vendor_id."""

    vendor_id: str
    vendor_name: str
    currency: str = "USD"
    quoted_headline_total: Optional[float] = None
    normalized_total_known_and_estimated: Optional[float] = None
    unknown_cost_item_count: int = 0
    bid_flag_for_human_review: Optional[bool] = None
    bid_confidence_score: Optional[float] = None
    mandatory_passed: int = 0
    mandatory_failed: int = 0
    mandatory_unverified: int = 0
    eligibility_status: str
    auto_recommendation_blocked: bool = True
    price_override_blocked: bool = False
    integrated_status: Literal[
        "ELIGIBLE_COMMERCIAL_AND_TECHNICAL",
        "DISQUALIFIED_LOW_PRICE_CANNOT_OVERRIDE_MANDATORY_FAILURE",
        "BLOCKED_MANDATORY_FAILURE",
        "BLOCKED_UNVERIFIED_MANDATORY_SPECS",
    ]
    technical_confidence_score: float = Field(ge=0.0, le=1.0)
    summary_note: str


class TechnicalAnalysisRunRequest(BaseModel):
    """Request payload for running the Technical Compliance Agent."""

    rfq_document_id: Optional[str] = None
    submittal_document_ids: Optional[list[str]] = None
    use_llm_if_configured: bool = True


class TechnicalComplianceReport(BaseModel):
    """Complete structured output from the Phase 3 Technical Compliance Agent."""

    run_id: str
    project_id: str
    rfq_document_id: Optional[str] = None
    rfq_filename: Optional[str] = None
    requirements: list[ExtractedRFQTechnicalSpec] = Field(default_factory=list)
    vendors: list[TechnicalVendorEvaluation] = Field(default_factory=list)
    integrated_summary: list[IntegratedBidTechnicalVendorRow] = Field(default_factory=list)
    linked_bid_run_id: Optional[str] = None
    eligible_vendor_ids: list[str] = Field(default_factory=list)
    blocked_vendor_ids: list[str] = Field(default_factory=list)
    human_review_alerts: list[TechnicalHumanReviewAlert] = Field(default_factory=list)
    overall_confidence: ConfidenceScore
    agent_result: AgentResult
    generated_at: datetime
