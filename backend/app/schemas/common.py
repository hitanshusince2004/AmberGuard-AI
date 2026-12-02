"""Shared primitive enums, bounding boxes, evidence citations, and confidence schemas."""

from enum import Enum
from typing import Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class InformationStatus(str, Enum):
    """Explicit epistemic state required across all extracted procurement facts."""

    CONFIRMED = "CONFIRMED"
    ESTIMATED = "ESTIMATED"
    MISSING = "MISSING"
    CONFLICTING = "CONFLICTING"


class ComplianceState(str, Enum):
    """Technical/commercial compliance state; UNKNOWN is strictly the default."""

    COMPLIANT = "COMPLIANT"
    NON_COMPLIANT = "NON_COMPLIANT"
    PARTIAL = "PARTIAL"
    DEVIATION_NOTED = "DEVIATION_NOTED"
    UNKNOWN = "UNKNOWN"


class RiskSeverity(str, Enum):
    """Risk classification for bid, compliance, and schedule findings."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class DocumentType(str, Enum):
    """Supported procurement document classifications."""

    RFQ = "RFQ"
    VENDOR_QUOTATION = "VENDOR_QUOTATION"
    TECHNICAL_SUBMITTAL = "TECHNICAL_SUBMITTAL"
    PROJECT_SCHEDULE = "PROJECT_SCHEDULE"
    ADDENDUM = "ADDENDUM"
    GROUND_TRUTH = "GROUND_TRUTH"
    OTHER = "OTHER"


class BoundingBox(BaseModel):
    """Page-anchored rectangular coordinates in PDF points (top-left origin)."""

    x0: float = Field(ge=0.0)
    y0: float = Field(ge=0.0)
    x1: float = Field(ge=0.0)
    y1: float = Field(ge=0.0)
    page_width: Optional[float] = Field(default=None, gt=0.0)
    page_height: Optional[float] = Field(default=None, gt=0.0)
    coordinate_space: Literal["pdf_points_top_left"] = "pdf_points_top_left"

    @model_validator(mode="after")
    def validate_geometry(self) -> "BoundingBox":
        if self.x1 < self.x0:
            raise ValueError("BoundingBox x1 must be >= x0.")
        if self.y1 < self.y0:
            raise ValueError("BoundingBox y1 must be >= y0.")
        if self.page_width is not None and self.x1 > self.page_width + 1.0:
            raise ValueError("BoundingBox x1 exceeds page_width.")
        if self.page_height is not None and self.y1 > self.page_height + 1.0:
            raise ValueError("BoundingBox y1 exceeds page_height.")
        return self


class EvidenceCitation(BaseModel):
    """Verifiable source evidence pointer anchored to document, page, and coordinates."""

    citation_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    document_name: str = Field(min_length=1)
    page_number: int = Field(ge=1)
    bbox: Optional[BoundingBox] = None
    quoted_text: str = Field(min_length=1)
    section_or_table: Optional[str] = None
    extraction_source: Literal[
        "pymupdf", "pdfplumber", "openpyxl", "manual_ground_truth"
    ] = "pymupdf"
    text_sha256: Optional[str] = None
    verified: bool = False
    verification_score: float = Field(default=0.0, ge=0.0, le=1.0)


class ConfidenceScore(BaseModel):
    """Deterministic confidence summary computed from evidence coverage and field states."""

    score: float = Field(ge=0.0, le=1.0)
    basis: str = Field(min_length=1)
    citation_coverage: float = Field(ge=0.0, le=1.0)
    confirmed_fields: int = Field(default=0, ge=0)
    estimated_fields: int = Field(default=0, ge=0)
    missing_fields: int = Field(default=0, ge=0)
    conflicting_fields: int = Field(default=0, ge=0)

    @classmethod
    def from_counts(
        cls,
        *,
        confirmed: int = 0,
        estimated: int = 0,
        missing: int = 0,
        conflicting: int = 0,
        cited_items: int = 0,
        total_items: int = 0,
        basis: str = "deterministic_evidence_weighted",
    ) -> "ConfidenceScore":
        total_fields = confirmed + estimated + missing + conflicting
        if total_fields == 0:
            raw_score = 0.0
        else:
            # Confirmed=1.0, Estimated=0.55, Conflicting=0.20, Missing=0.0
            weighted = (confirmed * 1.0) + (estimated * 0.55) + (conflicting * 0.20)
            raw_score = round(weighted / total_fields, 4)

        coverage = round(cited_items / total_items, 4) if total_items > 0 else 0.0
        final_score = round(min(1.0, max(0.0, (0.7 * raw_score) + (0.3 * coverage))), 4)
        return cls(
            score=final_score,
            basis=basis,
            citation_coverage=coverage,
            confirmed_fields=confirmed,
            estimated_fields=estimated,
            missing_fields=missing,
            conflicting_fields=conflicting,
        )


class ObservedField(BaseModel, Generic[T]):
    """Generic wrapper that enforces epistemic hygiene on every extracted claim."""

    value: Optional[T] = None
    unit: Optional[str] = None
    status: InformationStatus = InformationStatus.MISSING
    citations: list[EvidenceCitation] = Field(default_factory=list)
    notes: Optional[str] = None

    @model_validator(mode="after")
    def enforce_evidence_rules(self) -> "ObservedField[T]":
        if self.status == InformationStatus.MISSING and self.value is not None:
            raise ValueError("MISSING field must not carry a fabricated value.")
        if self.status == InformationStatus.CONFIRMED:
            if self.value is None:
                raise ValueError("CONFIRMED field must carry a non-null value.")
            if not self.citations:
                raise ValueError("CONFIRMED field requires at least one EvidenceCitation.")
        return self
