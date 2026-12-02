"""Phase 2 Bid Intelligence Agent: RFQ-vs-Bid comparison, hidden cost detection,
deterministic cost normalization, and evidence-backed confidence scoring.

Mandatory rules enforced:
- Never hardcode results based on vendor names or IDs.
- Never invent missing prices or citations.
- Distinguish CONFIRMED, ESTIMATED, and UNKNOWN/MISSING/CONFLICTING costs.
- Perform all cost normalization and arithmetic checks deterministically in Python.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Optional
import uuid

from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.agent import AgentFinding, AgentName, AgentResult
from app.schemas.bid_intelligence import (
    BidIntelligenceReport,
    BidVendorEvaluation,
    BOQComparisonRow,
    CostClassification,
    HiddenCostItem,
    HumanReviewAlert,
    PriceConflictAlert,
    RFQCommercialBaseline,
    RFQLineRequirement,
)
from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    DocumentType,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.vendor import QuotationLineItem
from app.services.bid_extractor import (
    StructuredQuotationDraft,
    extract_quotation_structured,
    parse_rfq_baseline,
)
from app.services.evidence_verifier import normalize_for_comparison
from app.services.storage import (
    get_document_record,
    list_documents,
    list_human_review_decisions,
    load_extracted_document,
    save_bid_analysis_run,
)
from app.schemas.decision import HumanReviewDecisionRecord

TOKEN_RE = re.compile(r"[a-z0-9]+")


def _token_set(text: str) -> set[str]:
    stop = {"and", "or", "for", "the", "with", "of", "in", "on", "to", "a", "lot", "unit", "lineup"}
    return {t for t in TOKEN_RE.findall(normalize_for_comparison(text)) if t not in stop and len(t) > 1}


def _match_boq_line(
    rfq_item: RFQLineRequirement,
    vendor_lines: list[QuotationLineItem],
    used_indices: set[int],
) -> Optional[tuple[int, QuotationLineItem]]:
    """Deterministically match an RFQ BOQ requirement to a vendor line item."""
    # 1. Exact item_code match
    if rfq_item.item_code:
        rfq_code = normalize_for_comparison(rfq_item.item_code)
        for idx, vl in enumerate(vendor_lines):
            if idx in used_indices:
                continue
            if vl.item_code and normalize_for_comparison(vl.item_code) == rfq_code:
                return idx, vl

    # 2. Exact line_number match paired with shared description tokens
    rfq_tokens = _token_set(rfq_item.description)
    for idx, vl in enumerate(vendor_lines):
        if idx in used_indices:
            continue
        if normalize_for_comparison(vl.line_number) == normalize_for_comparison(rfq_item.line_number):
            v_tokens = _token_set(vl.description)
            if not rfq_tokens or not v_tokens or len(rfq_tokens & v_tokens) >= 1:
                return idx, vl

    # 3. Best Jaccard token overlap for unseen formats with renumbered lines
    best_idx: Optional[int] = None
    best_score = 0.0
    for idx, vl in enumerate(vendor_lines):
        if idx in used_indices:
            continue
        v_tokens = _token_set(vl.description)
        if not rfq_tokens or not v_tokens:
            continue
        union = rfq_tokens | v_tokens
        jaccard = len(rfq_tokens & v_tokens) / len(union)
        if jaccard > best_score:
            best_score = jaccard
            best_idx = idx
    if best_idx is not None and best_score >= 0.30:
        return best_idx, vendor_lines[best_idx]
    return None


def _compare_vendor_to_rfq(
    draft: StructuredQuotationDraft,
    rfq: Optional[RFQCommercialBaseline],
) -> tuple[
    list[BOQComparisonRow],
    list[str],
    list[HiddenCostItem],
    list[PriceConflictAlert],
]:
    """Compare vendor quotation against RFQ BOQ and commercial baseline."""
    boq_rows: list[BOQComparisonRow] = []
    missing_boq_items: list[str] = []
    extra_hidden: list[HiddenCostItem] = list(draft.hidden_costs)
    extra_conflicts: list[PriceConflictAlert] = list(draft.conflicts)

    # Check per-line arithmetic consistency and detect duplicate line items
    seen_codes: dict[str, QuotationLineItem] = {}
    seen_desc_prices: dict[tuple[str, Optional[float]], QuotationLineItem] = {}
    for li_idx, li in enumerate(draft.line_items, start=1):
        if (
            li.quantity is not None
            and li.unit_price is not None
            and li.extended_price is not None
            and li.quantity > 0
        ):
            expected_ext = round(li.quantity * li.unit_price, 2)
            if abs(expected_ext - li.extended_price) > 1.0:
                extra_conflicts.append(
                    PriceConflictAlert(
                        conflict_id=f"conf_line_math_{li.line_number}",
                        topic=f"Line {li.line_number} Arithmetic Mismatch",
                        summary=(
                            f"Line {li.line_number} ({li.description}): {li.quantity} x "
                            f"{draft.currency} {li.unit_price:,.2f} = {expected_ext:,.2f}, "
                            f"but quotation states {li.extended_price:,.2f}."
                        ),
                        severity=RiskSeverity.HIGH,
                        citations=li.citations,
                    )
                )

        norm_code = normalize_for_comparison(li.item_code) if li.item_code else ""
        norm_desc = normalize_for_comparison(li.description)
        dup_of: Optional[QuotationLineItem] = None
        if norm_code and norm_code in seen_codes:
            dup_of = seen_codes[norm_code]
        elif norm_desc and (norm_desc, li.extended_price) in seen_desc_prices:
            dup_of = seen_desc_prices[(norm_desc, li.extended_price)]

        if dup_of is not None:
            extra_conflicts.append(
                PriceConflictAlert(
                    conflict_id=f"conf_dup_line_{li_idx}",
                    topic="Duplicate Line Item Detected",
                    summary=(
                        f"Line {li.line_number} ({li.description}) duplicates Line {dup_of.line_number} "
                        f"({dup_of.item_code or dup_of.description}); potential double-billing requires clarification."
                    ),
                    severity=RiskSeverity.HIGH,
                    citations=(dup_of.citations + li.citations)[:3],
                )
            )
        else:
            if norm_code:
                seen_codes[norm_code] = li
            if norm_desc:
                seen_desc_prices[(norm_desc, li.extended_price)] = li

    if rfq is not None:
        used_indices: set[int] = set()
        for rfq_item in rfq.boq_items:
            matched = _match_boq_line(rfq_item, draft.line_items, used_indices)
            if matched is None:
                missing_label = f"Line {rfq_item.line_number}: {rfq_item.description}"
                missing_boq_items.append(missing_label)
                boq_rows.append(
                    BOQComparisonRow(
                        rfq_line_number=rfq_item.line_number,
                        rfq_item_code=rfq_item.item_code,
                        rfq_description=rfq_item.description,
                        rfq_quantity=rfq_item.quantity,
                        rfq_unit=rfq_item.unit,
                        status=InformationStatus.MISSING,
                        cost_classification=CostClassification.UNKNOWN,
                        notes="RFQ line item not found in vendor quotation.",
                        citations=rfq_item.citations,
                    )
                )
                extra_hidden.append(
                    HiddenCostItem(
                        item_id=f"hc_missing_boq_{rfq_item.line_number}",
                        category="excluded_scope",
                        title=f"Missing RFQ BOQ Line {rfq_item.line_number}",
                        description=f"Vendor quotation omits required item: {rfq_item.description}",
                        cost_classification=CostClassification.UNKNOWN,
                        estimated_amount=None,
                        currency=draft.currency,
                        included_in_normalized_total=False,
                        severity=RiskSeverity.HIGH,
                        flag_for_human_review=True,
                        citations=rfq_item.citations,
                    )
                )
                continue

            v_idx, vl = matched
            used_indices.add(v_idx)

            qty_match: Optional[bool] = None
            if rfq_item.quantity is not None and vl.quantity is not None:
                qty_match = abs(rfq_item.quantity - vl.quantity) < 1e-6

            if vl.status == InformationStatus.MISSING:
                row_status = InformationStatus.MISSING
                cost_cls = CostClassification.UNKNOWN
                note = vl.exclusion_or_note or "Line item present without confirmed price."
            elif vl.status == InformationStatus.ESTIMATED:
                row_status = InformationStatus.ESTIMATED
                cost_cls = CostClassification.ESTIMATED
                note = vl.exclusion_or_note
            elif qty_match is False:
                row_status = InformationStatus.CONFLICTING
                cost_cls = CostClassification.ESTIMATED
                note = f"Quantity mismatch: RFQ requires {rfq_item.quantity}, vendor quoted {vl.quantity}."
                extra_conflicts.append(
                    PriceConflictAlert(
                        conflict_id=f"conf_qty_{rfq_item.line_number}",
                        topic=f"BOQ Line {rfq_item.line_number} Quantity Mismatch",
                        summary=note,
                        severity=RiskSeverity.HIGH,
                        citations=vl.citations,
                    )
                )
            else:
                row_status = InformationStatus.CONFIRMED
                cost_cls = CostClassification.CONFIRMED
                note = vl.exclusion_or_note

            boq_rows.append(
                BOQComparisonRow(
                    rfq_line_number=rfq_item.line_number,
                    rfq_item_code=rfq_item.item_code,
                    rfq_description=rfq_item.description,
                    rfq_quantity=rfq_item.quantity,
                    rfq_unit=rfq_item.unit,
                    vendor_line_number=vl.line_number,
                    vendor_description=vl.description,
                    vendor_quantity=vl.quantity,
                    vendor_unit_price=vl.unit_price,
                    vendor_extended_price=vl.extended_price,
                    quantity_match=qty_match,
                    status=row_status,
                    cost_classification=cost_cls,
                    notes=note,
                    citations=vl.citations or rfq_item.citations,
                )
            )

        # Currency mismatch check
        if draft.currency != rfq.currency:
            extra_conflicts.append(
                PriceConflictAlert(
                    conflict_id="conf_currency_mismatch",
                    topic="Currency Mismatch vs RFQ",
                    summary=f"Vendor quoted in {draft.currency} while RFQ specifies {rfq.currency}; FX conversion not invented.",
                    severity=RiskSeverity.HIGH,
                    citations=draft.citations[:1],
                )
            )

        # Commercial term alignment checks
        if rfq.required_incoterms and draft.incoterms:
            if not draft.incoterms.upper().startswith(rfq.required_incoterms.upper()):
                if not any(hc.category == "freight_incoterms" for hc in extra_hidden):
                    extra_hidden.append(
                        HiddenCostItem(
                            item_id="hc_rfq_incoterm_gap",
                            category="freight_incoterms",
                            title=f"Incoterms Deviation ({draft.incoterms} vs {rfq.required_incoterms})",
                            description=f"RFQ requires {rfq.required_incoterms}; vendor quoted {draft.incoterms} without site freight cost.",
                            cost_classification=CostClassification.UNKNOWN,
                            estimated_amount=None,
                            currency=draft.currency,
                            included_in_normalized_total=False,
                            severity=RiskSeverity.HIGH,
                            flag_for_human_review=True,
                            citations=draft.citations[:1],
                        )
                    )
        if rfq.require_bank_guarantee and draft.has_bank_guarantee is False:
            extra_conflicts.append(
                PriceConflictAlert(
                    conflict_id="conf_missing_bank_guarantee",
                    topic="Advance Payment Without Bank Guarantee",
                    summary="RFQ requires Bank Guarantee on advance payment; quotation states no BG offered.",
                    severity=RiskSeverity.MEDIUM,
                    citations=[
                        c
                        for ct in draft.commercial_terms
                        if "payment" in ct.term_name.lower()
                        for c in ct.citations
                    ][:1],
                )
            )
        if (
            rfq.min_warranty_months is not None
            and draft.warranty_months is not None
            and draft.warranty_months < rfq.min_warranty_months
        ):
            extra_conflicts.append(
                PriceConflictAlert(
                    conflict_id="conf_short_warranty",
                    topic="Warranty Below RFQ Minimum",
                    summary=f"Quoted {draft.warranty_months} months vs RFQ minimum {rfq.min_warranty_months} months.",
                    severity=RiskSeverity.HIGH,
                    citations=draft.citations[:1],
                )
            )

    return boq_rows, missing_boq_items, extra_hidden, extra_conflicts


def _evaluate_single_vendor(
    draft: StructuredQuotationDraft,
    rfq: Optional[RFQCommercialBaseline],
    applied_reviews: Optional[list[HumanReviewDecisionRecord]] = None,
) -> tuple[BidVendorEvaluation, list[HumanReviewAlert]]:
    """Run deterministic cost normalization, epistemic counting, and alert generation."""
    boq_rows, missing_boq_items, hidden_costs, conflicts = _compare_vendor_to_rfq(
        draft, rfq
    )

    vendor_bid_reviews = [
        r
        for r in (applied_reviews or [])
        if r.vendor_id == draft.vendor_id and r.target_type == "BID_COST_ADJUSTMENT"
    ]
    for rev in vendor_bid_reviews:
        val_raw = rev.corrected_value_json.get("corrected_numeric_value")
        if val_raw is None:
            continue
        corrected_amt = round(float(val_raw), 2)
        rev_cits = rev.supporting_evidence
        matched_hc = next(
            (hc for hc in hidden_costs if hc.item_id == rev.target_key), None
        )
        if matched_hc is not None:
            orig_label = (
                f"{matched_hc.currency} {matched_hc.estimated_amount:,.2f}"
                if matched_hc.estimated_amount is not None
                else "UNKNOWN"
            )
            matched_hc.estimated_amount = corrected_amt
            matched_hc.cost_classification = CostClassification.ESTIMATED
            matched_hc.included_in_normalized_total = True
            matched_hc.flag_for_human_review = False
            matched_hc.severity = RiskSeverity.LOW
            matched_hc.description = (
                f"{matched_hc.description} "
                f"[Original: {orig_label}; Verified Review {rev.review_id}: {rev.reason}]"
            )
            if rev_cits:
                matched_hc.citations = (matched_hc.citations + rev_cits)[:5]
        elif rev.target_key != "confirmed_base_cost":
            hidden_costs.append(
                HiddenCostItem(
                    item_id=f"rev_{rev.review_id}",
                    category="verified_review_adjustment",
                    title=f"Reviewer Quantified Adjustment ({rev.target_key})",
                    description=(
                        f"Reviewer verified cost adjustment (Original: UNKNOWN; "
                        f"Review {rev.review_id}): {rev.reason}"
                    ),
                    cost_classification=CostClassification.ESTIMATED,
                    estimated_amount=corrected_amt,
                    currency=rev.corrected_value_json.get("currency") or draft.currency,
                    included_in_normalized_total=True,
                    severity=RiskSeverity.LOW,
                    flag_for_human_review=False,
                    citations=rev_cits,
                )
            )

    # Deterministic arithmetic line sum
    priced_values = [
        li.extended_price
        for li in draft.line_items
        if li.extended_price is not None and li.status == InformationStatus.CONFIRMED
    ]
    arithmetic_line_sum = round(sum(priced_values), 2) if priced_values else None

    confirmed_base_cost = (
        arithmetic_line_sum
        if arithmetic_line_sum is not None
        else draft.quoted_headline_total
    )

    arithmetic_consistent: Optional[bool] = None
    arithmetic_delta: Optional[float] = None
    if draft.quoted_headline_total is not None and arithmetic_line_sum is not None:
        arithmetic_delta = round(draft.quoted_headline_total - arithmetic_line_sum, 2)
        arithmetic_consistent = abs(arithmetic_delta) <= 1.0
        if not arithmetic_consistent:
            conflicts.append(
                PriceConflictAlert(
                    conflict_id="conf_sum_mismatch",
                    topic="Line-Item Sum vs Headline Total Mismatch",
                    summary=(
                        f"Confirmed line items sum to {draft.currency} {arithmetic_line_sum:,.2f}, "
                        f"differing from quoted headline total {draft.currency} {draft.quoted_headline_total:,.2f} "
                        f"(delta {arithmetic_delta:+,.2f})."
                    ),
                    severity=RiskSeverity.HIGH,
                    citations=draft.citations[:2],
                )
            )
            hidden_costs.append(
                HiddenCostItem(
                    item_id="hc_arith_delta",
                    category="arithmetic_discrepancy",
                    title="Unexplained Arithmetic Discrepancy",
                    description=f"Headline total differs from line-item sum by {draft.currency} {arithmetic_delta:+,.2f}.",
                    cost_classification=CostClassification.UNKNOWN,
                    estimated_amount=None,
                    currency=draft.currency,
                    included_in_normalized_total=False,
                    severity=RiskSeverity.HIGH,
                    flag_for_human_review=True,
                    citations=draft.citations[:1],
                )
            )

    estimated_adjustments_total = round(
        sum(
            hc.estimated_amount
            for hc in hidden_costs
            if hc.cost_classification == CostClassification.ESTIMATED
            and hc.estimated_amount is not None
            and hc.included_in_normalized_total
        ),
        2,
    )
    optional_adders_total = round(
        sum(
            hc.estimated_amount
            for hc in hidden_costs
            if hc.cost_classification == CostClassification.ESTIMATED
            and hc.estimated_amount is not None
            and not hc.included_in_normalized_total
        ),
        2,
    )
    unknown_cost_item_count = sum(
        1 for hc in hidden_costs if hc.cost_classification == CostClassification.UNKNOWN
    )
    has_unquantified_unknown_costs = unknown_cost_item_count > 0

    normalized_total = (
        round(confirmed_base_cost + estimated_adjustments_total, 2)
        if confirmed_base_cost is not None
        else None
    )

    # Epistemic completeness status
    if confirmed_base_cost is None:
        cost_completeness = InformationStatus.MISSING
    elif conflicts or arithmetic_consistent is False:
        cost_completeness = InformationStatus.CONFLICTING
    elif estimated_adjustments_total > 0 or has_unquantified_unknown_costs or missing_boq_items:
        cost_completeness = InformationStatus.ESTIMATED
    else:
        cost_completeness = InformationStatus.CONFIRMED

    # Count epistemic fields deterministically for ConfidenceScore
    confirmed_cnt = 0
    estimated_cnt = 0
    missing_cnt = 0
    conflicting_cnt = 0
    cited_cnt = 0
    total_cnt = 0

    def _tally(status: InformationStatus, has_cit: bool) -> None:
        nonlocal confirmed_cnt, estimated_cnt, missing_cnt, conflicting_cnt, cited_cnt, total_cnt
        total_cnt += 1
        if has_cit:
            cited_cnt += 1
        if status == InformationStatus.CONFIRMED:
            confirmed_cnt += 1
        elif status == InformationStatus.ESTIMATED:
            estimated_cnt += 1
        elif status == InformationStatus.CONFLICTING:
            conflicting_cnt += 1
        else:
            missing_cnt += 1

    _tally(
        cost_completeness,
        bool(draft.citations),
    )
    _tally(draft.incoterms_status, draft.incoterms is not None and bool(draft.citations))
    _tally(
        InformationStatus.CONFIRMED if draft.payment_terms else InformationStatus.MISSING,
        draft.payment_terms is not None,
    )
    _tally(draft.warranty_status, draft.warranty_months is not None or draft.warranty_status == InformationStatus.CONFLICTING)
    _tally(
        InformationStatus.CONFIRMED if draft.bid_validity_days is not None else InformationStatus.MISSING,
        draft.bid_validity_days is not None,
    )
    _tally(draft.delivery_status, draft.delivery_lead_time_weeks is not None)

    for row in boq_rows:
        _tally(row.status, bool(row.citations))

    confidence = ConfidenceScore.from_counts(
        confirmed=confirmed_cnt,
        estimated=estimated_cnt,
        missing=missing_cnt,
        conflicting=conflicting_cnt,
        cited_items=cited_cnt,
        total_items=total_cnt,
        basis="deterministic_bid_evidence_weighted",
    )

    # Determine Human Review Alerts deterministically
    review_reasons: list[str] = []
    alerts: list[HumanReviewAlert] = []

    if conflicts:
        for cf in conflicts:
            review_reasons.append(cf.topic)
            alerts.append(
                HumanReviewAlert(
                    alert_id=f"hr_{draft.vendor_id}_{cf.conflict_id}",
                    vendor_id=draft.vendor_id,
                    vendor_name=draft.vendor_name,
                    severity=cf.severity,
                    reason=f"{cf.topic}: {cf.summary}",
                    recommended_action="Issue commercial clarification to vendor before bid normalization sign-off.",
                    citations=cf.citations,
                )
            )
    if unknown_cost_item_count > 0:
        reason = f"{unknown_cost_item_count} cost item(s) could not be quantified from quotation documents (UNKNOWN cost)."
        review_reasons.append(reason)
        unknown_cits = [
            c
            for hc in hidden_costs
            if hc.cost_classification == CostClassification.UNKNOWN
            for c in hc.citations
        ]
        alerts.append(
            HumanReviewAlert(
                alert_id=f"hr_{draft.vendor_id}_unknown_costs",
                vendor_id=draft.vendor_id,
                vendor_name=draft.vendor_name,
                severity=RiskSeverity.HIGH,
                reason=reason,
                recommended_action="Request firm itemized pricing for unpriced/missing BOQ or excluded items.",
                citations=unknown_cits[:3],
            )
        )
    if estimated_adjustments_total > 0:
        reason = (
            f"Normalized total includes {draft.currency} {estimated_adjustments_total:,.2f} "
            "in vendor-estimated adjustments (freight, excluded FAT, or riders)."
        )
        review_reasons.append(reason)
        est_cits = [
            c
            for hc in hidden_costs
            if hc.cost_classification == CostClassification.ESTIMATED
            and hc.included_in_normalized_total
            for c in hc.citations
        ]
        alerts.append(
            HumanReviewAlert(
                alert_id=f"hr_{draft.vendor_id}_estimated_adj",
                vendor_id=draft.vendor_id,
                vendor_name=draft.vendor_name,
                severity=RiskSeverity.MEDIUM,
                reason=reason,
                recommended_action="Convert vendor cost estimates into firm fixed-price addenda before award.",
                citations=est_cits[:3],
            )
        )
    if confidence.score < 0.80 and not review_reasons:
        reason = f"Bid extraction confidence score ({confidence.score:.2f}) is below 0.80 threshold."
        review_reasons.append(reason)
        alerts.append(
            HumanReviewAlert(
                alert_id=f"hr_{draft.vendor_id}_low_conf",
                vendor_id=draft.vendor_id,
                vendor_name=draft.vendor_name,
                severity=RiskSeverity.MEDIUM,
                reason=reason,
                recommended_action="Verify missing commercial fields manually against source PDF/XLSX.",
                citations=draft.citations[:2],
            )
        )

    flag_for_human_review = bool(review_reasons)

    evaluation = BidVendorEvaluation(
        vendor_id=draft.vendor_id,
        vendor_name=draft.vendor_name,
        quotation_document_id=draft.document_id,
        quotation_filename=draft.filename,
        extraction_method=draft.extraction_method,
        currency=draft.currency,
        quoted_headline_total=draft.quoted_headline_total,
        confirmed_base_cost=confirmed_base_cost,
        arithmetic_line_sum=arithmetic_line_sum,
        arithmetic_consistent=arithmetic_consistent,
        arithmetic_delta=arithmetic_delta,
        estimated_adjustments_total=estimated_adjustments_total,
        optional_adders_total=optional_adders_total,
        normalized_total_known_and_estimated=normalized_total,
        unknown_cost_item_count=unknown_cost_item_count,
        has_unquantified_unknown_costs=has_unquantified_unknown_costs,
        cost_completeness_status=cost_completeness,
        incoterms=draft.incoterms,
        incoterms_status=draft.incoterms_status,
        payment_terms=draft.payment_terms,
        advance_payment_pct=draft.advance_payment_pct,
        warranty_months=draft.warranty_months,
        warranty_status=draft.warranty_status,
        bid_validity_days=draft.bid_validity_days,
        delivery_lead_time_weeks=draft.delivery_lead_time_weeks,
        delivery_status=draft.delivery_status,
        inclusions=draft.inclusions,
        exclusions=draft.exclusions,
        line_items=draft.line_items,
        commercial_terms=draft.commercial_terms,
        boq_comparison=boq_rows,
        hidden_costs=hidden_costs,
        conflicts=conflicts,
        missing_boq_items=missing_boq_items,
        flag_for_human_review=flag_for_human_review,
        human_review_reasons=review_reasons,
        confidence=confidence,
        citations=draft.citations,
    )
    return evaluation, alerts


def run_bid_intelligence_agent(
    *,
    settings: Settings,
    project_id: str,
    rfq_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
    use_llm_if_configured: bool = True,
) -> BidIntelligenceReport:
    """Execute the Bid Intelligence Agent for a project and persist validated output."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    project_docs = list_documents(settings, project_id=safe_project_id, active_only=True)
    applied_reviews = list_human_review_decisions(
        settings, safe_project_id, applied_only=True
    )

    # Resolve RFQ baseline (if available)
    rfq_doc_record = None
    if rfq_document_id:
        rfq_doc_record = get_document_record(settings, rfq_document_id)
        if not rfq_doc_record or rfq_doc_record.project_id != safe_project_id:
            raise SecurityValidationError(
                f"RFQ document '{rfq_document_id}' not found in project '{safe_project_id}'.",
                status_code=404,
            )
    else:
        rfq_candidates = [d for d in project_docs if d.document_type == DocumentType.RFQ]
        rfq_doc_record = rfq_candidates[0] if rfq_candidates else None

    rfq_baseline: Optional[RFQCommercialBaseline] = None
    if rfq_doc_record:
        rfq_extracted = load_extracted_document(settings, rfq_doc_record.document_id)
        if rfq_extracted:
            rfq_baseline = parse_rfq_baseline(rfq_extracted)

    # Resolve quotation documents
    if quotation_document_ids:
        quote_records = []
        for qid in quotation_document_ids:
            rec = get_document_record(settings, qid)
            if not rec or rec.project_id != safe_project_id:
                raise SecurityValidationError(
                    f"Quotation document '{qid}' not found in project '{safe_project_id}'.",
                    status_code=404,
                )
            quote_records.append(rec)
    else:
        quote_records = [
            d
            for d in project_docs
            if d.document_type == DocumentType.VENDOR_QUOTATION
        ]

    if not quote_records:
        raise SecurityValidationError(
            f"No VENDOR_QUOTATION documents found for project '{safe_project_id}'.",
            status_code=400,
        )

    vendor_evals: list[BidVendorEvaluation] = []
    all_alerts: list[HumanReviewAlert] = []
    if rfq_baseline is None:
        all_alerts.append(
            HumanReviewAlert(
                alert_id="hr_missing_rfq",
                vendor_id="PROJECT",
                vendor_name="Project Baseline",
                severity=RiskSeverity.MEDIUM,
                reason="No RFQ document uploaded for project; BOQ completeness comparison could not be executed.",
                recommended_action="Upload an RFQ PDF or XLSX document and re-run Bid Intelligence analysis.",
                citations=[],
            )
        )

    for rec in quote_records:
        extracted_q = load_extracted_document(settings, rec.document_id)
        if not extracted_q:
            raise SecurityValidationError(
                f"Extracted artifact missing for document '{rec.document_id}'.",
                status_code=404,
            )
        draft = extract_quotation_structured(
            extracted_q,
            rec,
            settings,
            use_llm_if_configured=use_llm_if_configured,
        )
        v_eval, v_alerts = _evaluate_single_vendor(draft, rfq_baseline, applied_reviews)
        vendor_evals.append(v_eval)
        all_alerts.extend(v_alerts)

    # Sort deterministically by normalized cost (None placed last)
    vendor_evals.sort(
        key=lambda v: (
            v.normalized_total_known_and_estimated is None,
            v.normalized_total_known_and_estimated or 0.0,
            v.vendor_name,
        )
    )

    with_headline = [v for v in vendor_evals if v.quoted_headline_total is not None]
    lowest_headline_id = (
        min(with_headline, key=lambda v: v.quoted_headline_total or 0.0).vendor_id
        if with_headline
        else None
    )
    with_norm = [
        v for v in vendor_evals if v.normalized_total_known_and_estimated is not None
    ]
    lowest_norm_id = (
        min(
            with_norm, key=lambda v: v.normalized_total_known_and_estimated or 0.0
        ).vendor_id
        if with_norm
        else None
    )

    # Aggregate confidence & agent findings
    overall_conf = ConfidenceScore.from_counts(
        confirmed=sum(v.confidence.confirmed_fields for v in vendor_evals),
        estimated=sum(v.confidence.estimated_fields for v in vendor_evals),
        missing=sum(v.confidence.missing_fields for v in vendor_evals),
        conflicting=sum(v.confidence.conflicting_fields for v in vendor_evals),
        cited_items=sum(1 for v in vendor_evals if v.citations),
        total_items=len(vendor_evals),
        basis="aggregated_vendor_bid_confidence",
    )

    findings: list[AgentFinding] = []
    all_report_cits: list[EvidenceCitation] = []
    for v in vendor_evals:
        all_report_cits.extend(v.citations[:3])
        findings.append(
            AgentFinding(
                finding_id=f"bid_summary_{v.vendor_id}",
                category="commercial_normalization",
                title=f"{v.vendor_name}: Normalized Bid Summary",
                severity=RiskSeverity.HIGH if v.flag_for_human_review else RiskSeverity.LOW,
                information_status=v.cost_completeness_status,
                compliance_state=ComplianceState.UNKNOWN,  # Technical compliance deferred to Technical Compliance Agent
                summary=(
                    f"Headline={v.currency} {v.quoted_headline_total:,.2f} | "
                    f"Confirmed={v.confirmed_base_cost:,.2f} | "
                    f"Estimated Adj=+{v.estimated_adjustments_total:,.2f} | "
                    f"Normalized={v.normalized_total_known_and_estimated:,.2f} | "
                    f"Unknown Items={v.unknown_cost_item_count}"
                    if v.quoted_headline_total is not None
                    and v.confirmed_base_cost is not None
                    and v.normalized_total_known_and_estimated is not None
                    else f"Partial/incomplete commercial pricing; Unknown Items={v.unknown_cost_item_count}"
                ),
                metrics={
                    "vendor_id": v.vendor_id,
                    "quoted_headline_total": v.quoted_headline_total,
                    "confirmed_base_cost": v.confirmed_base_cost,
                    "estimated_adjustments_total": v.estimated_adjustments_total,
                    "normalized_total": v.normalized_total_known_and_estimated,
                    "unknown_cost_item_count": v.unknown_cost_item_count,
                },
                citations=v.citations[:4],
                confidence=v.confidence,
            )
        )

    run_id = f"bidrun_{uuid.uuid4().hex[:12]}"
    generated_at = datetime.now(timezone.utc)
    agent_status = (
        "completed"
        if all(v.confidence.score >= 0.40 for v in vendor_evals)
        else "insufficient_evidence"
    )
    agent_result = AgentResult(
        agent_name=AgentName.BID_INTELLIGENCE,
        project_id=safe_project_id,
        status=agent_status,
        summary=(
            f"Analyzed {len(vendor_evals)} vendor quotation(s)"
            + (
                f" against RFQ {rfq_baseline.rfq_reference or rfq_baseline.rfq_filename}"
                if rfq_baseline
                else " (no RFQ baseline uploaded)"
            )
            + f"; flagged {len(all_alerts)} human review alert(s)."
        ),
        findings=findings,
        metrics={
            "vendor_count": len(vendor_evals),
            "lowest_headline_vendor_id": lowest_headline_id,
            "lowest_normalized_vendor_id": lowest_norm_id,
            "human_review_alert_count": len(all_alerts),
        },
        confidence=overall_conf,
        citations=all_report_cits[:15],
        generated_at=generated_at,
    )

    report = BidIntelligenceReport(
        run_id=run_id,
        project_id=safe_project_id,
        rfq_baseline=rfq_baseline,
        vendors=vendor_evals,
        lowest_headline_vendor_id=lowest_headline_id,
        lowest_normalized_vendor_id=lowest_norm_id,
        human_review_alerts=all_alerts,
        overall_confidence=overall_conf,
        agent_result=agent_result,
        generated_at=generated_at,
    )
    save_bid_analysis_run(settings, report)
    return report
