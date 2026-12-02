"""Phase 4 Schedule Risk Intelligence Agent: NetworkX CPM analysis, vendor delivery
simulation, float-absorption calculation, financial exposure estimation, and
unified Bid + Technical + Schedule integration.

Mandatory rules enforced:
- Never hardcode results based on vendor names or IDs.
- Never assume every equipment delay equals a project delay; derive float from DAG.
- Detect cyclic dependencies, missing predecessors, invalid durations, incomplete schedules.
- Use consistent calendar-day units and explicitly document assumptions.
- Never invent delivery dates, delay costs, or schedule activities.
- Missing/unknown delivery commitments trigger human review.
- Treat financial exposure strictly as a scenario estimate from user-provided daily delay cost.
- Preserve mandatory technical compliance gates.
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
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
from app.schemas.project import DocumentRecord
from app.schemas.schedule import ScheduleDependency
from app.schemas.schedule_risk import (
    ScheduleActivityResult,
    ScheduleHumanReviewAlert,
    ScheduleMitigationOption,
    ScheduleRiskReport,
    UnifiedProcurementVendorSummary,
    VendorDeliveryCommitment,
    VendorScheduleSimulation,
)
from app.schemas.technical_compliance import TechnicalComplianceReport
from app.services.bid_extractor import (
    _cite_query,
    _iter_all_text_blocks,
    extract_quotation_structured,
)
from app.services.schedule_cpm import (
    CPMComputationResult,
    ScheduleGraphError,
    simulate_delivery_on_schedule,
    validate_and_compute_cpm,
)
from app.services.schedule_parser import ParsedTaskInput, parse_schedule_file
from app.services.storage import (
    get_document_record,
    get_latest_bid_analysis_run,
    get_latest_technical_compliance_run,
    list_documents,
    list_human_review_decisions,
    load_extracted_document,
    load_stored_document_path,
    save_schedule_risk_run,
)

TRANSIT_ADD_RE = re.compile(
    r"(?:transit|shipping|ddp)[^.\n]{0,40}?\+\s*(\d+)\s*(weeks?|wks?|days?)",
    re.IGNORECASE,
)
TOTAL_WEEKS_RE = re.compile(r"\((\d+(?:\.\d+)?)\s*(?:w|wks?|weeks?)\s*total\)", re.IGNORECASE)
EXPLICIT_DAYS_RE = re.compile(r"(\d+)\s*(?:calendar\s+)?days", re.IGNORECASE)


def _extract_vendor_delivery_commitment(
    settings: Settings,
    doc_rec: DocumentRecord,
) -> VendorDeliveryCommitment:
    """Extract quoted vs predicted delivery commitment from a vendor quotation."""
    extracted = load_extracted_document(settings, doc_rec.document_id)
    if not extracted:
        return VendorDeliveryCommitment(
            vendor_id=doc_rec.vendor_id or f"VND-{doc_rec.document_id[-6:].upper()}",
            vendor_name=doc_rec.vendor_name or doc_rec.sanitized_filename,
            quotation_document_id=doc_rec.document_id,
            quotation_filename=doc_rec.sanitized_filename,
            quoted_delivery_basis="MISSING",
            delivery_status=InformationStatus.MISSING,
            citations=[],
        )

    draft = extract_quotation_structured(
        extracted, doc_rec, settings, use_llm_if_configured=False
    )
    combined_text = "\n".join(txt for _, txt in _iter_all_text_blocks(extracted))

    # Collect delivery-specific citations
    deliv_cits: list[EvidenceCitation] = []
    for ct in draft.commercial_terms:
        if any(k in ct.term_name.lower() for k in ("lead time", "delivery", "incoterm")):
            deliv_cits.extend(ct.citations)
    if not deliv_cits:
        deliv_cits.extend(_cite_query(extracted, "Lead Time", "Delivery Commitment"))
    if not deliv_cits:
        deliv_cits.extend(_cite_query(extracted, "Delivery", "Delivery Commitment"))
    if not deliv_cits:
        deliv_cits.extend(draft.citations[:2])

    quoted_weeks = draft.delivery_lead_time_weeks
    quoted_days: Optional[int] = None
    if quoted_weeks is not None:
        # Prefer explicit exact calendar days if paired with weeks (e.g., "20 weeks (140 days)")
        m_days = re.search(
            rf"{int(quoted_weeks) if quoted_weeks.is_integer() else quoted_weeks}\s*weeks?\s*\((\d+)\s*(?:calendar\s+)?days\)",
            combined_text,
            re.IGNORECASE,
        )
        quoted_days = int(m_days.group(1)) if m_days else int(round(quoted_weeks * 7.0))

    incoterm_code = draft.incoterms.split()[0].upper() if draft.incoterms else None

    if quoted_days is None:
        return VendorDeliveryCommitment(
            vendor_id=draft.vendor_id,
            vendor_name=draft.vendor_name,
            quotation_document_id=doc_rec.document_id,
            quotation_filename=doc_rec.sanitized_filename,
            incoterms=draft.incoterms,
            quoted_delivery_weeks=None,
            quoted_delivery_days=None,
            quoted_delivery_basis="MISSING",
            predicted_site_arrival_days=None,
            predicted_is_estimated=False,
            delivery_status=InformationStatus.MISSING,
            citations=deliv_cits,
        )

    # Distinguish EXW/FOB factory commitments from DDP site-delivered commitments
    if incoterm_code in {"EXW", "FCA", "FOB"}:
        # Check whether quotation states an estimated site transit adder
        m_tot = TOTAL_WEEKS_RE.search(combined_text)
        m_add = TRANSIT_ADD_RE.search(combined_text)
        predicted_days: Optional[int] = None
        if m_tot:
            predicted_days = int(round(float(m_tot.group(1)) * 7.0))
        elif m_add:
            add_val = int(m_add.group(1))
            add_unit = m_add.group(2).lower()
            add_days = add_val * 7 if add_unit.startswith("w") else add_val
            predicted_days = quoted_days + add_days

        return VendorDeliveryCommitment(
            vendor_id=draft.vendor_id,
            vendor_name=draft.vendor_name,
            quotation_document_id=doc_rec.document_id,
            quotation_filename=doc_rec.sanitized_filename,
            incoterms=draft.incoterms,
            quoted_delivery_weeks=quoted_weeks,
            quoted_delivery_days=quoted_days,
            quoted_delivery_basis=f"{incoterm_code} Factory (site transit unconfirmed)",
            predicted_site_arrival_days=predicted_days,
            predicted_is_estimated=True,
            delivery_status=(
                InformationStatus.ESTIMATED
                if predicted_days is not None
                else InformationStatus.MISSING
            ),
            citations=deliv_cits,
        )

    return VendorDeliveryCommitment(
        vendor_id=draft.vendor_id,
        vendor_name=draft.vendor_name,
        quotation_document_id=doc_rec.document_id,
        quotation_filename=doc_rec.sanitized_filename,
        incoterms=draft.incoterms,
        quoted_delivery_weeks=quoted_weeks,
        quoted_delivery_days=quoted_days,
        quoted_delivery_basis=draft.incoterms or "Quoted Lead Time (Incoterms unspecified)",
        predicted_site_arrival_days=quoted_days,
        predicted_is_estimated=(
            draft.delivery_status != InformationStatus.CONFIRMED or draft.incoterms is None
        ),
        delivery_status=(
            InformationStatus.ESTIMATED
            if draft.incoterms is None
            else draft.delivery_status
        ),
        citations=deliv_cits,
    )


def _build_mitigations(
    *,
    commitment: VendorDeliveryCommitment,
    delivery_task_id: Optional[str],
    baseline_tasks: list[ScheduleActivityResult],
    revised_tasks: list[ScheduleActivityResult],
    project_delay_vs_target: int,
    critical_path_shifted: bool,
) -> list[ScheduleMitigationOption]:
    """Generate deterministic evidence-backed schedule mitigations."""
    mitigations: list[ScheduleMitigationOption] = []
    if commitment.predicted_site_arrival_days is None:
        mitigations.append(
            ScheduleMitigationOption(
                mitigation_id=f"mit_{commitment.vendor_id}_confirm_ddp",
                title="Obtain Firm DDP Site Delivery Schedule",
                description=(
                    f"Require {commitment.vendor_name} to provide a firm DDP site arrival commitment "
                    "with milestone dates for engineering, fabrication, FAT, and freight."
                ),
                target_task_ids=[delivery_task_id] if delivery_task_id else [],
                potential_days_recoverable=None,
                evidence_basis="Delivery commitment or site transit duration missing/unconfirmed in quotation.",
                citations=commitment.citations[:2],
            )
        )
        return mitigations

    if commitment.predicted_is_estimated:
        mitigations.append(
            ScheduleMitigationOption(
                mitigation_id=f"mit_{commitment.vendor_id}_convert_ddp",
                title="Convert EXW/Estimated Transit to Guaranteed DDP",
                description=(
                    f"Lock carrier transit duration ({commitment.quoted_delivery_basis}) into a "
                    "guaranteed DDP milestone backed by liquidated damages."
                ),
                target_task_ids=[delivery_task_id] if delivery_task_id else [],
                potential_days_recoverable=None,
                evidence_basis=f"Quotation basis '{commitment.quoted_delivery_basis}' relies on estimated transit.",
                citations=commitment.citations[:2],
            )
        )

    if project_delay_vs_target > 0:
        rev_by_id = {t.task_id: t for t in revised_tasks}
        crit_proc = [
            t
            for t in revised_tasks
            if t.is_critical
            and t.duration_days > 0
            and any(
                k in t.name.lower()
                for k in ("long-lead", "long lead", "freight", "fabrication", "procurement", "delivery")
            )
        ]
        target_ids = [t.task_id for t in crit_proc[:3]] or ([delivery_task_id] if delivery_task_id else [])
        freight_task = next((t for t in revised_tasks if "freight" in t.name.lower()), None)
        recoverable = min(project_delay_vs_target, max(1, freight_task.duration_days // 2)) if freight_task and freight_task.duration_days > 2 else min(project_delay_vs_target, 7)
        mitigations.append(
            ScheduleMitigationOption(
                mitigation_id=f"mit_{commitment.vendor_id}_expedite",
                title="Expedite Long-Lead Components & Dedicated Freight",
                description=(
                    f"Target overrun is {project_delay_vs_target} calendar day(s). "
                    "Evaluate air/expedited sub-supplier freight or parallelizing submittal approval "
                    f"with long-lead material release across {', '.join(target_ids)}."
                ),
                target_task_ids=target_ids,
                potential_days_recoverable=recoverable,
                evidence_basis=(
                    f"CPM critical path delay of {project_delay_vs_target} day(s) past target day"
                    + ("; critical path shifted to delivery branch." if critical_path_shifted else ".")
                ),
                citations=commitment.citations[:2],
            )
        )

        # Parallelize installation / testing shift option if downstream tasks are critical
        downstream_crit = [
            t.task_id
            for t in revised_tasks
            if t.is_critical
            and t.task_id not in set(target_ids)
            and any(k in t.name.lower() for k in ("termination", "testing", "commissioning", "rigging"))
        ]
        if downstream_crit:
            mitigations.append(
                ScheduleMitigationOption(
                    mitigation_id=f"mit_{commitment.vendor_id}_parallel_test",
                    title="Double-Shift Site Terminations & NETA Commissioning",
                    description=(
                        f"Add parallel commissioning crews on downstream critical activities "
                        f"({', '.join(downstream_crit)}) to compress post-delivery float deficit."
                    ),
                    target_task_ids=downstream_crit,
                    potential_days_recoverable=min(project_delay_vs_target, 7),
                    evidence_basis="Downstream installation/testing tasks sit on revised critical path with negative float.",
                    citations=commitment.citations[:1],
                )
            )
    elif critical_path_shifted:
        mitigations.append(
            ScheduleMitigationOption(
                mitigation_id=f"mit_{commitment.vendor_id}_monitor_shift",
                title="Monitor Newly Critical Delivery Path",
                description=(
                    "Revised delivery shifted the critical path onto the equipment branch; "
                    "require bi-weekly factory progress checkpoints."
                ),
                target_task_ids=[delivery_task_id] if delivery_task_id else [],
                potential_days_recoverable=0,
                evidence_basis="CPM critical path shifted compared to baseline schedule.",
                citations=commitment.citations[:1],
            )
        )

    return mitigations


def _simulate_single_vendor(
    *,
    commitment: VendorDeliveryCommitment,
    parsed_tasks: list[ParsedTaskInput],
    dependencies: list[ScheduleDependency],
    baseline: CPMComputationResult,
    daily_delay_cost_usd: Optional[float],
    what_if_delay_days: int,
) -> tuple[VendorScheduleSimulation, list[ScheduleHumanReviewAlert]]:
    """Simulate one vendor's delivery commitment (or missing commitment) on the CPM graph."""
    alerts: list[ScheduleHumanReviewAlert] = []
    reasons: list[str] = []

    if commitment.predicted_site_arrival_days is None:
        reason = (
            f"Missing or unconfirmed DDP site delivery commitment ({commitment.quoted_delivery_basis}); "
            "cannot compute reliable revised completion date without inventing lead time."
        )
        reasons.append(reason)
        alerts.append(
            ScheduleHumanReviewAlert(
                alert_id=f"shr_{commitment.vendor_id}_missing_deliv",
                vendor_id=commitment.vendor_id,
                vendor_name=commitment.vendor_name,
                severity=RiskSeverity.HIGH,
                reason=reason,
                recommended_action="Obtain confirmed DDP site delivery duration in calendar days/weeks.",
                citations=commitment.citations,
            )
        )
        mitigations = _build_mitigations(
            commitment=commitment,
            delivery_task_id=None,
            baseline_tasks=baseline.tasks,
            revised_tasks=[],
            project_delay_vs_target=0,
            critical_path_shifted=False,
        )
        conf = ConfidenceScore.from_counts(
            missing=1,
            cited_items=1 if commitment.citations else 0,
            total_items=1,
            basis="missing_delivery_commitment",
        )
        sim = VendorScheduleSimulation(
            vendor_id=commitment.vendor_id,
            vendor_name=commitment.vendor_name,
            commitment=commitment,
            simulation_status="MISSING_DELIVERY_COMMITMENT",
            risk_level=RiskSeverity.HIGH,
            baseline_project_duration_days=baseline.project_duration_days,
            target_completion_day=baseline.target_completion_day,
            baseline_critical_path_ids=baseline.critical_path_ids,
            daily_delay_cost_usd=daily_delay_cost_usd,
            financial_exposure_note=(
                "Financial exposure cannot be estimated because vendor site delivery commitment is missing."
            ),
            mitigation_options=mitigations,
            flag_for_human_review=True,
            human_review_reasons=reasons,
            confidence=conf,
        )
        return sim, alerts

    (
        deliv_task_id,
        base_deliv_ef,
        rev_deliv_ef,
        branch_float,
        delta_days,
        revised,
        downstream,
    ) = simulate_delivery_on_schedule(
        original_tasks=parsed_tasks,
        dependencies=dependencies,
        baseline=baseline,
        predicted_arrival_days=commitment.predicted_site_arrival_days,
        what_if_delay_days=what_if_delay_days,
    )

    proj_delay_vs_baseline = max(
        0, revised.project_duration_days - baseline.project_duration_days
    )
    proj_delay_vs_target = max(
        0, revised.project_duration_days - baseline.target_completion_day
    )
    delay_absorbed = (
        max(0, min(delta_days, branch_float)) if delta_days > 0 else 0
    )
    cp_shifted = revised.critical_path_ids != baseline.critical_path_ids

    if proj_delay_vs_target > 0 or revised.has_negative_float:
        risk_level = RiskSeverity.CRITICAL if proj_delay_vs_target >= 7 else RiskSeverity.HIGH
    elif proj_delay_vs_baseline > 0 or commitment.predicted_is_estimated or cp_shifted:
        risk_level = RiskSeverity.MEDIUM
    else:
        risk_level = RiskSeverity.LOW

    if commitment.predicted_is_estimated:
        r = f"Site delivery is estimated ({commitment.quoted_delivery_basis}); actual transit time unconfirmed."
        reasons.append(r)
        alerts.append(
            ScheduleHumanReviewAlert(
                alert_id=f"shr_{commitment.vendor_id}_est_deliv",
                vendor_id=commitment.vendor_id,
                vendor_name=commitment.vendor_name,
                severity=RiskSeverity.MEDIUM,
                reason=r,
                recommended_action="Require vendor to confirm DDP transit schedule and Incoterms.",
                citations=commitment.citations,
            )
        )

    if revised.has_negative_float:
        r = (
            f"Revised completion (Day {revised.project_duration_days}) exceeds target milestone "
            f"(Day {baseline.target_completion_day}) by {proj_delay_vs_target} calendar day(s) "
            f"(margin {revised.schedule_margin_days} days)."
        )
        reasons.append(r)
        alerts.append(
            ScheduleHumanReviewAlert(
                alert_id=f"shr_{commitment.vendor_id}_neg_float",
                vendor_id=commitment.vendor_id,
                vendor_name=commitment.vendor_name,
                severity=risk_level,
                reason=r,
                recommended_action="Evaluate expediting mitigation or reject schedule-noncompliant bid.",
                citations=commitment.citations,
            )
        )

    exp_target: Optional[float] = None
    exp_base: Optional[float] = None
    if daily_delay_cost_usd is not None:
        exp_target = round(proj_delay_vs_target * daily_delay_cost_usd, 2)
        exp_base = round(proj_delay_vs_baseline * daily_delay_cost_usd, 2)
        exp_note = (
            f"Scenario estimate at ${daily_delay_cost_usd:,.2f}/day: "
            f"${exp_target:,.2f} vs target ({proj_delay_vs_target}d overrun), "
            f"${exp_base:,.2f} vs baseline ({proj_delay_vs_baseline}d slip). "
            "Estimate only; not guaranteed losses or contractual LDs."
        )
    else:
        exp_note = "Daily delay cost not provided by user; financial exposure not calculated."

    mitigations = _build_mitigations(
        commitment=commitment,
        delivery_task_id=deliv_task_id,
        baseline_tasks=baseline.tasks,
        revised_tasks=revised.tasks,
        project_delay_vs_target=proj_delay_vs_target,
        critical_path_shifted=cp_shifted,
    )

    conf = ConfidenceScore.from_counts(
        confirmed=0 if commitment.predicted_is_estimated else 1,
        estimated=1 if commitment.predicted_is_estimated else 0,
        cited_items=1 if commitment.citations else 0,
        total_items=1,
        basis="deterministic_cpm_schedule_simulation",
    )

    sim = VendorScheduleSimulation(
        vendor_id=commitment.vendor_id,
        vendor_name=commitment.vendor_name,
        commitment=commitment,
        simulation_status="SIMULATED",
        risk_level=risk_level,
        target_delivery_task_id=deliv_task_id,
        baseline_delivery_finish_day=base_deliv_ef,
        revised_delivery_finish_day=rev_deliv_ef,
        delivery_delta_vs_baseline_days=delta_days,
        available_branch_float_days=branch_float,
        delay_absorbed_by_float_days=delay_absorbed,
        baseline_project_duration_days=baseline.project_duration_days,
        revised_project_duration_days=revised.project_duration_days,
        project_delay_vs_baseline_days=proj_delay_vs_baseline,
        project_delay_vs_target_days=proj_delay_vs_target,
        target_completion_day=baseline.target_completion_day,
        revised_schedule_margin_days=revised.schedule_margin_days,
        has_negative_float=revised.has_negative_float,
        critical_path_shifted=cp_shifted,
        baseline_critical_path_ids=baseline.critical_path_ids,
        revised_critical_path_ids=revised.critical_path_ids,
        revised_tasks=revised.tasks,
        affected_downstream_activities=downstream,
        daily_delay_cost_usd=daily_delay_cost_usd,
        estimated_financial_exposure_vs_target_usd=exp_target,
        estimated_financial_exposure_vs_baseline_usd=exp_base,
        financial_exposure_is_estimate=True,
        financial_exposure_note=exp_note,
        mitigation_options=mitigations,
        flag_for_human_review=bool(reasons),
        human_review_reasons=reasons,
        confidence=conf,
    )
    return sim, alerts


def build_unified_procurement_summary(
    *,
    simulations: list[VendorScheduleSimulation],
    bid_report: Optional[BidIntelligenceReport],
    tech_report: Optional[TechnicalComplianceReport],
) -> list[UnifiedProcurementVendorSummary]:
    """Integrate Commercial, Technical, and Schedule results by shared vendor_id."""
    bid_by_id = {v.vendor_id: v for v in bid_report.vendors} if bid_report else {}
    tech_by_id = {v.vendor_id: v for v in tech_report.vendors} if tech_report else {}
    sched_by_id = {s.vendor_id: s for s in simulations}

    lowest_price_vendor_id = (
        (bid_report.lowest_normalized_vendor_id or bid_report.lowest_headline_vendor_id)
        if bid_report
        else None
    )

    all_vendor_ids = list(
        dict.fromkeys([*sched_by_id.keys(), *tech_by_id.keys(), *bid_by_id.keys()])
    )
    rows: list[UnifiedProcurementVendorSummary] = []

    for vid in all_vendor_ids:
        bv = bid_by_id.get(vid)
        tv = tech_by_id.get(vid)
        sv = sched_by_id.get(vid)
        vname = (
            (tv.vendor_name if tv else None)
            or (bv.vendor_name if bv else None)
            or (sv.vendor_name if sv else vid)
        )

        m_passed = tv.mandatory_passed if tv else 0
        m_failed = tv.mandatory_failed if tv else 0
        m_unverified = (
            (tv.mandatory_missing + tv.mandatory_conflicting + tv.mandatory_uncertain)
            if tv
            else 0
        )
        tech_elig = tv.eligibility_status if tv else "NOT_EVALUATED"
        auto_blocked = tv.auto_recommendation_blocked if tv else True
        price_override_blocked = bool(
            vid == lowest_price_vendor_id and auto_blocked and tv is not None
        )

        missing_deliv = sv is not None and sv.simulation_status == "MISSING_DELIVERY_COMMITMENT"
        has_sched_delay = bool(sv and sv.has_negative_float)

        if m_failed > 0:
            unified_status = "DISQUALIFIED_MANDATORY_TECH_FAILURE"
            note = f"Disqualified: {m_failed} mandatory technical failure(s)"
            if price_override_blocked:
                note += " (lowest price override blocked)"
            note += "."
        elif auto_blocked or missing_deliv:
            unified_status = "BLOCKED_UNVERIFIED_SPECS_OR_DELIVERY"
            note = "Recommendation blocked pending missing/unverified technical specifications or delivery commitment."
        elif has_sched_delay:
            unified_status = "ELIGIBLE_TECH_WITH_SCHEDULE_DELAY"
            note = (
                f"Technically eligible, but schedule overruns target by "
                f"{sv.project_delay_vs_target_days} day(s)."
            )
        else:
            unified_status = "ELIGIBLE_ON_SCHEDULE"
            note = "Commercially normalized, technically compliant, and supports target milestone."

        rows.append(
            UnifiedProcurementVendorSummary(
                vendor_id=vid,
                vendor_name=vname,
                currency=bv.currency if bv else "USD",
                quoted_headline_total=bv.quoted_headline_total if bv else None,
                normalized_total_known_and_estimated=(
                    bv.normalized_total_known_and_estimated if bv else None
                ),
                unknown_cost_item_count=bv.unknown_cost_item_count if bv else 0,
                mandatory_passed=m_passed,
                mandatory_failed=m_failed,
                mandatory_unverified=m_unverified,
                technical_eligibility_status=tech_elig,
                auto_recommendation_blocked=auto_blocked,
                price_override_blocked=price_override_blocked,
                quoted_delivery_days=sv.commitment.quoted_delivery_days if sv else None,
                predicted_site_arrival_days=(
                    sv.commitment.predicted_site_arrival_days if sv else None
                ),
                revised_project_duration_days=(
                    sv.revised_project_duration_days if sv else None
                ),
                project_delay_vs_target_days=(
                    sv.project_delay_vs_target_days if sv else None
                ),
                schedule_margin_days=sv.revised_schedule_margin_days if sv else None,
                schedule_risk_level=sv.risk_level if sv else None,
                estimated_financial_exposure_vs_target_usd=(
                    sv.estimated_financial_exposure_vs_target_usd if sv else None
                ),
                unified_status=unified_status,  # type: ignore[arg-type]
                summary_note=note,
            )
        )

    rows.sort(
        key=lambda r: (
            r.unified_status != "ELIGIBLE_ON_SCHEDULE",
            r.mandatory_failed,
            r.project_delay_vs_target_days is None,
            r.project_delay_vs_target_days or 0,
            r.normalized_total_known_and_estimated is None,
            r.normalized_total_known_and_estimated or 0.0,
        )
    )
    return rows


def run_schedule_risk_agent(
    *,
    settings: Settings,
    project_id: str,
    schedule_document_id: Optional[str] = None,
    quotation_document_ids: Optional[list[str]] = None,
    daily_delay_cost_usd: Optional[float] = None,
    target_completion_day_override: Optional[int] = None,
    what_if_delay_days: int = 0,
    what_if_vendor_id: Optional[str] = None,
    persist: bool = True,
) -> ScheduleRiskReport:
    """Run deterministic NetworkX CPM & vendor schedule risk simulation for a project."""
    if daily_delay_cost_usd is not None and (
        not math.isfinite(daily_delay_cost_usd) or daily_delay_cost_usd < 0.0
    ):
        raise SecurityValidationError(
            "daily_delay_cost_usd must be a finite non-negative number.",
            status_code=422,
        )
    if what_if_delay_days < -180 or what_if_delay_days > 365:
        raise SecurityValidationError(
            "what_if_delay_days must be between -180 and 365.",
            status_code=422,
        )
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    project_docs = list_documents(settings, project_id=safe_project_id, active_only=True)
    applied_reviews = list_human_review_decisions(
        settings, safe_project_id, applied_only=True
    )

    if schedule_document_id:
        sched_rec = get_document_record(settings, schedule_document_id)
        if not sched_rec or sched_rec.project_id != safe_project_id:
            raise SecurityValidationError(
                f"Schedule document '{schedule_document_id}' not found in project '{safe_project_id}'.",
                status_code=404,
            )
    else:
        sched_candidates = [
            d for d in project_docs if d.document_type == DocumentType.PROJECT_SCHEDULE
        ]
        sched_rec = sched_candidates[0] if sched_candidates else None

    if not sched_rec:
        raise SecurityValidationError(
            f"No PROJECT_SCHEDULE document uploaded for project '{safe_project_id}'. Upload an XLSX, CSV, or JSON schedule.",
            status_code=400,
        )

    raw_path = load_stored_document_path(settings, sched_rec.document_id)
    if not raw_path:
        raise SecurityValidationError(
            f"Stored schedule file missing for '{sched_rec.document_id}'.",
            status_code=404,
        )

    parsed = parse_schedule_file(raw_path, sched_rec.extension)
    target_day = (
        target_completion_day_override
        if target_completion_day_override is not None
        else parsed.target_completion_day
    )
    graph_valid, issues, baseline = validate_and_compute_cpm(
        parsed.tasks,
        parsed.dependencies,
        target_completion_day=target_day,
        existing_issues=parsed.validation_issues,
    )

    latest_bid = get_latest_bid_analysis_run(settings, safe_project_id)
    latest_tech = get_latest_technical_compliance_run(settings, safe_project_id)
    run_id = f"schedrun_{uuid.uuid4().hex[:12]}"
    generated_at = datetime.now(timezone.utc)

    if not graph_valid or baseline is None:
        alerts = [
            ScheduleHumanReviewAlert(
                alert_id=f"shr_graph_{idx}",
                vendor_id="SCHEDULE",
                vendor_name=sched_rec.sanitized_filename,
                severity=iss.severity,
                reason=f"{iss.issue_type}: {iss.message}",
                recommended_action="Repair schedule dependency/duration anomaly and re-upload.",
                citations=[],
            )
            for idx, iss in enumerate(issues, start=1)
        ]
        conf = ConfidenceScore.from_counts(
            conflicting=len(issues),
            cited_items=0,
            total_items=max(1, len(issues)),
            basis="invalid_schedule_dependency_graph",
        )
        agent_res = AgentResult(
            agent_name=AgentName.SCHEDULE_RISK,
            project_id=safe_project_id,
            status="blocked",
            summary=f"Schedule validation failed with {len(issues)} structural error(s): {issues[0].message}",
            findings=[],
            metrics={"graph_valid": False, "issue_count": len(issues)},
            confidence=conf,
            citations=[],
            generated_at=generated_at,
        )
        report = ScheduleRiskReport(
            run_id=run_id,
            project_id=safe_project_id,
            schedule_document_id=sched_rec.document_id,
            schedule_filename=sched_rec.sanitized_filename,
            source_format=parsed.source_format,
            assumptions=parsed.assumptions,
            graph_valid=False,
            validation_issues=issues,
            target_completion_day=target_day,
            dependencies=parsed.dependencies,
            linked_bid_run_id=latest_bid.run_id if latest_bid else None,
            linked_tech_run_id=latest_tech.run_id if latest_tech else None,
            daily_delay_cost_usd=daily_delay_cost_usd,
            what_if_delay_days_applied=what_if_delay_days,
            human_review_alerts=alerts,
            overall_confidence=conf,
            agent_result=agent_res,
            generated_at=generated_at,
        )
        if persist:
            save_schedule_risk_run(settings, report)
        return report

    # Resolve vendor quotation documents
    if quotation_document_ids:
        quote_recs = []
        for qid in quotation_document_ids:
            rec = get_document_record(settings, qid)
            if not rec or rec.project_id != safe_project_id:
                raise SecurityValidationError(
                    f"Quotation '{qid}' not found in project '{safe_project_id}'.",
                    status_code=404,
                )
            quote_recs.append(rec)
    else:
        quote_recs = [
            d for d in project_docs if d.document_type == DocumentType.VENDOR_QUOTATION
        ]

    simulations: list[VendorScheduleSimulation] = []
    all_alerts: list[ScheduleHumanReviewAlert] = []

    if not quote_recs:
        # Support baseline what-if simulation even before vendor quotes are uploaded
        if what_if_delay_days != 0:
            deliv_task_id, _ = (
                simulate_delivery_on_schedule(
                    original_tasks=parsed.tasks,
                    dependencies=parsed.dependencies,
                    baseline=baseline,
                    predicted_arrival_days=0,
                    what_if_delay_days=0,
                )[0],
                [],
            )
            base_deliv = next(t for t in baseline.tasks if t.task_id == deliv_task_id)
            synth_commit = VendorDeliveryCommitment(
                vendor_id="WHAT_IF",
                vendor_name="Baseline What-If Scenario",
                quotation_document_id=sched_rec.document_id,
                quotation_filename=sched_rec.sanitized_filename,
                quoted_delivery_days=base_deliv.early_finish_day,
                quoted_delivery_basis="Baseline Schedule Milestone",
                predicted_site_arrival_days=base_deliv.early_finish_day,
                predicted_is_estimated=False,
                delivery_status=InformationStatus.CONFIRMED,
                citations=[],
            )
            sim, s_alerts = _simulate_single_vendor(
                commitment=synth_commit,
                parsed_tasks=parsed.tasks,
                dependencies=parsed.dependencies,
                baseline=baseline,
                daily_delay_cost_usd=daily_delay_cost_usd,
                what_if_delay_days=what_if_delay_days,
            )
            simulations.append(sim)
            all_alerts.extend(s_alerts)
        else:
            all_alerts.append(
                ScheduleHumanReviewAlert(
                    alert_id="shr_no_quotations",
                    vendor_id="PROJECT",
                    vendor_name="Project Baseline",
                    severity=RiskSeverity.MEDIUM,
                    reason="No vendor quotations uploaded; computed baseline CPM schedule only.",
                    recommended_action="Upload vendor quotations to simulate vendor delivery impacts.",
                    citations=[],
                )
            )
    else:
        sched_reviews_by_vendor = {
            r.vendor_id: r
            for r in applied_reviews
            if r.target_type == "DELIVERY_COMMITMENT"
            and r.corrected_value_json.get("corrected_numeric_value") is not None
        }
        for q_rec in quote_recs:
            commitment = _extract_vendor_delivery_commitment(settings, q_rec)
            rev = sched_reviews_by_vendor.get(commitment.vendor_id)
            if rev is not None:
                rev_days = int(round(float(rev.corrected_value_json["corrected_numeric_value"])))
                orig_basis = commitment.quoted_delivery_basis
                commitment = commitment.model_copy(
                    update={
                        "quoted_delivery_days": rev_days,
                        "quoted_delivery_weeks": round(rev_days / 7.0, 2),
                        "predicted_site_arrival_days": rev_days,
                        "predicted_is_estimated": not bool(rev.supporting_evidence),
                        "delivery_status": (
                            InformationStatus.CONFIRMED
                            if rev.supporting_evidence
                            else InformationStatus.ESTIMATED
                        ),
                        "quoted_delivery_basis": (
                            f"Verified Review {rev.review_id} ({rev_days}d): {rev.reason} "
                            f"[Original: {orig_basis}]"
                        ),
                        "citations": (commitment.citations + rev.supporting_evidence)[:5],
                    }
                )
            apply_delay = (
                what_if_delay_days
                if (what_if_vendor_id is None or what_if_vendor_id == commitment.vendor_id)
                else 0
            )
            sim, s_alerts = _simulate_single_vendor(
                commitment=commitment,
                parsed_tasks=parsed.tasks,
                dependencies=parsed.dependencies,
                baseline=baseline,
                daily_delay_cost_usd=daily_delay_cost_usd,
                what_if_delay_days=apply_delay,
            )
            simulations.append(sim)
            all_alerts.extend(s_alerts)

    simulations.sort(
        key=lambda s: (
            s.simulation_status != "SIMULATED",
            s.revised_project_duration_days is None,
            s.revised_project_duration_days or 0,
            s.vendor_name,
        )
    )

    unified = build_unified_procurement_summary(
        simulations=simulations,
        bid_report=latest_bid,
        tech_report=latest_tech,
    )

    # Confidence scoring
    if simulations:
        overall_conf = ConfidenceScore.from_counts(
            confirmed=sum(s.confidence.confirmed_fields for s in simulations),
            estimated=sum(s.confidence.estimated_fields for s in simulations),
            missing=sum(s.confidence.missing_fields for s in simulations),
            conflicting=sum(s.confidence.conflicting_fields for s in simulations),
            cited_items=sum(1 for s in simulations if s.commitment.citations),
            total_items=len(simulations),
            basis="deterministic_cpm_schedule_confidence",
        )
    else:
        overall_conf = ConfidenceScore.from_counts(
            confirmed=1, cited_items=1, total_items=1, basis="baseline_schedule_only"
        )

    findings: list[AgentFinding] = []
    all_cits: list[EvidenceCitation] = []
    for sim in simulations:
        all_cits.extend(sim.commitment.citations[:2])
        findings.append(
            AgentFinding(
                finding_id=f"sched_sim_{sim.vendor_id}",
                category="schedule_cpm_simulation",
                title=f"{sim.vendor_name}: {sim.simulation_status}",
                severity=sim.risk_level,
                information_status=sim.commitment.delivery_status,
                compliance_state=ComplianceState.UNKNOWN,
                summary=(
                    f"Arrival Day {sim.commitment.predicted_site_arrival_days} -> "
                    f"Project Finish Day {sim.revised_project_duration_days} "
                    f"(Target {baseline.target_completion_day}, Margin {sim.revised_schedule_margin_days}d)"
                    if sim.revised_project_duration_days is not None
                    else "Missing delivery commitment; schedule impact unknown."
                ),
                metrics={
                    "vendor_id": sim.vendor_id,
                    "revised_project_duration_days": sim.revised_project_duration_days,
                    "project_delay_vs_target_days": sim.project_delay_vs_target_days,
                    "schedule_margin_days": sim.revised_schedule_margin_days,
                    "has_negative_float": sim.has_negative_float,
                },
                citations=sim.commitment.citations[:3],
                confidence=sim.confidence,
            )
        )

    agent_status = (
        "completed"
        if simulations and not any(s.simulation_status == "MISSING_DELIVERY_COMMITMENT" for s in simulations)
        else "insufficient_evidence"
    )
    assumptions = list(parsed.assumptions)
    assumptions.append(
        "Equipment delivery durations are mapped onto the schedule DAG delivery branch without altering independent parallel civil/owner tasks."
    )
    if daily_delay_cost_usd is not None:
        assumptions.append(
            f"Scenario financial exposure uses user-supplied daily delay cost of ${daily_delay_cost_usd:,.2f}/day (estimate only)."
        )
    else:
        assumptions.append(
            "No daily delay cost supplied; financial exposure figures omitted rather than invented."
        )

    agent_res = AgentResult(
        agent_name=AgentName.SCHEDULE_RISK,
        project_id=safe_project_id,
        status=agent_status,
        summary=(
            f"Baseline CPM duration {baseline.project_duration_days}d (target {baseline.target_completion_day}d). "
            f"Simulated {len(simulations)} delivery scenario(s); flagged {len(all_alerts)} human review alert(s)."
        ),
        findings=findings,
        metrics={
            "baseline_project_duration_days": baseline.project_duration_days,
            "target_completion_day": baseline.target_completion_day,
            "baseline_schedule_margin_days": baseline.schedule_margin_days,
            "simulated_vendor_count": len(simulations),
            "human_review_alert_count": len(all_alerts),
        },
        confidence=overall_conf,
        citations=all_cits[:15],
        generated_at=generated_at,
    )

    report = ScheduleRiskReport(
        run_id=run_id,
        project_id=safe_project_id,
        schedule_document_id=sched_rec.document_id,
        schedule_filename=sched_rec.sanitized_filename,
        source_format=parsed.source_format,
        assumptions=assumptions,
        graph_valid=True,
        validation_issues=issues,
        target_completion_day=baseline.target_completion_day,
        baseline_project_duration_days=baseline.project_duration_days,
        baseline_schedule_margin_days=baseline.schedule_margin_days,
        baseline_critical_path_ids=baseline.critical_path_ids,
        baseline_tasks=baseline.tasks,
        dependencies=parsed.dependencies,
        vendor_simulations=simulations,
        unified_summary=unified,
        linked_bid_run_id=latest_bid.run_id if latest_bid else None,
        linked_tech_run_id=latest_tech.run_id if latest_tech else None,
        daily_delay_cost_usd=daily_delay_cost_usd,
        what_if_delay_days_applied=what_if_delay_days,
        human_review_alerts=all_alerts,
        overall_confidence=overall_conf,
        agent_result=agent_res,
        generated_at=generated_at,
    )
    if persist:
        save_schedule_risk_run(settings, report)
    return report
