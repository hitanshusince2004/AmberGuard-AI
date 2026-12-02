"""Technical specification and compliance evaluation schemas."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
)


class TechnicalRequirement(BaseModel):
    """Baseline specification requirement extracted from an RFQ."""

    requirement_id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    title: str = Field(min_length=1)
    specification_text: str = Field(min_length=1)
    parameter_name: str = Field(min_length=1)
    expected_operator: Literal[">=", "<=", "==", "contains", "certified"]
    expected_value: str = Field(min_length=1)
    unit: Optional[str] = None
    is_mandatory: bool = True
    source_citations: list[EvidenceCitation] = Field(default_factory=list)


class TechnicalSubmittalClaim(BaseModel):
    """Vendor technical claim tied to an RFQ requirement."""

    claim_id: str
    requirement_id: str
    vendor_id: str
    document_id: str
    proposed_value: Optional[str] = None
    unit: Optional[str] = None
    information_status: InformationStatus = InformationStatus.MISSING
    notes: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class TechnicalComplianceFinding(BaseModel):
    """Per-requirement compliance finding defaulting strictly to UNKNOWN."""

    finding_id: str
    requirement_id: str
    vendor_id: str
    is_mandatory: bool = True
    compliance_state: ComplianceState = ComplianceState.UNKNOWN
    information_status: InformationStatus = InformationStatus.MISSING
    expected_value: Optional[str] = None
    proposed_value: Optional[str] = None
    deviation_summary: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)
    confidence: ConfidenceScore

    @model_validator(mode="after")
    def require_citations_for_decided_compliance(self) -> "TechnicalComplianceFinding":
        if self.compliance_state != ComplianceState.UNKNOWN and not self.citations:
            raise ValueError(
                "Compliance state other than UNKNOWN requires at least one EvidenceCitation."
            )
        if (
            self.information_status == InformationStatus.MISSING
            and self.compliance_state == ComplianceState.COMPLIANT
        ):
            raise ValueError("MISSING technical data cannot be marked COMPLIANT.")
        return self
