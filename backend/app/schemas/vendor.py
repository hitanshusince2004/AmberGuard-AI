"""Vendor profile and commercial quotation schemas."""

from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import ConfidenceScore, EvidenceCitation, InformationStatus


class VendorProfile(BaseModel):
    """Vendor identity metadata (evaluation logic must never hardcode decisions by ID or name)."""

    vendor_id: str = Field(min_length=1, max_length=64)
    legal_name: str = Field(min_length=1, max_length=200)
    headquarters: Optional[str] = None
    contact_email: Optional[str] = None
    registration_code: Optional[str] = None


class CommercialTerm(BaseModel):
    """Individual commercial term extracted from a quotation."""

    term_name: str = Field(min_length=1)
    value: Optional[str] = None
    status: InformationStatus = InformationStatus.MISSING
    notes: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class QuotationLineItem(BaseModel):
    """Single commercial line item inside a vendor bid."""

    line_number: str = Field(min_length=1)
    item_code: Optional[str] = None
    description: str = Field(min_length=1)
    quantity: Optional[float] = Field(default=None, ge=0.0)
    unit: Optional[str] = None
    unit_price: Optional[float] = Field(default=None, ge=0.0)
    extended_price: Optional[float] = Field(default=None, ge=0.0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    status: InformationStatus = InformationStatus.MISSING
    exclusion_or_note: Optional[str] = None
    citations: list[EvidenceCitation] = Field(default_factory=list)


class VendorQuotation(BaseModel):
    """Normalized commercial quotation representation for a vendor."""

    quotation_id: str
    project_id: str
    vendor_id: str
    document_id: str
    currency: str = Field(default="USD", min_length=3, max_length=8)
    quoted_subtotal: Optional[float] = Field(default=None, ge=0.0)
    normalized_total: Optional[float] = Field(default=None, ge=0.0)
    arithmetic_consistent: Optional[bool] = None
    arithmetic_delta: Optional[float] = None
    incoterms: Optional[str] = None
    payment_terms: Optional[str] = None
    warranty_months: Optional[int] = Field(default=None, ge=0)
    bid_validity_days: Optional[int] = Field(default=None, ge=0)
    quoted_lead_time_weeks: Optional[float] = Field(default=None, ge=0.0)
    line_items: list[QuotationLineItem] = Field(default_factory=list)
    commercial_terms: list[CommercialTerm] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)
    overall_status: InformationStatus = InformationStatus.MISSING
    confidence: ConfidenceScore
    citations: list[EvidenceCitation] = Field(default_factory=list)
