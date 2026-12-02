"""Deterministic source evidence verification tests against ground-truth probes."""

import hashlib
import json
from pathlib import Path

from app.schemas.common import BoundingBox, EvidenceCitation
from app.schemas.verification import EvidenceVerificationRequest, VerificationOutcome
from app.services.evidence_verifier import verify_citation
from app.services.pdf_extractor import extract_pdf_document

REPO_ROOT = Path(__file__).resolve().parents[2]
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"


def test_positive_ground_truth_citations_verify_with_bboxes() -> None:
    checks = json.loads(
        (GROUND_TRUTH_DIR / "expected_evidence_checks.json").read_text(encoding="utf-8")
    )
    assert len(checks["positive_checks"]) >= 6

    for probe in checks["positive_checks"]:
        pdf_path = REPO_ROOT / probe["relative_pdf_path"]
        sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        citation = EvidenceCitation.model_validate(probe["citation"])
        extracted = extract_pdf_document(pdf_path, citation.document_id, sha)

        result = verify_citation(
            extracted,
            EvidenceVerificationRequest(
                document_id=citation.document_id,
                citation=citation,
                expected_numeric_or_key=probe["expected_numeric_or_key"],
            ),
        )
        assert result.verified is True
        assert result.outcome == VerificationOutcome.VERIFIED
        assert result.bbox_verified is True
        assert result.numeric_or_key_matched is True
        assert result.verification_score >= 0.9


def test_negative_citations_rejected_deterministically() -> None:
    checks = json.loads(
        (GROUND_TRUTH_DIR / "expected_evidence_checks.json").read_text(encoding="utf-8")
    )

    # 1. Fabricated quote & wrong page from ground-truth negative cases
    for neg in checks["negative_checks"]:
        pdf_path = REPO_ROOT / neg["relative_pdf_path"]
        sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        extracted = extract_pdf_document(pdf_path, neg["probe_id"], sha)
        cit = EvidenceCitation(
            citation_id=neg["probe_id"],
            document_id=neg["probe_id"],
            document_name=pdf_path.name,
            page_number=neg["page_number"],
            quoted_text=neg["quoted_text"],
        )
        res = verify_citation(
            extracted,
            EvidenceVerificationRequest(document_id=neg["probe_id"], citation=cit),
        )
        assert res.verified is False
        assert res.outcome.value == neg["expected_outcome"]

    # 2. Wrong bounding box & whole-page bounding box & numeric claim mismatch
    first_pos = checks["positive_checks"][0]
    pdf_path = REPO_ROOT / first_pos["relative_pdf_path"]
    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    valid_cit = EvidenceCitation.model_validate(first_pos["citation"])
    extracted = extract_pdf_document(pdf_path, valid_cit.document_id, sha)

    bad_bbox_cit = valid_cit.model_copy(
        update={
            "bbox": BoundingBox(
                x0=500.0, y0=700.0, x1=590.0, y1=760.0, page_width=612.0, page_height=792.0
            )
        }
    )
    res_bad_bbox = verify_citation(
        extracted,
        EvidenceVerificationRequest(document_id=valid_cit.document_id, citation=bad_bbox_cit),
    )
    assert res_bad_bbox.verified is False
    assert res_bad_bbox.outcome == VerificationOutcome.BBOX_MISMATCH

    whole_page_cit = valid_cit.model_copy(
        update={
            "bbox": BoundingBox(
                x0=0.0, y0=0.0, x1=612.0, y1=792.0, page_width=612.0, page_height=792.0
            )
        }
    )
    res_whole_page = verify_citation(
        extracted,
        EvidenceVerificationRequest(document_id=valid_cit.document_id, citation=whole_page_cit),
    )
    assert res_whole_page.verified is False
    assert res_whole_page.outcome == VerificationOutcome.BBOX_MISMATCH

    res_num_mismatch = verify_citation(
        extracted,
        EvidenceVerificationRequest(
            document_id=valid_cit.document_id,
            citation=valid_cit,
            expected_numeric_or_key="1,999,000.00",
        ),
    )
    assert res_num_mismatch.verified is False
    assert res_num_mismatch.numeric_or_key_matched is False
