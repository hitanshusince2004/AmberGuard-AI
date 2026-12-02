"""Deterministic source evidence verification against extracted PDF spans and tables."""

import hashlib
import re
from typing import Iterable, Optional

from app.core.security import sanitize_untrusted_text
from app.schemas.common import BoundingBox, EvidenceCitation
from app.schemas.extraction import ExtractedDocument, ExtractedPage
from app.schemas.verification import (
    EvidenceVerificationRequest,
    EvidenceVerificationResult,
    VerificationOutcome,
)

WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    """Normalize whitespace and dashes deterministically without fabricating content."""
    cleaned = sanitize_untrusted_text(text)
    cleaned = cleaned.replace("\u2013", "-").replace("\u2014", "-").replace("\u00a0", " ")
    return WHITESPACE_RE.sub(" ", cleaned).strip()


def normalize_for_comparison(text: str) -> str:
    """Lowercased normalized text for resilient matching across PDF line wrapping."""
    return normalize_text(text).lower()


def compute_text_sha256(text: str) -> str:
    """Deterministic SHA-256 digest of normalized quoted text."""
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def _bbox_area(b: BoundingBox) -> float:
    return max(0.0, b.x1 - b.x0) * max(0.0, b.y1 - b.y0)


def compute_bbox_overlap(claimed: BoundingBox, actual: BoundingBox) -> tuple[float, float]:
    """Return (iou, overlap_over_claimed) between two bounding boxes."""
    ix0 = max(claimed.x0, actual.x0)
    iy0 = max(claimed.y0, actual.y0)
    ix1 = min(claimed.x1, actual.x1)
    iy1 = min(claimed.y1, actual.y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return 0.0, 0.0

    inter = (ix1 - ix0) * (iy1 - iy0)
    area_claimed = _bbox_area(claimed)
    area_actual = _bbox_area(actual)
    union = area_claimed + area_actual - inter

    iou = (inter / union) if union > 0 else 0.0
    overlap_claimed = (inter / area_claimed) if area_claimed > 0 else 0.0
    overlap_actual = (inter / area_actual) if area_actual > 0 else 0.0
    return round(min(1.0, iou), 4), round(min(1.0, max(iou, min(overlap_claimed, overlap_actual))), 4)


def merge_bboxes(boxes: Iterable[BoundingBox]) -> Optional[BoundingBox]:
    """Compute tight enclosing bounding box over a sequence of boxes."""
    box_list = list(boxes)
    if not box_list:
        return None
    return BoundingBox(
        x0=round(min(b.x0 for b in box_list), 2),
        y0=round(min(b.y0 for b in box_list), 2),
        x1=round(max(b.x1 for b in box_list), 2),
        y1=round(max(b.y1 for b in box_list), 2),
        page_width=box_list[0].page_width,
        page_height=box_list[0].page_height,
    )


def _match_quote_on_page(
    page: ExtractedPage, quote: str
) -> tuple[bool, bool, Optional[BoundingBox]]:
    """Check whether quote exists on page; return (matched, exact_match, matched_bbox)."""
    clean_quote = normalize_text(quote)
    if not clean_quote:
        return False, False, None
    cmp_quote = clean_quote.lower()

    # 1. Single-span match
    for span in page.spans:
        span_norm = normalize_text(span.text)
        if clean_quote in span_norm:
            return True, True, span.bbox
        if cmp_quote in span_norm.lower():
            return True, False, span.bbox

    # 2. Table cell or row match
    for table in page.tables:
        for cell in table.cells:
            cell_norm = normalize_text(cell.text)
            if clean_quote in cell_norm:
                return True, True, cell.bbox or table.bbox
            if cmp_quote in cell_norm.lower():
                return True, False, cell.bbox or table.bbox

        for row_idx, row in enumerate([table.headers, *table.rows]):
            joined_row = normalize_text(" | ".join(c for c in row if c))
            joined_space = normalize_text(" ".join(c for c in row if c))
            if clean_quote in joined_row or clean_quote in joined_space:
                row_boxes = [
                    c.bbox
                    for c in table.cells
                    if c.row_index == row_idx and c.bbox is not None
                ]
                return True, True, merge_bboxes(row_boxes) or table.bbox
            if cmp_quote in joined_row.lower() or cmp_quote in joined_space.lower():
                row_boxes = [
                    c.bbox
                    for c in table.cells
                    if c.row_index == row_idx and c.bbox is not None
                ]
                return True, False, merge_bboxes(row_boxes) or table.bbox

    # 3. Same-line grouped spans or multi-line sliding window across page spans
    lines_by_key: dict[tuple[int, int], list] = {}
    for span in page.spans:
        lines_by_key.setdefault((span.block_no, span.line_no), []).append(span)

    ordered_lines: list[tuple[str, list[BoundingBox]]] = []
    for key in sorted(lines_by_key.keys()):
        line_spans = lines_by_key[key]
        line_str = normalize_text(" ".join(s.text for s in line_spans))
        line_boxes = [s.bbox for s in line_spans]
        if line_str:
            ordered_lines.append((line_str, line_boxes))
            if clean_quote in line_str:
                return True, True, merge_bboxes(line_boxes)
            if cmp_quote in line_str.lower():
                return True, False, merge_bboxes(line_boxes)

    # Multi-line sliding window (up to 6 consecutive lines)
    for start in range(len(ordered_lines)):
        acc_text_parts: list[str] = []
        acc_boxes: list[BoundingBox] = []
        for end in range(start, min(start + 6, len(ordered_lines))):
            acc_text_parts.append(ordered_lines[end][0])
            acc_boxes.extend(ordered_lines[end][1])
            window_text = " ".join(acc_text_parts)
            if clean_quote in window_text:
                return True, True, merge_bboxes(acc_boxes)
            if cmp_quote in window_text.lower():
                return True, False, merge_bboxes(acc_boxes)

    # 4. Page full_text fallback
    full_norm = normalize_text(page.full_text)
    if clean_quote in full_norm:
        return True, True, None
    if cmp_quote in full_norm.lower():
        return True, False, None

    return False, False, None


def _match_quote_in_sheet(sheet, quote: str) -> tuple[bool, bool]:
    """Check whether quote exists in an extracted spreadsheet sheet."""
    clean_quote = normalize_text(quote)
    if not clean_quote:
        return False, False
    cmp_quote = clean_quote.lower()

    all_rows = [sheet.headers, *sheet.rows] if sheet.headers else list(sheet.rows)
    for row in all_rows:
        row_cells = [normalize_text("" if c is None else str(c)) for c in row]
        for cell_txt in row_cells:
            if clean_quote in cell_txt:
                return True, True
            if cmp_quote in cell_txt.lower():
                return True, False
        joined_pipe = normalize_text(" | ".join(c for c in row_cells if c))
        joined_space = normalize_text(" ".join(c for c in row_cells if c))
        if clean_quote in joined_pipe or clean_quote in joined_space:
            return True, True
        if cmp_quote in joined_pipe.lower() or cmp_quote in joined_space.lower():
            return True, False
    return False, False


def verify_citation(
    extracted_doc: ExtractedDocument, request: EvidenceVerificationRequest
) -> EvidenceVerificationResult:
    """Deterministically verify a citation's page/sheet number, quote text, numeric/key claim, and bbox."""
    citation = request.citation

    # Handle spreadsheet documents (1-indexed sheet number mapped to page_number)
    if not extracted_doc.pages and extracted_doc.spreadsheet_sheets:
        if (
            citation.page_number < 1
            or citation.page_number > len(extracted_doc.spreadsheet_sheets)
        ):
            return EvidenceVerificationResult(
                citation_id=citation.citation_id,
                document_id=extracted_doc.document_id,
                outcome=VerificationOutcome.PAGE_OUT_OF_RANGE,
                verified=False,
                text_matched=False,
                exact_text_match=False,
                verification_score=0.0,
                reason=(
                    f"Cited sheet index {citation.page_number} is out of range for workbook "
                    f"with {len(extracted_doc.spreadsheet_sheets)} sheets."
                ),
            )
        target_sheet = extracted_doc.spreadsheet_sheets[citation.page_number - 1]
        s_matched, s_exact = _match_quote_in_sheet(target_sheet, citation.quoted_text)
        if not s_matched:
            for other_idx, other_sheet in enumerate(
                extracted_doc.spreadsheet_sheets, start=1
            ):
                if other_idx == citation.page_number:
                    continue
                o_matched, o_exact = _match_quote_in_sheet(
                    other_sheet, citation.quoted_text
                )
                if o_matched:
                    return EvidenceVerificationResult(
                        citation_id=citation.citation_id,
                        document_id=extracted_doc.document_id,
                        outcome=VerificationOutcome.MISMATCHED_PAGE,
                        verified=False,
                        text_matched=True,
                        exact_text_match=o_exact,
                        matched_page_number=other_idx,
                        verification_score=0.25,
                        reason=(
                            f"Quoted text was not found on sheet {citation.page_number} "
                            f"('{target_sheet.sheet_name}'), but matched on sheet {other_idx} ('{other_sheet.sheet_name}')."
                        ),
                    )
            return EvidenceVerificationResult(
                citation_id=citation.citation_id,
                document_id=extracted_doc.document_id,
                outcome=VerificationOutcome.UNVERIFIED_MISSING_QUOTE,
                verified=False,
                text_matched=False,
                exact_text_match=False,
                verification_score=0.0,
                reason="Quoted text could not be verified anywhere in the extracted spreadsheet.",
            )

        numeric_matched: Optional[bool] = None
        if request.expected_numeric_or_key is not None:
            key_cmp = normalize_for_comparison(request.expected_numeric_or_key)
            numeric_matched = key_cmp in normalize_for_comparison(citation.quoted_text)
            if not numeric_matched:
                return EvidenceVerificationResult(
                    citation_id=citation.citation_id,
                    document_id=extracted_doc.document_id,
                    outcome=VerificationOutcome.UNVERIFIED_MISSING_QUOTE,
                    verified=False,
                    text_matched=True,
                    exact_text_match=s_exact,
                    numeric_or_key_matched=False,
                    matched_page_number=citation.page_number,
                    verification_score=0.35,
                    reason=(
                        f"Quote matched on sheet {citation.page_number}, but expected claim "
                        f"'{request.expected_numeric_or_key}' is absent."
                    ),
                )

        return EvidenceVerificationResult(
            citation_id=citation.citation_id,
            document_id=extracted_doc.document_id,
            outcome=VerificationOutcome.VERIFIED_TEXT_ONLY,
            verified=True,
            text_matched=True,
            exact_text_match=s_exact,
            numeric_or_key_matched=numeric_matched,
            bbox_verified=None,
            matched_page_number=citation.page_number,
            verification_score=0.9 if s_exact else 0.82,
            reason=f"Spreadsheet cell/row verified on sheet '{target_sheet.sheet_name}'.",
        )

    if citation.page_number < 1 or citation.page_number > extracted_doc.page_count:
        return EvidenceVerificationResult(
            citation_id=citation.citation_id,
            document_id=extracted_doc.document_id,
            outcome=VerificationOutcome.PAGE_OUT_OF_RANGE,
            verified=False,
            text_matched=False,
            exact_text_match=False,
            verification_score=0.0,
            reason=(
                f"Cited page {citation.page_number} is out of range for document "
                f"with {extracted_doc.page_count} pages."
            ),
        )

    target_page = extracted_doc.pages[citation.page_number - 1]
    matched, exact, matched_bbox = _match_quote_on_page(target_page, citation.quoted_text)

    if not matched:
        # Check whether quote actually lives on a different page.
        for other_page in extracted_doc.pages:
            if other_page.page_number == citation.page_number:
                continue
            other_matched, other_exact, other_bbox = _match_quote_on_page(
                other_page, citation.quoted_text
            )
            if other_matched:
                return EvidenceVerificationResult(
                    citation_id=citation.citation_id,
                    document_id=extracted_doc.document_id,
                    outcome=VerificationOutcome.MISMATCHED_PAGE,
                    verified=False,
                    text_matched=True,
                    exact_text_match=other_exact,
                    matched_page_number=other_page.page_number,
                    matched_bbox=other_bbox,
                    verification_score=0.25,
                    reason=(
                        f"Quoted text was not found on cited page {citation.page_number}, "
                        f"but matched on page {other_page.page_number}."
                    ),
                )

        return EvidenceVerificationResult(
            citation_id=citation.citation_id,
            document_id=extracted_doc.document_id,
            outcome=VerificationOutcome.UNVERIFIED_MISSING_QUOTE,
            verified=False,
            text_matched=False,
            exact_text_match=False,
            verification_score=0.0,
            reason="Quoted text could not be verified anywhere in the extracted document.",
        )

    # Check optional numeric/key claim containment inside the verified quote.
    numeric_matched: Optional[bool] = None
    if request.expected_numeric_or_key is not None:
        key_cmp = normalize_for_comparison(request.expected_numeric_or_key)
        quote_cmp = normalize_for_comparison(citation.quoted_text)
        numeric_matched = key_cmp in quote_cmp
        if not numeric_matched:
            return EvidenceVerificationResult(
                citation_id=citation.citation_id,
                document_id=extracted_doc.document_id,
                outcome=VerificationOutcome.UNVERIFIED_MISSING_QUOTE,
                verified=False,
                text_matched=True,
                exact_text_match=exact,
                numeric_or_key_matched=False,
                matched_page_number=citation.page_number,
                matched_bbox=matched_bbox,
                verification_score=0.35,
                reason=(
                    f"Quote matched on page {citation.page_number}, but expected claim "
                    f"'{request.expected_numeric_or_key}' is absent from the quoted text."
                ),
            )

    # Check bounding box grounding if citation includes a bbox.
    if citation.bbox is not None and matched_bbox is not None:
        iou, overlap_score = compute_bbox_overlap(citation.bbox, matched_bbox)
        # Reject huge whole-page boxes claiming specific spans.
        claimed_area = _bbox_area(citation.bbox)
        page_area = (target_page.width * target_page.height) or 1.0
        oversized_box = (claimed_area / page_area) > 0.65 and iou < 0.25

        if oversized_box or overlap_score < 0.35:
            return EvidenceVerificationResult(
                citation_id=citation.citation_id,
                document_id=extracted_doc.document_id,
                outcome=VerificationOutcome.BBOX_MISMATCH,
                verified=False,
                text_matched=True,
                exact_text_match=exact,
                numeric_or_key_matched=numeric_matched,
                bbox_verified=False,
                bbox_overlap_ratio=overlap_score,
                matched_page_number=citation.page_number,
                matched_bbox=matched_bbox,
                verification_score=0.45,
                reason=(
                    f"Text matched on page {citation.page_number}, but bounding box "
                    f"overlap ({overlap_score:.2f}) failed spatial grounding check."
                ),
            )

        score = 1.0 if exact else 0.92
        return EvidenceVerificationResult(
            citation_id=citation.citation_id,
            document_id=extracted_doc.document_id,
            outcome=VerificationOutcome.VERIFIED,
            verified=True,
            text_matched=True,
            exact_text_match=exact,
            numeric_or_key_matched=numeric_matched,
            bbox_verified=True,
            bbox_overlap_ratio=overlap_score,
            matched_page_number=citation.page_number,
            matched_bbox=matched_bbox,
            verification_score=score,
            reason="Citation text, page number, and bounding box verified against source PDF.",
        )

    score = 0.85 if exact else 0.78
    return EvidenceVerificationResult(
        citation_id=citation.citation_id,
        document_id=extracted_doc.document_id,
        outcome=VerificationOutcome.VERIFIED_TEXT_ONLY,
        verified=True,
        text_matched=True,
        exact_text_match=exact,
        numeric_or_key_matched=numeric_matched,
        bbox_verified=None,
        matched_page_number=citation.page_number,
        matched_bbox=matched_bbox,
        verification_score=score,
        reason=(
            "Citation text and page number verified; bounding box resolved from extracted source."
        ),
    )


def locate_citations_in_document(
    extracted_doc: ExtractedDocument,
    query_text: str,
    document_name: str | None = None,
    section_or_table: str | None = None,
) -> list[EvidenceCitation]:
    """Deterministically locate matching evidence citations with measured bboxes in a PDF."""
    results: list[EvidenceCitation] = []
    doc_name = document_name or extracted_doc.filename

    if not extracted_doc.pages and extracted_doc.spreadsheet_sheets:
        for sheet_idx, sheet in enumerate(extracted_doc.spreadsheet_sheets, start=1):
            s_matched, s_exact = _match_quote_in_sheet(sheet, query_text)
            if not s_matched:
                continue
            results.append(
                EvidenceCitation(
                    citation_id=f"cit_{extracted_doc.document_id}_s{sheet_idx}_{len(results) + 1}",
                    document_id=extracted_doc.document_id,
                    document_name=doc_name,
                    page_number=sheet_idx,
                    bbox=None,
                    quoted_text=normalize_text(query_text),
                    section_or_table=section_or_table or f"Sheet: {sheet.sheet_name}",
                    extraction_source="openpyxl",
                    text_sha256=compute_text_sha256(query_text),
                    verified=True,
                    verification_score=0.9 if s_exact else 0.82,
                )
            )
        return results

    for page in extracted_doc.pages:
        matched, exact, bbox = _match_quote_on_page(page, query_text)
        if not matched:
            continue
        results.append(
            EvidenceCitation(
                citation_id=f"cit_{extracted_doc.document_id}_p{page.page_number}_{len(results) + 1}",
                document_id=extracted_doc.document_id,
                document_name=doc_name,
                page_number=page.page_number,
                bbox=bbox,
                quoted_text=normalize_text(query_text),
                section_or_table=section_or_table,
                extraction_source="pdfplumber"
                if any(
                    normalize_for_comparison(query_text) in normalize_for_comparison(c.text)
                    for t in page.tables
                    for c in t.cells
                )
                else "pymupdf",
                text_sha256=compute_text_sha256(query_text),
                verified=True,
                verification_score=1.0 if exact and bbox else (0.9 if bbox else 0.8),
            )
        )
    return results
