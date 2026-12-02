"""Pydantic schemas for Phase 2 Bid Intelligence Agent."""

from datetime import datetime
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResult
from app.schemas.common import (
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.vendor import CommercialTerm, QuotationLineItem


class CostClassification(str, Enum):
    """Explicit epistemic distinction for procurement cost elements."""

    CONFIRMED = "CONFIRMED"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"


class RFQLineRequirement(BaseModel):
    """BOQ line item extracted from an RFQ document."""

    line_number: str = Field(min_length=1)
    item_code: Optional[str] = None
    description: str = Field(min_length=1)
    quantity: Optional[float] = Field(default=None, ge=0.0)
    unit: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class RFQCommercialBaseline(BaseModel):
    """Commercial rules and BOQ baseline extracted from the project RFQ."""

    rfq_document_id: str
    rfq_filename: str
    rfq_reference: Optional[str] = None
    currency: str = Field(default="USD", min_length=3, max_length=8)
    required_incoterms: Optional[str] = None
    max_advance_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    require_bank_guarantee: bool = False
    min_bid_validity_days: Optional[int] = Field(default=None, ge=0)
    min_warranty_months: Optional[int] = Field(default=None, ge=0)
    max_lead_time_weeks: Optional[float] = Field(default=None, ge=0.0)
    boq_items: list[RFQLineRequirement] = Field(default_factory=list)
    citations: list[EvidenceCitation] = Field(default_factory=list)


class HiddenCostItem(BaseModel):
    """Detected hidden cost, commercial exclusion, rider, or optional adder."""

    item_id: str
    category: Literal[
        "freight_incoterms",
        "excluded_scope",
        "warranty_rider",
        "optional_adder",
        "tax_or_duty",
        "arithmetic_discrepancy",
        "other",
    ]
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    cost_classification: CostClassification
    estimated_amount: Optional[float] = Field(default=None, ge=0.0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    included_in_normalized_total: bool = False
    severity: RiskSeverity
    flag_for_human_review: bool = True
    citations: list[EvidenceCitation] = Field(default_factory=list)


class BOQComparisonRow(BaseModel):
    """Line-by-line comparison between an RFQ BOQ requirement and vendor bid line."""

    rfq_line_number: str
    rfq_item_code: Optional[str] = None
    rfq_description: str
    rfq_quantity: Optional[float] = None
    rfq_unit: Optional[str] = None
    vendor_line_number: Optional[str] = None
    vendor_description: Optional[str] = None
    vendor_quantity: Optional[float] = None
    vendor_unit_price: Optional[float] = None
    vendor_extended_price: Optional[float] = None
    quantity_match: Optional[bool] = None
    status: InformationStatus
    cost_classification: CostClassification
    notes: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class PriceConflictAlert(BaseModel):
    """Conflicting prices, contradictory terms, or arithmetic discrepancies."""

    conflict_id: str
    topic: str
    summary: str
    severity: RiskSeverity
    citations: list[EvidenceCitation] = Field(default_factory=list)


class HumanReviewAlert(BaseModel):
    """Explicit alert flagging uncertain, conflicting, or incomplete findings for human review."""

    alert_id: str
    vendor_id: str
    vendor_name: str
    severity: RiskSeverity
    reason: str
    recommended_action: str
    citations: list[EvidenceCitation] = Field(default_factory=list)


class BidVendorEvaluation(BaseModel):
    """Structured Bid Intelligence evaluation for a single vendor quotation."""

    vendor_id: str
    vendor_name: str
    quotation_document_id: str
    quotation_filename: str
    extraction_method: str
    currency: str = Field(default="USD", min_length=3, max_length=8)

    # Separated cost components (confirmed vs estimated vs unknown)
    quoted_headline_total: Optional[float] = Field(default=None, ge=0.0)
    confirmed_base_cost: Optional[float] = Field(default=None, ge=0.0)
    arithmetic_line_sum: Optional[float] = Field(default=None, ge=0.0)
    arithmetic_consistent: Optional[bool] = None
    arithmetic_delta: Optional[float] = None
    estimated_adjustments_total: float = Field(default=0.0, ge=0.0)
    optional_adders_total: float = Field(default=0.0, ge=0.0)
    normalized_total_known_and_estimated: Optional[float] = Field(default=None, ge=0.0)
    unknown_cost_item_count: int = Field(default=0, ge=0)
    has_unquantified_unknown_costs: bool = False
    cost_completeness_status: InformationStatus = InformationStatus.MISSING

    # Commercial & delivery terms
    incoterms: Optional[str] = None
    incoterms_status: InformationStatus = InformationStatus.MISSING
    payment_terms: Optional[str] = None
    advance_payment_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    warranty_months: Optional[int] = Field(default=None, ge=0)
    warranty_status: InformationStatus = InformationStatus.MISSING
    bid_validity_days: Optional[int] = Field(default=None, ge=0)
    delivery_lead_time_weeks: Optional[float] = Field(default=None, ge=0.0)
    delivery_status: InformationStatus = InformationStatus.MISSING

    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    line_items: list[QuotationLineItem] = Field(default_factory=list)
    commercial_terms: list[CommercialTerm] = Field(default_factory=list)
    boq_comparison: list[BOQComparisonRow] = Field(default_factory=list)
    hidden_costs: list[HiddenCostItem] = Field(default_factory=list)
    conflicts: list[PriceConflictAlert] = Field(default_factory=list)
    missing_boq_items: list[str] = Field(default_factory=list)

    flag_for_human_review: bool = False
    human_review_reasons: list[str] = Field(default_factory=list)
    confidence: ConfidenceScore
    citations: list[EvidenceCitation] = Field(default_factory=list)


class BidAnalysisRunRequest(BaseModel):
    """Trigger payload to run the Bid Intelligence Agent for a project."""

    rfq_document_id: Optional[str] = None
    quotation_document_ids: Optional[list[str]] = None
    use_llm_if_configured: bool = True


class BidIntelligenceReport(BaseModel):
    """Complete validated output returned by the Phase 2 Bid Intelligence Agent."""

    run_id: str
    project_id: str
    rfq_baseline: Optional[RFQCommercialBaseline] = None
    vendors: list[BidVendorEvaluation] = Field(default_factory=list)
    lowest_headline_vendor_id: Optional[str] = None
    lowest_normalized_vendor_id: Optional[str] = None
    human_review_alerts: list[HumanReviewAlert] = Field(default_factory=list)
    overall_confidence: ConfidenceScore
    agent_result: AgentResult
    generated_at: datetime
