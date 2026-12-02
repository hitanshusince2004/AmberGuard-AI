"""Source evidence verification request and deterministic result schemas."""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import BoundingBox, EvidenceCitation


class VerificationOutcome(str, Enum):
    """Deterministic verification result codes for source citations."""

    VERIFIED = "VERIFIED"
    VERIFIED_TEXT_ONLY = "VERIFIED_TEXT_ONLY"
    MISMATCHED_PAGE = "MISMATCHED_PAGE"
    BBOX_MISMATCH = "BBOX_MISMATCH"
    UNVERIFIED_MISSING_QUOTE = "UNVERIFIED_MISSING_QUOTE"
    PAGE_OUT_OF_RANGE = "PAGE_OUT_OF_RANGE"


class EvidenceVerificationRequest(BaseModel):
    """Input payload for verifying a claimed citation against an extracted document."""

    document_id: str = Field(min_length=1)
    citation: EvidenceCitation
    expected_numeric_or_key: Optional[str] = None


class EvidenceVerificationResult(BaseModel):
    """Deterministic verification outcome with matched page and measured coordinates."""

    citation_id: str
    document_id: str
    outcome: VerificationOutcome
    verified: bool
    text_matched: bool
    exact_text_match: bool
    numeric_or_key_matched: Optional[bool] = None
    bbox_verified: Optional[bool] = None
    bbox_overlap_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    matched_page_number: Optional[int] = Field(default=None, ge=1)
    matched_bbox: Optional[BoundingBox] = None
    verification_score: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)
