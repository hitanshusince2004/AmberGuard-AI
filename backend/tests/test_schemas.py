"""Unit tests for shared Pydantic schemas and mandatory epistemic/compliance invariants."""

from pydantic import ValidationError
import pytest

from app.schemas.agent import VendorDecisionAssessment
from app.schemas.common import (
    BoundingBox,
    ComplianceState,
    ConfidenceScore,
    EvidenceCitation,
    InformationStatus,
    ObservedField,
)
from app.schemas.technical import TechnicalComplianceFinding


def _sample_citation() -> EvidenceCitation:
    return EvidenceCitation(
        citation_id="cit-1",
        document_id="doc-1",
        document_name="submittal.pdf",
        page_number=1,
        bbox=BoundingBox(x0=10.0, y0=20.0, x1=100.0, y1=40.0, page_width=612.0, page_height=792.0),
        quoted_text="40 kA symmetrical for 1.0 second",
    )


def test_default_compliance_state_is_unknown() -> None:
    finding = TechnicalComplianceFinding(
        finding_id="f-1",
        requirement_id="REQ-TECH-001",
        vendor_id="VND-TEST",
        confidence=ConfidenceScore.from_counts(missing=1, cited_items=0, total_items=1),
    )
    assert finding.compliance_state == ComplianceState.UNKNOWN
    assert finding.information_status == InformationStatus.MISSING


def test_non_unknown_compliance_requires_evidence_citation() -> None:
    conf = ConfidenceScore.from_counts(confirmed=1, cited_items=0, total_items=1)
    with pytest.raises(ValidationError, match="EvidenceCitation"):
        TechnicalComplianceFinding(
            finding_id="f-2",
            requirement_id="REQ-TECH-001",
            vendor_id="VND-TEST",
            compliance_state=ComplianceState.COMPLIANT,
            information_status=InformationStatus.CONFIRMED,
            citations=[],
            confidence=conf,
        )


def test_missing_field_cannot_be_marked_compliant_or_have_value() -> None:
    with pytest.raises(ValidationError, match="fabricated value"):
        ObservedField[float](value=42.0, status=InformationStatus.MISSING)

    conf = ConfidenceScore.from_counts(missing=1, cited_items=1, total_items=1)
    with pytest.raises(ValidationError, match="MISSING technical data"):
        TechnicalComplianceFinding(
            finding_id="f-3",
            requirement_id="REQ-TECH-003",
            vendor_id="VND-TEST",
            compliance_state=ComplianceState.COMPLIANT,
            information_status=InformationStatus.MISSING,
            citations=[_sample_citation()],
            confidence=conf,
        )


def test_confirmed_field_requires_citation_and_value() -> None:
    with pytest.raises(ValidationError, match="EvidenceCitation"):
        ObservedField[str](value="40 kA", status=InformationStatus.CONFIRMED, citations=[])

    field = ObservedField[str](
        value="40 kA",
        unit="kA",
        status=InformationStatus.CONFIRMED,
        citations=[_sample_citation()],
    )
    assert field.value == "40 kA"


def test_mandatory_failure_cannot_be_overridden_by_lower_price() -> None:
    conf = ConfidenceScore.from_counts(confirmed=5, cited_items=5, total_items=5)
    with pytest.raises(ValidationError, match="disqualified"):
        VendorDecisionAssessment(
            vendor_id="VND-LOW",
            vendor_name="Budget Vendor",
            normalized_total_price=100000.0,
            mandatory_failures=2,
            disqualified_for_mandatory_non_compliance=False,
            overall_recommendation="RECOMMENDED",
            confidence=conf,
        )

    with pytest.raises(ValidationError, match="cannot receive RECOMMENDED"):
        VendorDecisionAssessment(
            vendor_id="VND-LOW",
            vendor_name="Budget Vendor",
            normalized_total_price=100000.0,
            mandatory_failures=1,
            disqualified_for_mandatory_non_compliance=True,
            price_override_blocked=True,
            overall_recommendation="RECOMMENDED",
            confidence=conf,
        )


def test_bounding_box_and_confidence_score_determinism() -> None:
    with pytest.raises(ValidationError):
        BoundingBox(x0=200.0, y0=10.0, x1=100.0, y1=50.0)

    c1 = ConfidenceScore.from_counts(
        confirmed=3, estimated=1, missing=1, conflicting=0, cited_items=4, total_items=5
    )
    c2 = ConfidenceScore.from_counts(
        confirmed=3, estimated=1, missing=1, conflicting=0, cited_items=4, total_items=5
    )
    assert c1 == c2
    assert 0.0 < c1.score < 1.0
