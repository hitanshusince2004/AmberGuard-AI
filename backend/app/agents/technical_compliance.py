"""Phase 3 Technical Compliance Agent: deterministic unit-normalized spec comparison
and mandatory requirement gating integrated with Bid Intelligence.

Mandatory rules enforced:
- Default compliance state is strictly UNKNOWN.
- Missing or unverified information never automatically passes.
- Mandatory failures or unverified mandatory requirements block automatic recommendation.
- Lower commercial prices never override mandatory technical non-compliance.
- Never hardcode results based on vendor IDs or names.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Optional
import uuid

from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.agent import AgentFinding, AgentName, AgentResult
from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    DocumentType,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.technical_compliance import (
    ExtractedRFQTechnicalSpec,
    IntegratedBidTechnicalVendorRow,
    NormalizedSpecValue,
    RequirementClassification,
    TechnicalComplianceReport,
    TechnicalHumanReviewAlert,
    TechnicalRequirementCheck,
    TechnicalVendorEvaluation,
)
from app.services.storage import (
    get_document_record,
    get_latest_bid_analysis_run,
    list_documents,
    list_human_review_decisions,
    load_extracted_document,
    save_technical_compliance_run,
)
from app.services.technical_extractor import (
    NEGATIVE_CLAIM_TOKENS,
    ExtractedSubmittalClaim,
    extract_technical_submittal_claims,
    parse_rfq_technical_requirements,
)
from app.services.unit_normalizer import (
    NEMA_SATISFIES,
    extract_normalized_certifications,
    extract_withstand_duration_s,
    normalize_for_parameter,
)


def _evaluate_requirement_claim(
    req: ExtractedRFQTechnicalSpec,
    claim: Optional[ExtractedSubmittalClaim],
) -> TechnicalRequirementCheck:
    """Compare one vendor claim against one RFQ technical requirement deterministically."""
    norm_exp = req.normalized_expected or normalize_for_parameter(
        req.specification_text,
        parameter_name=req.parameter_name,
        unit_hint=req.unit,
        title=req.title,
    )

    # Default state is strictly UNKNOWN
    if claim is None or claim.information_status == InformationStatus.MISSING or claim.proposed_raw is None:
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=None,
            normalized_proposed=None,
            compliance_state=ComplianceState.UNKNOWN,
            classification=RequirementClassification.MISSING,
            information_status=InformationStatus.MISSING,
            comparison_rule_applied="missing_evidence_default_unknown",
            explanation=(
                "Required specification is missing or omitted in vendor technical submittal; "
                "missing specs remain UNKNOWN and never automatically pass."
            ),
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations if claim else [],
            flag_for_human_review=True,
            confidence=ConfidenceScore.from_counts(
                missing=1,
                cited_items=1 if req.source_citations else 0,
                total_items=1,
                basis="missing_technical_specification",
            ),
        )

    if claim.information_status == InformationStatus.CONFLICTING:
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=normalize_for_parameter(
                claim.proposed_raw,
                parameter_name=req.parameter_name,
                unit_hint=req.unit,
                title=req.title,
            ),
            compliance_state=ComplianceState.UNKNOWN,
            classification=RequirementClassification.CONFLICTING,
            information_status=InformationStatus.CONFLICTING,
            comparison_rule_applied="conflicting_claims_blocked_unknown",
            explanation=claim.notes or "Vendor submittal contains conflicting technical values across sections.",
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations,
            flag_for_human_review=True,
            confidence=ConfidenceScore.from_counts(
                conflicting=1,
                cited_items=1 if claim.citations else 0,
                total_items=1,
                basis="conflicting_technical_specification",
            ),
        )

    lower_prop = claim.proposed_raw.lower()
    norm_prop = normalize_for_parameter(
        claim.proposed_raw,
        parameter_name=req.parameter_name,
        unit_hint=req.unit,
        title=req.title,
    )

    # Explicit rejection ("not offered", "excluded", "not available")
    if any(tok in lower_prop for tok in NEGATIVE_CLAIM_TOKENS):
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=norm_prop,
            compliance_state=ComplianceState.NON_COMPLIANT if claim.citations else ComplianceState.UNKNOWN,
            classification=RequirementClassification.NON_COMPLIANT if claim.citations else RequirementClassification.UNCERTAIN,
            information_status=InformationStatus.CONFIRMED if claim.citations else claim.information_status,
            comparison_rule_applied="explicit_non_offering",
            explanation=f"Vendor submittal explicitly states item is not offered/excluded ('{claim.proposed_raw}').",
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations,
            flag_for_human_review=req.is_mandatory,
            confidence=ConfidenceScore.from_counts(
                confirmed=1 if claim.citations else 0,
                estimated=0 if claim.citations else 1,
                cited_items=1 if claim.citations else 0,
                total_items=1,
                basis="explicit_exclusion_check",
            ),
        )

    # Estimated / unconfirmed / optional-adder claims
    if claim.information_status == InformationStatus.ESTIMATED:
        if not req.is_mandatory and "included" in lower_prop and "optional" in lower_prop:
            state = ComplianceState.PARTIAL if claim.citations else ComplianceState.UNKNOWN
            expl = f"Optional preference partially included; full scope requires optional adder ({claim.proposed_raw})."
        else:
            state = ComplianceState.UNKNOWN
            expl = (
                f"Proposed value '{claim.proposed_raw}' is estimated/unconfirmed and cannot "
                "automatically satisfy the requirement without firm verification."
            )
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=norm_prop,
            compliance_state=state,
            classification=RequirementClassification.UNCERTAIN,
            information_status=InformationStatus.ESTIMATED,
            comparison_rule_applied="estimated_or_partial_requires_verification",
            explanation=expl,
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations,
            flag_for_human_review=True,
            confidence=ConfidenceScore.from_counts(
                estimated=1,
                cited_items=1 if claim.citations else 0,
                total_items=1,
                basis="estimated_technical_claim",
            ),
        )

    # Confirmed observation requires verified citations before passing
    if not claim.citations:
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=norm_prop,
            compliance_state=ComplianceState.UNKNOWN,
            classification=RequirementClassification.UNCERTAIN,
            information_status=InformationStatus.ESTIMATED,
            comparison_rule_applied="unverified_citation_blocked",
            explanation="Proposed value lacked a verified source citation and was downgraded to UNKNOWN.",
            rfq_citations=req.source_citations,
            vendor_citations=[],
            flag_for_human_review=True,
            confidence=ConfidenceScore.from_counts(
                estimated=1, cited_items=0, total_items=1, basis="unverified_citation"
            ),
        )

    # Explicit deterministic rule comparison
    passed: Optional[bool] = None
    rule_name = "deterministic_unit_comparison"
    explanation = ""

    # 1. Enclosure / Arc-Resistant class check (explicit superset/compatibility rules; never coerce incompatible classes)
    if norm_exp.dimension == "enclosure_rating":
        rule_name = "enclosure_class_comparison"
        exp_lbl = norm_exp.normalized_label or ""
        prop_lbl = norm_prop.normalized_label or ""
        if norm_prop.dimension == "enclosure_rating" and prop_lbl:
            if exp_lbl.startswith("ARC_TYPE_") and prop_lbl.startswith("ARC_TYPE_"):
                passed = prop_lbl == exp_lbl
                explanation = (
                    f"Normalized arc-resistant rating '{prop_lbl}' "
                    f"{'satisfies' if passed else 'does not meet'} required '{exp_lbl}'."
                )
            elif exp_lbl.startswith("ARC_TYPE_") != prop_lbl.startswith("ARC_TYPE_"):
                passed = None
                explanation = (
                    f"Enclosure attribute '{prop_lbl}' measures a different protection domain than "
                    f"required '{exp_lbl}'; cross-category comparison requires engineering review."
                )
            elif norm_exp.canonical_unit == "ip_partial" or norm_prop.canonical_unit == "ip_partial":
                passed = None
                explanation = (
                    f"Enclosure rating '{prop_lbl}' against '{exp_lbl}' contains an unrated 'X' axis; "
                    "cannot auto-pass and requires engineering review."
                )
            elif (
                norm_exp.canonical_unit == "ip_code"
                and norm_prop.canonical_unit == "ip_code"
                and norm_exp.numeric_value is not None
                and norm_prop.numeric_value is not None
            ):
                exp_solid, exp_liquid = divmod(int(norm_exp.numeric_value), 10)
                prop_solid, prop_liquid = divmod(int(norm_prop.numeric_value), 10)
                passed = prop_solid >= exp_solid and prop_liquid >= exp_liquid
                explanation = (
                    f"IEC {prop_lbl} (solids={prop_solid}, liquid={prop_liquid}) "
                    f"{'satisfies' if passed else 'does not meet'} required "
                    f"{exp_lbl} (solids>={exp_solid}, liquid>={exp_liquid})."
                )
            elif (
                norm_exp.canonical_unit == "nema_rank"
                and norm_prop.canonical_unit == "nema_rank"
            ):
                if prop_lbl == exp_lbl or exp_lbl in NEMA_SATISFIES.get(prop_lbl, set()):
                    passed = True
                    explanation = (
                        f"Normalized NEMA rating '{prop_lbl}' satisfies required '{exp_lbl}'."
                    )
                elif prop_lbl in NEMA_SATISFIES.get(exp_lbl, set()):
                    passed = False
                    explanation = (
                        f"Normalized NEMA rating '{prop_lbl}' is a lower environmental class than "
                        f"required '{exp_lbl}'."
                    )
                else:
                    passed = None
                    explanation = (
                        f"NEMA '{prop_lbl}' and required '{exp_lbl}' protect against non-overlapping "
                        "indoor/outdoor hazards and cannot be auto-substituted; requires engineering review."
                    )
            elif norm_exp.canonical_unit != norm_prop.canonical_unit:
                passed = None
                explanation = (
                    f"Enclosure rating '{prop_lbl}' uses a different standard than required "
                    f"'{exp_lbl}'; IP and NEMA ratings are not universally interchangeable and require engineering review."
                )
            else:
                passed = prop_lbl == exp_lbl
                explanation = (
                    f"Normalized enclosure rating '{prop_lbl}' "
                    f"{'satisfies' if passed else 'does not meet'} required '{exp_lbl}'."
                )
        else:
            passed = None
            explanation = f"Enclosure rating '{claim.proposed_raw}' could not be matched to '{exp_lbl}'."

    # 2. Numeric engineering dimension check
    elif (
        norm_exp.numeric_value is not None
        and norm_prop.numeric_value is not None
        and norm_exp.dimension == norm_prop.dimension
    ):
        exp_val = norm_exp.numeric_value
        prop_val = norm_prop.numeric_value
        unit_lbl = norm_exp.canonical_unit or ""
        if req.expected_operator == ">=":
            passed = prop_val >= (exp_val - 1e-6)
            rule_name = f"numeric_gte ({norm_exp.dimension})"
            explanation = (
                f"Normalized proposed {prop_val:g} {unit_lbl} {'>=' if passed else '<'} "
                f"required {exp_val:g} {unit_lbl}."
            )
        elif req.expected_operator == "<=":
            passed = prop_val <= (exp_val + 1e-6)
            rule_name = f"numeric_lte ({norm_exp.dimension})"
            explanation = (
                f"Normalized proposed {prop_val:g} {unit_lbl} {'<=' if passed else '>'} "
                f"maximum allowed {exp_val:g} {unit_lbl}."
            )
        else:
            passed = abs(prop_val - exp_val) <= 1e-3
            rule_name = f"numeric_eq ({norm_exp.dimension})"
            explanation = (
                f"Normalized proposed {prop_val:g} {unit_lbl} {'==' if passed else '!='} "
                f"required {exp_val:g} {unit_lbl}."
            )

        # If requirement specifies short-time withstand duration (e.g. "40 kA 1s"), enforce duration too
        if norm_exp.dimension == "short_circuit_ka":
            exp_dur_s = extract_withstand_duration_s(req.specification_text)
            prop_dur_s = extract_withstand_duration_s(claim.proposed_raw)
            if exp_dur_s is not None:
                if prop_dur_s is not None:
                    if prop_dur_s < (exp_dur_s - 1e-6):
                        passed = False
                        rule_name = f"{rule_name}+withstand_duration_mismatch"
                        explanation += (
                            f" Short-time withstand duration {prop_dur_s:g}s is shorter than "
                            f"required {exp_dur_s:g}s."
                        )
                    elif passed:
                        explanation += f" Withstand duration {prop_dur_s:g}s >= {exp_dur_s:g}s confirmed."
                elif passed:
                    passed = None
                    rule_name = f"{rule_name}+missing_withstand_duration"
                    explanation += (
                        f" However, required {exp_dur_s:g}s withstand duration was not explicitly "
                        "confirmed; routing to human review."
                    )

        # If requirement also specifies K-factor (e.g. K-13), verify it when present in spec
        k_req = re.search(r"\b(K-\d+)\b", req.specification_text, re.IGNORECASE)
        if passed and k_req:
            k_tok = k_req.group(1).upper()
            if k_tok not in claim.proposed_raw.upper():
                passed = None
                rule_name = f"{rule_name}+missing_k_factor"
                explanation += f" However, required {k_tok} harmonic rating was not explicitly confirmed."

    # 3. Material check (Copper vs Aluminum vs CCA)
    elif norm_exp.dimension == "material":
        rule_name = "canonical_material_match"
        if norm_prop.dimension == "material" and norm_prop.normalized_label:
            passed = norm_prop.normalized_label == norm_exp.normalized_label
            explanation = (
                f"Normalized material '{norm_prop.normalized_label}' "
                f"{'matches' if passed else 'violates'} required '{norm_exp.normalized_label}'."
            )
        else:
            passed = None
            explanation = f"Could not deterministically normalize material from '{claim.proposed_raw}'."

    # 4. Certification / Standard listing check
    elif req.expected_operator == "certified" or norm_exp.dimension == "certification":
        rule_name = "certification_token_verification"
        req_certs = extract_normalized_certifications(req.specification_text)
        prop_certs = extract_normalized_certifications(claim.proposed_raw)
        if req_certs:
            missing_certs = [c for c in req_certs if c not in prop_certs]
            if not missing_certs:
                passed = True
                explanation = f"All required certifications confirmed: {', '.join(req_certs)}."
            elif prop_certs:
                passed = None
                explanation = (
                    f"Confirmed {', '.join(prop_certs)}, but missing explicit confirmation for: "
                    f"{', '.join(missing_certs)}."
                )
            else:
                passed = None
                explanation = f"Required certifications ({', '.join(req_certs)}) not confirmed in '{claim.proposed_raw}'."
        else:
            passed = None
            explanation = "Certification requirement lacked explicit standard identifiers."

    # 5. Keyword / text specification check (e.g., thermal sensors, general properties)
    else:
        rule_name = "keyword_containment_check"
        exp_words = [
            w
            for w in re.findall(r"[a-z0-9]+", req.specification_text.lower())
            if len(w) > 3 and w not in {"with", "integrated", "active", "only", "rated"}
        ]
        matched_words = [w for w in exp_words if w in lower_prop]
        if exp_words and len(matched_words) == len(exp_words):
            passed = True
            explanation = f"Proposed specification confirms all required attributes ({', '.join(matched_words)})."
        elif exp_words and matched_words:
            passed = None
            explanation = (
                f"Partial keyword coverage ({', '.join(matched_words)}); "
                "requires engineering review."
            )
        else:
            passed = None
            explanation = f"Unable to deterministically verify '{claim.proposed_raw}' against '{req.specification_text}'."

    if passed is True:
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=norm_prop,
            compliance_state=ComplianceState.COMPLIANT,
            classification=RequirementClassification.COMPLIANT,
            information_status=InformationStatus.CONFIRMED,
            comparison_rule_applied=rule_name,
            explanation=explanation,
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations,
            flag_for_human_review=False,
            confidence=ConfidenceScore.from_counts(
                confirmed=1, cited_items=1, total_items=1, basis=rule_name
            ),
        )

    if passed is False:
        return TechnicalRequirementCheck(
            check_id=f"chk_{req.requirement_id}",
            requirement_id=req.requirement_id,
            category=req.category,
            title=req.title,
            parameter_name=req.parameter_name,
            is_mandatory=req.is_mandatory,
            expected_operator=req.expected_operator,
            expected_raw=req.specification_text,
            normalized_expected=norm_exp,
            proposed_raw=claim.proposed_raw,
            normalized_proposed=norm_prop,
            compliance_state=ComplianceState.NON_COMPLIANT,
            classification=RequirementClassification.NON_COMPLIANT,
            information_status=InformationStatus.CONFIRMED,
            comparison_rule_applied=rule_name,
            explanation=explanation,
            rfq_citations=req.source_citations,
            vendor_citations=claim.citations,
            flag_for_human_review=req.is_mandatory,
            confidence=ConfidenceScore.from_counts(
                confirmed=1, cited_items=1, total_items=1, basis=rule_name
            ),
        )

    return TechnicalRequirementCheck(
        check_id=f"chk_{req.requirement_id}",
        requirement_id=req.requirement_id,
        category=req.category,
        title=req.title,
        parameter_name=req.parameter_name,
        is_mandatory=req.is_mandatory,
        expected_operator=req.expected_operator,
        expected_raw=req.specification_text,
        normalized_expected=norm_exp,
        proposed_raw=claim.proposed_raw,
        normalized_proposed=norm_prop,
        compliance_state=ComplianceState.UNKNOWN,
        classification=RequirementClassification.UNCERTAIN,
        information_status=InformationStatus.ESTIMATED,
        comparison_rule_applied=rule_name,
        explanation=explanation,
        rfq_citations=req.source_citations,
        vendor_citations=claim.citations,
        flag_for_human_review=True,
        confidence=ConfidenceScore.from_counts(
            estimated=1, cited_items=1, total_items=1, basis=rule_name
        ),
    )


def build_integrated_summary(
    *,
    tech_vendors: list[TechnicalVendorEvaluation],
    bid_report: Optional[BidIntelligenceReport],
) -> list[IntegratedBidTechnicalVendorRow]:
    """Combine Bid Intelligence commercial results with Technical Compliance gates via vendor_id."""
    bid_by_id = {v.vendor_id: v for v in bid_report.vendors} if bid_report else {}

    # Determine lowest commercially evaluated vendor among vendors present in Bid Intelligence
    lowest_price_vendor_id: Optional[str] = None
    if bid_report and bid_report.vendors:
        lowest_price_vendor_id = (
            bid_report.lowest_normalized_vendor_id or bid_report.lowest_headline_vendor_id
        )

    rows: list[IntegratedBidTechnicalVendorRow] = []
    for tv in tech_vendors:
        bv = bid_by_id.get(tv.vendor_id)
        unverified = (
            tv.mandatory_missing + tv.mandatory_conflicting + tv.mandatory_uncertain
        )
        is_lowest_price = bv is not None and tv.vendor_id == lowest_price_vendor_id
        price_override_blocked = bool(is_lowest_price and tv.auto_recommendation_blocked)

        if tv.mandatory_failed > 0:
            if price_override_blocked:
                int_status = "DISQUALIFIED_LOW_PRICE_CANNOT_OVERRIDE_MANDATORY_FAILURE"
                note = (
                    f"Lowest commercial bid ({bv.currency} "
                    f"{(bv.normalized_total_known_and_estimated or bv.quoted_headline_total or 0):,.2f}) "
                    f"is BLOCKED by {tv.mandatory_failed} mandatory technical failure(s)."
                )
            else:
                int_status = "BLOCKED_MANDATORY_FAILURE"
                note = f"Disqualified due to {tv.mandatory_failed} mandatory technical requirement failure(s)."
        elif unverified > 0:
            int_status = "BLOCKED_UNVERIFIED_MANDATORY_SPECS"
            note = (
                f"Automatic recommendation blocked: {unverified} mandatory requirement(s) "
                "remain MISSING, CONFLICTING, or UNCERTAIN."
            )
        else:
            int_status = "ELIGIBLE_COMMERCIAL_AND_TECHNICAL"
            note = (
                f"Passed all {tv.mandatory_passed} mandatory technical requirements; "
                + (
                    f"normalized commercial bid {bv.currency} "
                    f"{(bv.normalized_total_known_and_estimated or 0):,.2f}."
                    if bv
                    else "awaiting linked commercial quotation."
                )
            )

        rows.append(
            IntegratedBidTechnicalVendorRow(
                vendor_id=tv.vendor_id,
                vendor_name=tv.vendor_name,
                currency=bv.currency if bv else "USD",
                quoted_headline_total=bv.quoted_headline_total if bv else None,
                normalized_total_known_and_estimated=(
                    bv.normalized_total_known_and_estimated if bv else None
                ),
                unknown_cost_item_count=bv.unknown_cost_item_count if bv else 0,
                bid_flag_for_human_review=bv.flag_for_human_review if bv else None,
                bid_confidence_score=bv.confidence.score if bv else None,
                mandatory_passed=tv.mandatory_passed,
                mandatory_failed=tv.mandatory_failed,
                mandatory_unverified=unverified,
                eligibility_status=tv.eligibility_status,
                auto_recommendation_blocked=tv.auto_recommendation_blocked,
                price_override_blocked=price_override_blocked,
                integrated_status=int_status,  # type: ignore[arg-type]
                technical_confidence_score=tv.confidence.score,
                summary_note=note,
            )
        )

    # Sort eligible vendors first, then by normalized commercial price ascending
    rows.sort(
        key=lambda r: (
            r.auto_recommendation_blocked,
            r.mandatory_failed,
            r.normalized_total_known_and_estimated is None,
            r.normalized_total_known_and_estimated or 0.0,
            r.vendor_name,
        )
    )
    return rows


def run_technical_compliance_agent(
    *,
    settings: Settings,
    project_id: str,
    rfq_document_id: Optional[str] = None,
    submittal_document_ids: Optional[list[str]] = None,
    use_llm_if_configured: bool = True,
) -> TechnicalComplianceReport:
    """Execute the Phase 3 Technical Compliance Agent and persist validated results."""
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    project_docs = list_documents(settings, project_id=safe_project_id, active_only=True)
    applied_reviews = list_human_review_decisions(
        settings, safe_project_id, applied_only=True
    )

    if rfq_document_id:
        rfq_record = get_document_record(settings, rfq_document_id)
        if not rfq_record or rfq_record.project_id != safe_project_id:
            raise SecurityValidationError(
                f"RFQ document '{rfq_document_id}' not found in project '{safe_project_id}'.",
                status_code=404,
            )
    else:
        rfq_candidates = [d for d in project_docs if d.document_type == DocumentType.RFQ]
        rfq_record = rfq_candidates[0] if rfq_candidates else None

    if not rfq_record:
        raise SecurityValidationError(
            f"No RFQ document uploaded for project '{safe_project_id}'. Upload an RFQ first.",
            status_code=400,
        )

    rfq_extracted = load_extracted_document(settings, rfq_record.document_id)
    if not rfq_extracted:
        raise SecurityValidationError(
            f"Extracted RFQ artifact missing for '{rfq_record.document_id}'.",
            status_code=404,
        )

    requirements = parse_rfq_technical_requirements(rfq_extracted)
    if not requirements:
        raise SecurityValidationError(
            f"No technical requirements could be extracted from RFQ '{rfq_record.sanitized_filename}'.",
            status_code=400,
        )

    if submittal_document_ids:
        submittal_records = []
        for sid in submittal_document_ids:
            rec = get_document_record(settings, sid)
            if not rec or rec.project_id != safe_project_id:
                raise SecurityValidationError(
                    f"Technical submittal '{sid}' not found in project '{safe_project_id}'.",
                    status_code=404,
                )
            submittal_records.append(rec)
    else:
        submittal_records = [
            d for d in project_docs if d.document_type == DocumentType.TECHNICAL_SUBMITTAL
        ]

    if not submittal_records:
        raise SecurityValidationError(
            f"No TECHNICAL_SUBMITTAL documents found for project '{safe_project_id}'.",
            status_code=400,
        )

    vendor_evals: list[TechnicalVendorEvaluation] = []
    all_alerts: list[TechnicalHumanReviewAlert] = []

    for sub_rec in submittal_records:
        sub_ext = load_extracted_document(settings, sub_rec.document_id)
        if not sub_ext:
            raise SecurityValidationError(
                f"Extracted artifact missing for technical submittal '{sub_rec.document_id}'.",
                status_code=404,
            )
        bundle = extract_technical_submittal_claims(
            sub_ext,
            sub_rec,
            requirements,
            settings,
            use_llm_if_configured=use_llm_if_configured,
        )

        checks: list[TechnicalRequirementCheck] = []
        m_total = m_pass = m_fail = m_miss = m_conf = m_unc = 0
        o_total = o_pass = o_fail = o_unc = 0
        blocking_reasons: list[str] = []
        review_reasons: list[str] = []
        rfq_cits_acc: list[EvidenceCitation] = []
        seen_rfq_cids: set[str] = set()

        vendor_tech_reviews = {
            r.target_key: r
            for r in applied_reviews
            if r.vendor_id == bundle.vendor_id and r.target_type == "TECHNICAL_SPEC_VERIFICATION"
        }

        for req in requirements:
            orig_claim = bundle.claims_by_req_id.get(req.requirement_id)
            chk = _evaluate_requirement_claim(req, orig_claim)
            rev = vendor_tech_reviews.get(req.requirement_id)
            if (
                rev is not None
                and chk.classification
                in {
                    RequirementClassification.MISSING,
                    RequirementClassification.CONFLICTING,
                    RequirementClassification.UNCERTAIN,
                }
                and rev.corrected_value_json.get("corrected_value")
                and rev.supporting_evidence
            ):
                orig_val_label = (
                    orig_claim.proposed_raw if orig_claim and orig_claim.proposed_raw else "MISSING"
                )
                clarified_claim = ExtractedSubmittalClaim(
                    requirement_id=req.requirement_id,
                    parameter_name=req.parameter_name,
                    proposed_raw=str(rev.corrected_value_json["corrected_value"]),
                    information_status=InformationStatus.CONFIRMED,
                    notes=f"reviewer_verified_citation:{rev.review_id}",
                    citations=rev.supporting_evidence,
                )
                chk = _evaluate_requirement_claim(req, clarified_claim)
                chk = chk.model_copy(
                    update={
                        "explanation": (
                            f"{chk.explanation} [Original extracted: {orig_val_label}; "
                            f"Verified Review {rev.review_id}: {rev.reason}]"
                        ),
                    }
                )
            checks.append(chk)
            for c in chk.rfq_citations:
                if c.citation_id not in seen_rfq_cids:
                    seen_rfq_cids.add(c.citation_id)
                    rfq_cits_acc.append(c)

            if req.is_mandatory:
                m_total += 1
                if chk.classification == RequirementClassification.COMPLIANT:
                    m_pass += 1
                elif chk.classification == RequirementClassification.NON_COMPLIANT:
                    m_fail += 1
                    reason = f"Mandatory {req.requirement_id} ({req.title}) FAILED: {chk.explanation}"
                    blocking_reasons.append(reason)
                    review_reasons.append(reason)
                    all_alerts.append(
                        TechnicalHumanReviewAlert(
                            alert_id=f"thr_{bundle.vendor_id}_{req.requirement_id}",
                            vendor_id=bundle.vendor_id,
                            vendor_name=bundle.vendor_name,
                            requirement_id=req.requirement_id,
                            severity=RiskSeverity.CRITICAL,
                            reason=reason,
                            recommended_action="Disqualify non-compliant design or require formal engineering redesign & re-submittal.",
                            citations=(chk.vendor_citations + chk.rfq_citations)[:3],
                        )
                    )
                elif chk.classification == RequirementClassification.MISSING:
                    m_miss += 1
                    reason = f"Mandatory {req.requirement_id} ({req.title}) MISSING in submittal."
                    blocking_reasons.append(reason)
                    review_reasons.append(reason)
                    all_alerts.append(
                        TechnicalHumanReviewAlert(
                            alert_id=f"thr_{bundle.vendor_id}_{req.requirement_id}",
                            vendor_id=bundle.vendor_id,
                            vendor_name=bundle.vendor_name,
                            requirement_id=req.requirement_id,
                            severity=RiskSeverity.HIGH,
                            reason=reason,
                            recommended_action="Issue technical RFI requiring certified test data before any award consideration.",
                            citations=chk.rfq_citations[:2] + chk.vendor_citations[:1],
                        )
                    )
                elif chk.classification == RequirementClassification.CONFLICTING:
                    m_conf += 1
                    reason = f"Mandatory {req.requirement_id} ({req.title}) CONFLICTING: {chk.explanation}"
                    blocking_reasons.append(reason)
                    review_reasons.append(reason)
                    all_alerts.append(
                        TechnicalHumanReviewAlert(
                            alert_id=f"thr_{bundle.vendor_id}_{req.requirement_id}",
                            vendor_id=bundle.vendor_id,
                            vendor_name=bundle.vendor_name,
                            requirement_id=req.requirement_id,
                            severity=RiskSeverity.HIGH,
                            reason=reason,
                            recommended_action="Resolve contradictory ratings across vendor tables and engineering notes.",
                            citations=(chk.vendor_citations + chk.rfq_citations)[:3],
                        )
                    )
                else:
                    m_unc += 1
                    reason = f"Mandatory {req.requirement_id} ({req.title}) UNCERTAIN: {chk.explanation}"
                    blocking_reasons.append(reason)
                    review_reasons.append(reason)
                    all_alerts.append(
                        TechnicalHumanReviewAlert(
                            alert_id=f"thr_{bundle.vendor_id}_{req.requirement_id}",
                            vendor_id=bundle.vendor_id,
                            vendor_name=bundle.vendor_name,
                            requirement_id=req.requirement_id,
                            severity=RiskSeverity.HIGH,
                            reason=reason,
                            recommended_action="Obtain firm engineering confirmation and certified documentation.",
                            citations=(chk.vendor_citations + chk.rfq_citations)[:3],
                        )
                    )
            else:
                o_total += 1
                if chk.classification == RequirementClassification.COMPLIANT:
                    o_pass += 1
                elif chk.classification == RequirementClassification.NON_COMPLIANT:
                    o_fail += 1
                else:
                    o_unc += 1
                    review_reasons.append(
                        f"Optional {req.requirement_id} ({req.title}) partial/uncertain: {chk.explanation}"
                    )

        unverified_mandatory = m_miss + m_conf + m_unc
        auto_blocked = (m_fail > 0) or (unverified_mandatory > 0)
        if m_fail > 0:
            elig_status = "DISQUALIFIED_MANDATORY_FAILURE"
        elif unverified_mandatory > 0:
            elig_status = "BLOCKED_UNVERIFIED_MANDATORY"
        else:
            elig_status = "ELIGIBLE"

        conf = ConfidenceScore.from_counts(
            confirmed=sum(c.confidence.confirmed_fields for c in checks),
            estimated=sum(c.confidence.estimated_fields for c in checks),
            missing=sum(c.confidence.missing_fields for c in checks),
            conflicting=sum(c.confidence.conflicting_fields for c in checks),
            cited_items=sum(1 for c in checks if c.vendor_citations),
            total_items=len(checks),
            basis="deterministic_technical_evidence_weighted",
        )

        vendor_evals.append(
            TechnicalVendorEvaluation(
                vendor_id=bundle.vendor_id,
                vendor_name=bundle.vendor_name,
                submittal_document_id=bundle.document_id,
                submittal_filename=bundle.filename,
                extraction_method=bundle.extraction_method,
                checks=checks,
                mandatory_total=m_total,
                mandatory_passed=m_pass,
                mandatory_failed=m_fail,
                mandatory_missing=m_miss,
                mandatory_conflicting=m_conf,
                mandatory_uncertain=m_unc,
                optional_total=o_total,
                optional_passed=o_pass,
                optional_failed=o_fail,
                optional_uncertain=o_unc,
                auto_recommendation_blocked=auto_blocked,
                eligibility_status=elig_status,  # type: ignore[arg-type]
                blocking_reasons=blocking_reasons,
                flag_for_human_review=bool(review_reasons) or conf.score < 0.80,
                human_review_reasons=review_reasons,
                confidence=conf,
                rfq_citations=rfq_cits_acc,
                vendor_citations=bundle.all_citations,
            )
        )

    vendor_evals.sort(
        key=lambda v: (
            v.auto_recommendation_blocked,
            v.mandatory_failed,
            -v.mandatory_passed,
            v.vendor_name,
        )
    )

    latest_bid = get_latest_bid_analysis_run(settings, safe_project_id)
    integrated_summary = build_integrated_summary(
        tech_vendors=vendor_evals,
        bid_report=latest_bid,
    )

    eligible_ids = [v.vendor_id for v in vendor_evals if not v.auto_recommendation_blocked]
    blocked_ids = [v.vendor_id for v in vendor_evals if v.auto_recommendation_blocked]

    overall_conf = ConfidenceScore.from_counts(
        confirmed=sum(v.confidence.confirmed_fields for v in vendor_evals),
        estimated=sum(v.confidence.estimated_fields for v in vendor_evals),
        missing=sum(v.confidence.missing_fields for v in vendor_evals),
        conflicting=sum(v.confidence.conflicting_fields for v in vendor_evals),
        cited_items=sum(1 for v in vendor_evals if v.vendor_citations),
        total_items=len(vendor_evals),
        basis="aggregated_vendor_technical_confidence",
    )

    findings: list[AgentFinding] = []
    all_report_cits: list[EvidenceCitation] = []
    for v in vendor_evals:
        all_report_cits.extend(v.vendor_citations[:3])
        findings.append(
            AgentFinding(
                finding_id=f"tech_summary_{v.vendor_id}",
                category="technical_compliance_gate",
                title=f"{v.vendor_name}: {v.eligibility_status}",
                severity=(
                    RiskSeverity.CRITICAL
                    if v.mandatory_failed > 0
                    else (RiskSeverity.HIGH if v.auto_recommendation_blocked else RiskSeverity.LOW)
                ),
                information_status=(
                    InformationStatus.CONFLICTING
                    if v.mandatory_conflicting > 0
                    else (
                        InformationStatus.MISSING
                        if v.mandatory_missing > 0
                        else (
                            InformationStatus.ESTIMATED
                            if v.mandatory_uncertain > 0
                            else InformationStatus.CONFIRMED
                        )
                    )
                ),
                compliance_state=(
                    ComplianceState.NON_COMPLIANT
                    if v.mandatory_failed > 0
                    else (
                        ComplianceState.UNKNOWN
                        if v.auto_recommendation_blocked
                        else ComplianceState.COMPLIANT
                    )
                ),
                summary=(
                    f"Mandatory Passed={v.mandatory_passed}/{v.mandatory_total}, "
                    f"Failed={v.mandatory_failed}, Missing={v.mandatory_missing}, "
                    f"Conflicting={v.mandatory_conflicting}, Uncertain={v.mandatory_uncertain}; "
                    f"Auto-Recommend Blocked={v.auto_recommendation_blocked}"
                ),
                metrics={
                    "vendor_id": v.vendor_id,
                    "mandatory_passed": v.mandatory_passed,
                    "mandatory_failed": v.mandatory_failed,
                    "mandatory_unverified": v.mandatory_missing + v.mandatory_conflicting + v.mandatory_uncertain,
                    "auto_recommendation_blocked": v.auto_recommendation_blocked,
                },
                citations=v.vendor_citations[:4],
                confidence=v.confidence,
            )
        )

    run_id = f"techrun_{uuid.uuid4().hex[:12]}"
    generated_at = datetime.now(timezone.utc)
    agent_status = "completed" if eligible_ids else ("blocked" if blocked_ids else "insufficient_evidence")

    agent_result = AgentResult(
        agent_name=AgentName.TECHNICAL_COMPLIANCE,
        project_id=safe_project_id,
        status=agent_status,
        summary=(
            f"Evaluated {len(vendor_evals)} vendor technical submittal(s) against "
            f"{len(requirements)} RFQ requirement(s). Eligible: {len(eligible_ids)}; "
            f"Blocked/Disqualified: {len(blocked_ids)}."
        ),
        findings=findings,
        metrics={
            "requirement_count": len(requirements),
            "vendor_count": len(vendor_evals),
            "eligible_vendor_count": len(eligible_ids),
            "blocked_vendor_count": len(blocked_ids),
            "linked_bid_run_id": latest_bid.run_id if latest_bid else None,
        },
        confidence=overall_conf,
        citations=all_report_cits[:15],
        generated_at=generated_at,
    )

    report = TechnicalComplianceReport(
        run_id=run_id,
        project_id=safe_project_id,
        rfq_document_id=rfq_record.document_id,
        rfq_filename=rfq_record.sanitized_filename,
        requirements=requirements,
        vendors=vendor_evals,
        integrated_summary=integrated_summary,
        linked_bid_run_id=latest_bid.run_id if latest_bid else None,
        eligible_vendor_ids=eligible_ids,
        blocked_vendor_ids=blocked_ids,
        human_review_alerts=all_alerts,
        overall_confidence=overall_conf,
        agent_result=agent_result,
        generated_at=generated_at,
    )
    save_technical_compliance_run(settings, report)
    return report
