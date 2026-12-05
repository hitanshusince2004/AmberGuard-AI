"""Phase 5 Unified Decision Engine: cross-agent integrity checking, anti-double-counting
financial & schedule exposure modeling, mandatory technical gating, and explainable ranking.

Mandatory rules enforced:
- Combine Bid, Technical, and Schedule outputs via shared project/vendor/version/run IDs.
- Detect stale agent runs whenever documents update or verified review edits are applied.
- Never double-count overlapping baseline vs target delay exposures or optional adders.
- Never treat missing base prices or unknown daily delay costs as zero.
- Mandatory technical failures or unverified mandatory specs block automatic recommendation.
- Return no automatic recommendation when no vendor is eligible or evidence is incomplete/stale.
- Confidence scores measure evidence completeness and citation grounding only.
"""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import Optional
import uuid

from app.core.config import Settings
from app.core.security import SecurityValidationError, validate_safe_identifier
from app.schemas.agent import AgentFinding, AgentName, AgentResult
from app.schemas.bid_intelligence import BidIntelligenceReport, CostClassification
from app.schemas.common import (
    ComplianceState,
    ConfidenceScore,
    DocumentType,
    EvidenceCitation,
    InformationStatus,
    RiskSeverity,
)
from app.schemas.decision import (
    AgentRunIntegrityRef,
    DecisionVendorCostBreakdown,
    DecisionVendorEvaluation,
    HumanReviewDecisionRecord,
    HumanReviewQueueItem,
    ProcurementDecisionReport,
)
from app.schemas.project import DocumentRecord
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import (
    RequirementClassification,
    TechnicalComplianceReport,
)
from app.services.storage import (
    compute_project_package_fingerprint,
    get_bid_analysis_run,
    get_latest_bid_analysis_run,
    get_latest_schedule_risk_run,
    get_latest_technical_compliance_run,
    get_schedule_risk_run,
    get_technical_compliance_run,
    list_documents,
    list_human_review_decisions,
    save_decision_run,
)


def _check_agent_run_integrity(
    *,
    bid_report: Optional[BidIntelligenceReport],
    tech_report: Optional[TechnicalComplianceReport],
    schedule_report: Optional[ScheduleRiskReport],
    all_docs: list[DocumentRecord],
    applied_reviews: list[HumanReviewDecisionRecord],
    failed_agents: dict[str, str],
) -> tuple[list[AgentRunIntegrityRef], bool, list[str], list[str]]:
    """Validate document version freshness and run linkage across all three specialist agents."""
    doc_by_id = {d.document_id: d for d in all_docs}
    active_docs = [d for d in all_docs if d.is_active_version]

    active_rfqs = {d.document_id for d in active_docs if d.document_type == DocumentType.RFQ}
    active_quotes = {
        d.document_id for d in active_docs if d.document_type == DocumentType.VENDOR_QUOTATION
    }
    active_techs = {
        d.document_id for d in active_docs if d.document_type == DocumentType.TECHNICAL_SUBMITTAL
    }
    active_scheds = {
        d.document_id for d in active_docs if d.document_type == DocumentType.PROJECT_SCHEDULE
    }

    stale_warnings: list[str] = []
    partial_warnings: list[str] = []
    refs: list[AgentRunIntegrityRef] = []

    def _version_map(doc_ids: list[str]) -> dict[str, int]:
        return {
            did: doc_by_id[did].document_version
            for did in doc_ids
            if did in doc_by_id
        }

    def _check_docs_active_and_covered(
        label: str,
        ref_ids: list[str],
        expected_active_sets: list[tuple[str, set[str]]],
    ) -> list[str]:
        reasons: list[str] = []
        for did in ref_ids:
            drec = doc_by_id.get(did)
            if drec is None:
                reasons.append(f"{label} references unknown document '{did}'.")
            elif not drec.is_active_version:
                reasons.append(
                    f"{label} evaluated superseded v{drec.document_version} of {drec.sanitized_filename} ({did})."
                )
        ref_set = set(ref_ids)
        for type_label, active_set in expected_active_sets:
            missing = sorted(active_set - ref_set)
            if missing:
                names = [
                    f"{doc_by_id[m].sanitized_filename} (v{doc_by_id[m].document_version})"
                    for m in missing
                    if m in doc_by_id
                ]
                reasons.append(
                    f"New active {type_label} document(s) uploaded after {label} run: {', '.join(names)}."
                )
        return reasons

    # 1. Bid Intelligence Integrity
    if "bid_intelligence" in failed_agents:
        err = failed_agents["bid_intelligence"]
        partial_warnings.append(f"Bid Intelligence failed: {err}")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.BID_INTELLIGENCE,
                status="failed",
                is_stale=False,
                error_message=err,
            )
        )
    elif bid_report is None:
        if active_quotes:
            partial_warnings.append("Bid Intelligence has not been executed yet.")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.BID_INTELLIGENCE,
                status="missing",
            )
        )
    else:
        bid_doc_ids = [v.quotation_document_id for v in bid_report.vendors]
        if bid_report.rfq_baseline and bid_report.rfq_baseline.rfq_document_id:
            bid_doc_ids.append(bid_report.rfq_baseline.rfq_document_id)
        reasons = _check_docs_active_and_covered(
            "Bid Intelligence",
            bid_doc_ids,
            [("RFQ", active_rfqs), ("quotation", active_quotes)],
        )
        for rev in applied_reviews:
            if rev.target_type == "BID_COST_ADJUSTMENT" and rev.created_at > bid_report.generated_at:
                reasons.append(
                    f"Verified cost review {rev.review_id} was recorded after Bid run {bid_report.run_id}."
                )
        stale_warnings.extend(reasons)
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.BID_INTELLIGENCE,
                run_id=bid_report.run_id,
                status=bid_report.agent_result.status,
                generated_at=bid_report.generated_at,
                referenced_document_ids=bid_doc_ids,
                referenced_document_versions=_version_map(bid_doc_ids),
                is_stale=bool(reasons),
                stale_reasons=reasons,
            )
        )

    # 2. Technical Compliance Integrity
    if "technical_compliance" in failed_agents:
        err = failed_agents["technical_compliance"]
        partial_warnings.append(f"Technical Compliance failed: {err}")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.TECHNICAL_COMPLIANCE,
                status="failed",
                error_message=err,
            )
        )
    elif tech_report is None:
        if active_techs:
            partial_warnings.append("Technical Compliance has not been executed yet.")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.TECHNICAL_COMPLIANCE,
                status="missing",
            )
        )
    else:
        tech_doc_ids = [v.submittal_document_id for v in tech_report.vendors]
        if tech_report.rfq_document_id:
            tech_doc_ids.append(tech_report.rfq_document_id)
        reasons = _check_docs_active_and_covered(
            "Technical Compliance",
            tech_doc_ids,
            [("RFQ", active_rfqs), ("technical submittal", active_techs)],
        )
        if bid_report and tech_report.linked_bid_run_id != bid_report.run_id:
            reasons.append(
                f"Technical run {tech_report.run_id} links to bid run {tech_report.linked_bid_run_id or 'None'} instead of latest {bid_report.run_id}."
            )
        for rev in applied_reviews:
            if (
                rev.target_type == "TECHNICAL_SPEC_VERIFICATION"
                and rev.created_at > tech_report.generated_at
            ):
                reasons.append(
                    f"Verified technical clarification {rev.review_id} was recorded after Tech run {tech_report.run_id}."
                )
        stale_warnings.extend(reasons)
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.TECHNICAL_COMPLIANCE,
                run_id=tech_report.run_id,
                status=tech_report.agent_result.status,
                generated_at=tech_report.generated_at,
                referenced_document_ids=tech_doc_ids,
                referenced_document_versions=_version_map(tech_doc_ids),
                is_stale=bool(reasons),
                stale_reasons=reasons,
            )
        )

    # 3. Schedule Risk Integrity
    if "schedule_risk" in failed_agents:
        err = failed_agents["schedule_risk"]
        partial_warnings.append(f"Schedule Risk failed: {err}")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.SCHEDULE_RISK,
                status="failed",
                error_message=err,
            )
        )
    elif schedule_report is None:
        if active_scheds:
            partial_warnings.append("Schedule Risk Intelligence has not been executed yet.")
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.SCHEDULE_RISK,
                status="missing",
            )
        )
    else:
        sched_doc_ids = [schedule_report.schedule_document_id] + [
            s.commitment.quotation_document_id
            for s in schedule_report.vendor_simulations
            if s.commitment.quotation_document_id != schedule_report.schedule_document_id
        ]
        reasons = _check_docs_active_and_covered(
            "Schedule Risk",
            sched_doc_ids,
            [("project schedule", active_scheds), ("quotation", active_quotes)],
        )
        if not schedule_report.graph_valid:
            partial_warnings.append(
                "Uploaded project schedule contains structural dependency or duration errors."
            )
        if bid_report and schedule_report.linked_bid_run_id != bid_report.run_id:
            reasons.append(
                f"Schedule run {schedule_report.run_id} links to bid run {schedule_report.linked_bid_run_id or 'None'} instead of latest {bid_report.run_id}."
            )
        if tech_report and schedule_report.linked_tech_run_id != tech_report.run_id:
            reasons.append(
                f"Schedule run {schedule_report.run_id} links to technical run {schedule_report.linked_tech_run_id or 'None'} instead of latest {tech_report.run_id}."
            )
        for rev in applied_reviews:
            if (
                rev.target_type == "DELIVERY_COMMITMENT"
                and rev.created_at > schedule_report.generated_at
            ):
                reasons.append(
                    f"Verified delivery review {rev.review_id} was recorded after Schedule run {schedule_report.run_id}."
                )
        stale_warnings.extend(reasons)
        refs.append(
            AgentRunIntegrityRef(
                agent_name=AgentName.SCHEDULE_RISK,
                run_id=schedule_report.run_id,
                status=schedule_report.agent_result.status,
                generated_at=schedule_report.generated_at,
                referenced_document_ids=sched_doc_ids,
                referenced_document_versions=_version_map(sched_doc_ids),
                is_stale=bool(reasons),
                stale_reasons=reasons,
            )
        )

    any_stale = any(r.is_stale for r in refs)
    return refs, any_stale, stale_warnings, partial_warnings


def _build_human_review_queue(
    *,
    bid_report: Optional[BidIntelligenceReport],
    tech_report: Optional[TechnicalComplianceReport],
    schedule_report: Optional[ScheduleRiskReport],
    vendor_evals: list[DecisionVendorEvaluation],
    reviews: list[HumanReviewDecisionRecord],
) -> list[HumanReviewQueueItem]:
    """Assemble prioritized cross-agent review items enriched with persisted review state."""
    latest_review_by_target: dict[tuple[str, str], HumanReviewDecisionRecord] = {}
    for rev in sorted(reviews, key=lambda r: r.created_at):
        latest_review_by_target[(rev.vendor_id, rev.target_key)] = rev

    def _status_for(
        vendor_id: str, target_key: str, *, mandatory_locked: bool = False
    ) -> tuple[str, Optional[str]]:
        rev = latest_review_by_target.get((vendor_id, target_key))
        if rev is not None:
            if rev.status == "APPLIED":
                return "RESOLVED_VERIFIED", rev.review_id
            if rev.status == "RECORDED_REJECTION":
                return "REJECTED_BY_REVIEWER", rev.review_id
            if rev.status == "REJECTED_POLICY_BLOCK":
                return "BLOCKED_MANDATORY", rev.review_id
        if mandatory_locked:
            return "BLOCKED_MANDATORY", None
        return "OPEN", None

    queue: list[HumanReviewQueueItem] = []
    seen_ids: set[tuple[str, str, str]] = set()

    if bid_report:
        for v in bid_report.vendors:
            for hc in v.hidden_costs:
                if hc.cost_classification == CostClassification.UNKNOWN or hc.flag_for_human_review:
                    key = ("bid_intelligence", v.vendor_id, hc.item_id)
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                    r_stat, r_id = _status_for(v.vendor_id, hc.item_id)
                    queue.append(
                        HumanReviewQueueItem(
                            queue_item_id=f"q_bid_{v.vendor_id}_{hc.item_id}",
                            source_agent="bid_intelligence",
                            target_type="BID_COST_ADJUSTMENT",
                            target_key=hc.item_id,
                            vendor_id=v.vendor_id,
                            vendor_name=v.vendor_name,
                            severity=hc.severity,
                            title=hc.title,
                            reason=hc.description,
                            recommended_action="Supply verified commercial cost or exclusion clarification with supporting quote citation.",
                            original_extracted_value=(
                                f"{hc.currency} {hc.estimated_amount:,.2f}"
                                if hc.estimated_amount is not None
                                else "UNKNOWN"
                            ),
                            review_status=r_stat,  # type: ignore[arg-type]
                            latest_review_id=r_id,
                            citations=hc.citations[:2],
                        )
                    )
            for cf in v.conflicts:
                key = ("bid_intelligence", v.vendor_id, cf.conflict_id)
                if key in seen_ids:
                    continue
                seen_ids.add(key)
                r_stat, r_id = _status_for(v.vendor_id, cf.conflict_id)
                queue.append(
                    HumanReviewQueueItem(
                        queue_item_id=f"q_bid_conf_{v.vendor_id}_{cf.conflict_id}",
                        source_agent="bid_intelligence",
                        target_type="GENERAL_RISK_REVIEW",
                        target_key=cf.conflict_id,
                        vendor_id=v.vendor_id,
                        vendor_name=v.vendor_name,
                        severity=cf.severity,
                        title=cf.topic,
                        reason=cf.summary,
                        recommended_action="Confirm binding commercial figure or contractual term via addendum.",
                        original_extracted_value="CONFLICTING",
                        review_status=r_stat,  # type: ignore[arg-type]
                        latest_review_id=r_id,
                        citations=cf.citations[:2],
                    )
                )

    if tech_report:
        for v in tech_report.vendors:
            for chk in v.checks:
                if chk.classification != RequirementClassification.COMPLIANT and (
                    chk.is_mandatory or chk.flag_for_human_review
                ):
                    key = ("technical_compliance", v.vendor_id, chk.requirement_id)
                    if key in seen_ids:
                        continue
                    seen_ids.add(key)
                    is_hard_fail = (
                        chk.is_mandatory
                        and chk.compliance_state == ComplianceState.NON_COMPLIANT
                    )
                    r_stat, r_id = _status_for(
                        v.vendor_id, chk.requirement_id, mandatory_locked=is_hard_fail
                    )
                    queue.append(
                        HumanReviewQueueItem(
                            queue_item_id=f"q_tech_{v.vendor_id}_{chk.requirement_id}",
                            source_agent="technical_compliance",
                            target_type="TECHNICAL_SPEC_VERIFICATION",
                            target_key=chk.requirement_id,
                            vendor_id=v.vendor_id,
                            vendor_name=v.vendor_name,
                            severity=(
                                RiskSeverity.CRITICAL if is_hard_fail else RiskSeverity.HIGH
                            ),
                            title=f"{chk.requirement_id}: {chk.title} ({chk.classification.value})",
                            reason=chk.explanation,
                            recommended_action=(
                                "Mandatory requirement FAILED; cannot be waived by reviewer approval. Require redesigned submittal v2."
                                if is_hard_fail
                                else "Provide evidence-backed technical parameter value with verified submittal citation."
                            ),
                            original_extracted_value=chk.proposed_raw or "MISSING",
                            mandatory_non_overridable=is_hard_fail,
                            review_status=r_stat,  # type: ignore[arg-type]
                            latest_review_id=r_id,
                            citations=(chk.vendor_citations + chk.rfq_citations)[:2],
                        )
                    )

    if schedule_report:
        for sim in schedule_report.vendor_simulations:
            if sim.flag_for_human_review or sim.simulation_status == "MISSING_DELIVERY_COMMITMENT":
                target_key = sim.vendor_id
                r_stat, r_id = _status_for(sim.vendor_id, target_key)
                sev = sim.risk_level
                reason = (
                    "; ".join(sim.human_review_reasons)
                    if sim.human_review_reasons
                    else "Delivery schedule risk requires human confirmation."
                )
                queue.append(
                    HumanReviewQueueItem(
                        queue_item_id=f"q_sched_{sim.vendor_id}",
                        source_agent="schedule_risk",
                        target_type="DELIVERY_COMMITMENT",
                        target_key=target_key,
                        vendor_id=sim.vendor_id,
                        vendor_name=sim.vendor_name,
                        severity=sev,
                        title=f"Delivery Commitment Review ({sim.commitment.quoted_delivery_basis})",
                        reason=reason,
                        recommended_action="Supply verified DDP calendar delivery duration (days) with supporting vendor confirmation.",
                        original_extracted_value=(
                            f"{sim.commitment.predicted_site_arrival_days}d"
                            if sim.commitment.predicted_site_arrival_days is not None
                            else "MISSING"
                        ),
                        review_status=r_stat,  # type: ignore[arg-type]
                        latest_review_id=r_id,
                        citations=sim.commitment.citations[:2],
                    )
                )

    for ev in vendor_evals:
        if ev.cost_breakdown.schedule_exposure_status == "UNKNOWN_DAILY_DELAY_COST":
            queue.append(
                HumanReviewQueueItem(
                    queue_item_id=f"q_dec_delaycost_{ev.vendor_id}",
                    source_agent="decision_engine",
                    target_type="GENERAL_RISK_REVIEW",
                    target_key=f"daily_delay_cost_{ev.vendor_id}",
                    vendor_id=ev.vendor_id,
                    vendor_name=ev.vendor_name,
                    severity=RiskSeverity.HIGH,
                    title="Daily Delay Cost Required to Quantify Overrun Exposure",
                    reason=(
                        f"Vendor overruns contractual target completion by "
                        f"{ev.cost_breakdown.target_overrun_days} day(s), but daily delay cost is UNKNOWN."
                    ),
                    recommended_action="Enter project daily_delay_cost_usd and re-run Decision Engine to compute total exposure.",
                    original_extracted_value="UNKNOWN",
                    review_status="OPEN",
                    citations=ev.citations[:1],
                )
            )

    sev_order = {
        RiskSeverity.CRITICAL: 0,
        RiskSeverity.HIGH: 1,
        RiskSeverity.MEDIUM: 2,
        RiskSeverity.LOW: 3,
    }
    queue.sort(key=lambda item: (item.review_status != "OPEN", sev_order[item.severity], item.vendor_id))
    return queue


def run_decision_engine(
    *,
    settings: Settings,
    project_id: str,
    bid_run_id: Optional[str] = None,
    tech_run_id: Optional[str] = None,
    schedule_run_id: Optional[str] = None,
    daily_delay_cost_usd: Optional[float] = None,
    clear_daily_delay_cost: bool = False,
    failed_agents: Optional[dict[str, str]] = None,
    persist: bool = True,
) -> ProcurementDecisionReport:
    """Synthesize Bid, Technical Compliance, and Schedule Risk runs into an auditable decision."""
    if daily_delay_cost_usd is not None and (
        not math.isfinite(daily_delay_cost_usd) or daily_delay_cost_usd < 0.0
    ):
        raise SecurityValidationError(
            "daily_delay_cost_usd must be a finite non-negative number.",
            status_code=422,
        )
    safe_project_id = validate_safe_identifier(project_id, "project_id")
    all_docs = list_documents(settings, project_id=safe_project_id, active_only=False)
    all_reviews = list_human_review_decisions(settings, safe_project_id, applied_only=False)
    applied_reviews = [r for r in all_reviews if r.status == "APPLIED"]

    bid_report = (
        get_bid_analysis_run(settings, safe_project_id, bid_run_id)
        if bid_run_id
        else get_latest_bid_analysis_run(settings, safe_project_id)
    )
    if bid_run_id and bid_report is None:
        raise SecurityValidationError(
            f"Bid analysis run '{bid_run_id}' not found in project '{safe_project_id}'.",
            status_code=404,
        )

    tech_report = (
        get_technical_compliance_run(settings, safe_project_id, tech_run_id)
        if tech_run_id
        else get_latest_technical_compliance_run(settings, safe_project_id)
    )
    if tech_run_id and tech_report is None:
        raise SecurityValidationError(
            f"Technical compliance run '{tech_run_id}' not found in project '{safe_project_id}'.",
            status_code=404,
        )

    schedule_report = (
        get_schedule_risk_run(settings, safe_project_id, schedule_run_id)
        if schedule_run_id
        else get_latest_schedule_risk_run(settings, safe_project_id)
    )
    if schedule_run_id and schedule_report is None:
        raise SecurityValidationError(
            f"Schedule risk run '{schedule_run_id}' not found in project '{safe_project_id}'.",
            status_code=404,
        )

    agent_refs, any_stale, stale_warnings, partial_warnings = _check_agent_run_integrity(
        bid_report=bid_report,
        tech_report=tech_report,
        schedule_report=schedule_report,
        all_docs=all_docs,
        applied_reviews=all_reviews,
        failed_agents=failed_agents or {},
    )

    all_three_present = (
        bid_report is not None
        and tech_report is not None
        and schedule_report is not None
        and schedule_report.graph_valid
        and not (failed_agents or {})
    )
    if failed_agents or bid_report is None or tech_report is None or schedule_report is None or (schedule_report and not schedule_report.graph_valid):
        package_integrity_status = (
            "PARTIAL_AGENT_FAILURE"
            if (failed_agents or (schedule_report is not None and not schedule_report.graph_valid))
            else "INSUFFICIENT_EVIDENCE"
        )
    elif any_stale:
        package_integrity_status = "STALE_NEEDS_RERUN"
    else:
        package_integrity_status = "VALID"

    effective_daily_cost = (
        None
        if clear_daily_delay_cost
        else (
            daily_delay_cost_usd
            if daily_delay_cost_usd is not None
            else (schedule_report.daily_delay_cost_usd if schedule_report else None)
        )
    )

    bid_by_id = {v.vendor_id: v for v in bid_report.vendors} if bid_report else {}
    tech_by_id = {v.vendor_id: v for v in tech_report.vendors} if tech_report else {}
    sched_by_id = (
        {s.vendor_id: s for s in schedule_report.vendor_simulations}
        if schedule_report
        else {}
    )
    rejected_reviews_by_vendor = {
        r.vendor_id: r
        for r in all_reviews
        if r.decision_action == "CONFIRM_REJECT" and r.status == "RECORDED_REJECTION"
    }

    lowest_price_vid = (
        (bid_report.lowest_normalized_vendor_id or bid_report.lowest_headline_vendor_id)
        if bid_report
        else None
    )

    all_vendor_ids = list(
        dict.fromkeys([*bid_by_id.keys(), *tech_by_id.keys(), *sched_by_id.keys()])
    )

    pre_evals: list[DecisionVendorEvaluation] = []
    for vid in all_vendor_ids:
        bv = bid_by_id.get(vid)
        tv = tech_by_id.get(vid)
        sv = sched_by_id.get(vid)
        vname = (
            (tv.vendor_name if tv else None)
            or (bv.vendor_name if bv else None)
            or (sv.vendor_name if sv else vid)
        )
        currency = bv.currency if bv else "USD"

        # Commercial figures (never treat missing base price as 0)
        quoted_headline = bv.quoted_headline_total if bv else None
        confirmed_base = bv.confirmed_base_cost if bv else None
        double_counting_guards: list[str] = []

        est_commercial_adj = 0.0
        if bv:
            excluded_sched_overlap = sum(
                hc.estimated_amount or 0.0
                for hc in bv.hidden_costs
                if hc.category == "schedule_delay"
                and hc.cost_classification == CostClassification.ESTIMATED
                and hc.included_in_normalized_total
            )
            est_commercial_adj = round(
                max(0.0, bv.estimated_adjustments_total - excluded_sched_overlap), 2
            )
            if excluded_sched_overlap > 0:
                double_counting_guards.append(
                    f"Removed ${excluded_sched_overlap:,.2f} overlapping schedule_delay line from Bid adjustments because Schedule Agent computes time exposure."
                )

        double_counting_guards.append(
            "Excluded optional_adders_total from normalized landed cost to avoid double-counting optional items."
        )

        normalized_landed = (
            round(confirmed_base + est_commercial_adj, 2)
            if confirmed_base is not None
            else None
        )
        unknown_comm_count = bv.unknown_cost_item_count if bv else 0

        # Schedule figures (distinguish baseline slip vs contractual target overrun)
        baseline_delay_days = sv.project_delay_vs_baseline_days if sv else None
        target_overrun_days = sv.project_delay_vs_target_days if sv else None

        sched_exp_baseline: Optional[float] = None
        sched_exp_target: Optional[float] = None
        if sv is None or (schedule_report and not schedule_report.graph_valid):
            sched_exp_status = "NOT_EVALUATED"
        elif sv.simulation_status != "SIMULATED":
            sched_exp_status = "UNKNOWN_DELIVERY_COMMITMENT"
        elif (target_overrun_days or 0) == 0:
            sched_exp_status = "CONFIRMED_ZERO_OVERRUN"
            sched_exp_target = 0.0
            if effective_daily_cost is not None and baseline_delay_days is not None:
                sched_exp_baseline = round(baseline_delay_days * effective_daily_cost, 2)
        elif effective_daily_cost is None:
            sched_exp_status = "UNKNOWN_DAILY_DELAY_COST"
            sched_exp_target = None
        else:
            sched_exp_status = "ESTIMATED_FROM_USER_RATE"
            sched_exp_target = round((target_overrun_days or 0) * effective_daily_cost, 2)
            if baseline_delay_days is not None:
                sched_exp_baseline = round(baseline_delay_days * effective_daily_cost, 2)

        double_counting_guards.append(
            "Total exposure includes contractual target overrun exposure only (not summed with baseline slip exposure)."
        )

        has_unquantified_sched = sched_exp_status in {
            "UNKNOWN_DAILY_DELAY_COST",
            "UNKNOWN_DELIVERY_COMMITMENT",
            "NOT_EVALUATED",
        }
        has_unquantified = (unknown_comm_count > 0) or has_unquantified_sched or (normalized_landed is None)

        total_exposure: Optional[float] = None
        if normalized_landed is not None and not has_unquantified_sched:
            total_exposure = round(normalized_landed + (sched_exp_target or 0.0), 2)

        if normalized_landed is None:
            exp_completeness = "MISSING"
        elif has_unquantified:
            exp_completeness = "PARTIAL_UNKNOWN_COSTS"
        elif est_commercial_adj > 0 or (sched_exp_target or 0.0) > 0:
            exp_completeness = "ESTIMATED"
        else:
            exp_completeness = "CONFIRMED"

        cost_breakdown = DecisionVendorCostBreakdown(
            quoted_headline_total=quoted_headline,
            confirmed_base_cost=confirmed_base,
            estimated_commercial_adjustments=est_commercial_adj,
            normalized_landed_cost=normalized_landed,
            optional_adders_excluded=bv.optional_adders_total if bv else 0.0,
            unknown_commercial_cost_count=unknown_comm_count,
            commercial_cost_status=bv.cost_completeness_status if bv else InformationStatus.MISSING,
            baseline_delay_days=baseline_delay_days,
            target_overrun_days=target_overrun_days,
            daily_delay_cost_usd=effective_daily_cost,
            schedule_exposure_vs_baseline_usd=sched_exp_baseline,
            schedule_exposure_vs_target_usd=sched_exp_target,
            schedule_exposure_status=sched_exp_status,  # type: ignore[arg-type]
            total_estimated_procurement_exposure_usd=total_exposure,
            exposure_completeness_status=exp_completeness,  # type: ignore[arg-type]
            has_unquantified_risks=has_unquantified,
            double_counting_guards=double_counting_guards,
        )

        # Calculation trace & explanations
        calc_trace: list[str] = []
        if confirmed_base is not None:
            calc_trace.append(
                f"Confirmed Base Cost: {currency} {confirmed_base:,.2f}"
                + (
                    f" (Headline Quoted: {currency} {quoted_headline:,.2f})"
                    if quoted_headline is not None
                    else ""
                )
            )
            calc_trace.append(
                f"Normalized Landed Cost = {confirmed_base:,.2f} + {est_commercial_adj:,.2f} (Est. Adjustments) = {currency} {normalized_landed:,.2f}"
            )
        else:
            calc_trace.append("Confirmed Base Cost is MISSING; normalized landed cost cannot be totaled.")
        if unknown_comm_count > 0:
            calc_trace.append(
                f"Unquantified Commercial Unknowns: {unknown_comm_count} excluded/unpriced item(s) not defaulted to $0."
            )
        if sv and sv.simulation_status == "SIMULATED":
            calc_trace.append(
                f"Schedule Impact: Arrival Day {sv.commitment.predicted_site_arrival_days} -> "
                f"Finish Day {sv.revised_project_duration_days} "
                f"(+{baseline_delay_days or 0}d vs baseline {sv.baseline_project_duration_days}d; "
                f"+{target_overrun_days or 0}d beyond target Day {sv.target_completion_day}; "
                f"Absorbed Float {sv.delay_absorbed_by_float_days or 0}d)."
            )
            if sched_exp_status == "CONFIRMED_ZERO_OVERRUN":
                calc_trace.append("Target Overrun Schedule Exposure = $0.00 (completes on or before target).")
            elif sched_exp_status == "UNKNOWN_DAILY_DELAY_COST":
                calc_trace.append(
                    f"Schedule Overrun Exposure = UNKNOWN ({target_overrun_days}d overrun x unprovided daily delay cost; NOT assumed $0)."
                )
            elif sched_exp_target is not None and effective_daily_cost is not None:
                calc_trace.append(
                    f"Target Overrun Schedule Exposure = {target_overrun_days}d x ${effective_daily_cost:,.2f}/day = ${sched_exp_target:,.2f}."
                )
        if total_exposure is not None:
            calc_trace.append(
                f"Total Estimated Procurement Exposure = {currency} {total_exposure:,.2f} ({exp_completeness})."
            )
        else:
            calc_trace.append(
                f"Total Estimated Procurement Exposure = INCOMPLETE / UNKNOWN ({exp_completeness})."
            )

        m_passed = tv.mandatory_passed if tv else 0
        m_failed = tv.mandatory_failed if tv else 0
        m_unverified = (
            (tv.mandatory_missing + tv.mandatory_conflicting + tv.mandatory_uncertain)
            if tv
            else 0
        )
        price_override_blocked = bool(
            vid == lowest_price_vid and (m_failed > 0 or m_unverified > 0)
        )

        decision_reasons: list[str] = []
        rejection_reasons: list[str] = []
        review_flags: list[str] = []

        if bv and bv.human_review_reasons:
            review_flags.extend(bv.human_review_reasons)
        if tv and tv.human_review_reasons:
            review_flags.extend(tv.human_review_reasons)
        if sv and sv.human_review_reasons:
            review_flags.extend(sv.human_review_reasons)
        if sched_exp_status == "UNKNOWN_DAILY_DELAY_COST":
            review_flags.append(
                f"Target schedule overrun of {target_overrun_days}d cannot be monetized until user supplies daily_delay_cost_usd."
            )

        explicit_reject = rejected_reviews_by_vendor.get(vid)

        # Eligibility determination
        is_disqualified = m_failed > 0 or explicit_reject is not None
        missing_agent_block = (
            bv is None
            or tv is None
            or sv is None
            or (schedule_report is not None and not schedule_report.graph_valid)
            or not all_three_present
        )
        unverified_block = (
            m_unverified > 0
            or normalized_landed is None
            or (sv is not None and sv.simulation_status != "SIMULATED")
        )

        if m_failed > 0:
            disq_flag = True
            eligible = False
            status_label = "DISQUALIFIED"
            rejection_reasons.extend(tv.blocking_reasons if tv else [])
            if price_override_blocked:
                rejection_reasons.append(
                    "Cheapest commercial bid CANNOT override mandatory technical non-compliance."
                )
        elif explicit_reject is not None:
            disq_flag = False
            eligible = False
            status_label = "DISQUALIFIED"
            rejection_reasons.append(
                f"Rejected by human reviewer ({explicit_reject.reviewer_name}): {explicit_reject.reason}"
            )
        elif missing_agent_block or unverified_block:
            disq_flag = False
            eligible = False
            status_label = "HOLD_MISSING_INFO"
            if tv and tv.blocking_reasons:
                rejection_reasons.extend(tv.blocking_reasons)
            if sv and sv.simulation_status != "SIMULATED":
                rejection_reasons.append(
                    "Schedule impact unverified because site delivery commitment is missing."
                )
            if normalized_landed is None:
                rejection_reasons.append("Confirmed commercial base price is missing.")
            if missing_agent_block and (bv is None or tv is None or sv is None):
                rejection_reasons.append(
                    "Vendor was not covered across all three required specialist agents."
                )
        else:
            disq_flag = False
            eligible = True
            if has_unquantified:
                status_label = "CONDITIONAL_REVIEW"
                decision_reasons.append(
                    "Technically compliant, but unquantified unknown cost or overrun delay exposure requires human verification."
                )
            else:
                status_label = "ELIGIBLE_ALTERNATIVE"
                decision_reasons.append(
                    "Passes all mandatory technical checks with verified commercial and schedule inputs."
                )

        # Aggregate citations & evidence-based confidence (never measured accuracy)
        vendor_cits: list[EvidenceCitation] = []
        seen_cid: set[str] = set()
        for src_cit in (
            (bv.citations[:4] if bv else [])
            + (tv.vendor_citations[:4] if tv else [])
            + (sv.commitment.citations[:3] if sv else [])
        ):
            if src_cit.citation_id not in seen_cid:
                seen_cid.add(src_cit.citation_id)
                vendor_cits.append(src_cit)

        sub_confs = [c for c in (bv.confidence if bv else None, tv.confidence if tv else None, sv.confidence if sv else None) if c is not None]
        if sub_confs:
            conf = ConfidenceScore.from_counts(
                confirmed=sum(c.confirmed_fields for c in sub_confs),
                estimated=sum(c.estimated_fields for c in sub_confs),
                missing=sum(c.missing_fields for c in sub_confs) + (1 if sched_exp_status == "UNKNOWN_DAILY_DELAY_COST" else 0),
                conflicting=sum(c.conflicting_fields for c in sub_confs),
                cited_items=sum(1 for c in sub_confs if c.citation_coverage > 0),
                total_items=len(sub_confs),
                basis="cross_agent_evidence_completeness_not_accuracy",
            )
        else:
            conf = ConfidenceScore.from_counts(
                missing=1, total_items=1, basis="insufficient_agent_outputs"
            )

        vendor_applied_rev_ids = [
            r.review_id for r in applied_reviews if r.vendor_id == vid
        ]

        pre_evals.append(
            DecisionVendorEvaluation(
                vendor_id=vid,
                vendor_name=vname,
                currency=currency,
                eligible=eligible,
                decision_status=status_label,  # type: ignore[arg-type]
                disqualified_for_mandatory_non_compliance=disq_flag,
                price_override_blocked=price_override_blocked,
                mandatory_passed=m_passed,
                mandatory_failed=m_failed,
                mandatory_unverified=m_unverified,
                technical_eligibility_status=tv.eligibility_status if tv else "NOT_EVALUATED",
                schedule_simulation_status=sv.simulation_status if sv else "NOT_EVALUATED",
                quoted_delivery_days=sv.commitment.quoted_delivery_days if sv else None,
                predicted_site_arrival_days=sv.commitment.predicted_site_arrival_days if sv else None,
                revised_project_duration_days=sv.revised_project_duration_days if sv else None,
                schedule_margin_days=sv.revised_schedule_margin_days if sv else None,
                cost_breakdown=cost_breakdown,
                applied_review_ids=vendor_applied_rev_ids,
                decision_reasons=decision_reasons,
                rejection_reasons=rejection_reasons,
                calculation_breakdown=calc_trace,
                human_review_flags=list(dict.fromkeys(review_flags)),
                confidence=conf,
                citations=vendor_cits,
            )
        )

    # Deterministic ranking:
    # 1. Eligible vendors before blocked/hold, hold before mandatory disqualified
    # 2. Within eligible vendors: quantified total exposure before unknown-delay overrun
    # 3. Lowest total estimated procurement exposure USD (then fewer unknown risks, lower overrun days, lower landed cost)
    def _rank_key(ev: DecisionVendorEvaluation) -> tuple:
        cb = ev.cost_breakdown
        tier = (
            0
            if ev.eligible and cb.total_estimated_procurement_exposure_usd is not None and not cb.has_unquantified_risks
            else 1
            if ev.eligible and cb.total_estimated_procurement_exposure_usd is not None
            else 2
            if ev.eligible
            else 3
            if not ev.disqualified_for_mandatory_non_compliance
            else 4
        )
        return (
            tier,
            cb.total_estimated_procurement_exposure_usd is None,
            cb.total_estimated_procurement_exposure_usd or float("inf"),
            cb.unknown_commercial_cost_count,
            cb.target_overrun_days is None,
            cb.target_overrun_days or 0,
            cb.normalized_landed_cost is None,
            cb.normalized_landed_cost or float("inf"),
            ev.vendor_name,
        )

    pre_evals.sort(key=_rank_key)

    can_recommend = package_integrity_status == "VALID"
    eligible_evals = [e for e in pre_evals if e.eligible]
    top_quantified = next(
        (
            e
            for e in eligible_evals
            if e.cost_breakdown.total_estimated_procurement_exposure_usd is not None
        ),
        None,
    )
    ambiguous_unknown_delay_cost = False
    if top_quantified is not None:
        top_exp = top_quantified.cost_breakdown.total_estimated_procurement_exposure_usd or 0.0
        for other in eligible_evals:
            if other.vendor_id == top_quantified.vendor_id:
                continue
            if other.cost_breakdown.schedule_exposure_status == "UNKNOWN_DAILY_DELAY_COST":
                other_base = other.cost_breakdown.normalized_landed_cost
                if other_base is None or other_base < top_exp:
                    ambiguous_unknown_delay_cost = True
                    break

    recommended_vendor: Optional[DecisionVendorEvaluation] = None

    ranked_evals: list[DecisionVendorEvaluation] = []
    for idx, ev in enumerate(pre_evals, start=1):
        updates: dict[str, object] = {"rank": idx}
        if (
            can_recommend
            and not ambiguous_unknown_delay_cost
            and idx == 1
            and ev.eligible
            and ev.cost_breakdown.total_estimated_procurement_exposure_usd is not None
        ):
            updates["decision_status"] = "RECOMMENDED"
            reasons = list(ev.decision_reasons)
            reasons.insert(
                0,
                f"Lowest Total Estimated Procurement Exposure ({ev.currency} {ev.cost_breakdown.total_estimated_procurement_exposure_usd:,.2f}) among all technically & schedule-verified vendors.",
            )
            updates["decision_reasons"] = reasons
            recommended_vendor = ev.model_copy(update=updates)
            ranked_evals.append(recommended_vendor)
        else:
            ranked_evals.append(ev.model_copy(update=updates))

    # Determine package-level recommendation_status
    if recommended_vendor is not None:
        rec_status = "RECOMMENDED_VENDOR_IDENTIFIED"
        rec_vid = recommended_vendor.vendor_id
        rec_vname = recommended_vendor.vendor_name
        rec_summary = (
            f"Recommend {rec_vname} ({rec_vid}) at Total Estimated Exposure of "
            f"{recommended_vendor.currency} {recommended_vendor.cost_breakdown.total_estimated_procurement_exposure_usd:,.2f} "
            f"(Landed Cost {recommended_vendor.currency} {recommended_vendor.cost_breakdown.normalized_landed_cost:,.2f}; "
            f"all {recommended_vendor.mandatory_passed} mandatory specs passed)."
        )
    elif package_integrity_status in {"STALE_NEEDS_RERUN", "PARTIAL_AGENT_FAILURE"}:
        rec_status = "NO_RECOMMENDATION_STALE_OR_PARTIAL"
        rec_vid = None
        rec_vname = None
        rec_summary = (
            "No automatic award recommendation issued: "
            + "; ".join(partial_warnings + stale_warnings[:2])
        )
    elif eligible_evals and (
        ambiguous_unknown_delay_cost
        or all(
            e.cost_breakdown.total_estimated_procurement_exposure_usd is None
            for e in eligible_evals
        )
    ):
        rec_status = "NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE"
        rec_vid = None
        rec_vname = None
        rec_summary = (
            "No automatic recommendation: technically eligible vendor(s) have unquantified target "
            "overrun delay exposure because daily_delay_cost_usd or pricing is unknown."
        )
    elif not all_three_present:
        rec_status = "NO_RECOMMENDATION_INSUFFICIENT_EVIDENCE"
        rec_vid = None
        rec_vname = None
        rec_summary = (
            "No automatic recommendation: complete Bid Intelligence, Technical Compliance, and Schedule Risk runs are required."
        )
    else:
        rec_status = "NO_RECOMMENDATION_NO_ELIGIBLE_VENDOR"
        rec_vid = None
        rec_vname = None
        rec_summary = (
            f"No vendor recommended: 0 of {len(ranked_evals)} vendor(s) passed mandatory technical compliance and delivery verification."
        )

    review_queue = _build_human_review_queue(
        bid_report=bid_report,
        tech_report=tech_report,
        schedule_report=schedule_report,
        vendor_evals=ranked_evals,
        reviews=all_reviews,
    )

    open_blockers = sum(1 for item in review_queue if item.review_status == "OPEN")
    if recommended_vendor is not None and (
        open_blockers > 0 or recommended_vendor.cost_breakdown.has_unquantified_risks
    ):
        candidate_open = sum(
            1
            for item in review_queue
            if item.review_status == "OPEN"
            and item.vendor_id == recommended_vendor.vendor_id
        )
        blocker_notes: list[str] = []
        if open_blockers > 0:
            blocker_notes.append(
                f"{open_blockers} open human review item(s) ({candidate_open} for candidate)"
            )
        if recommended_vendor.cost_breakdown.has_unquantified_risks:
            blocker_notes.append("unquantified commercial/schedule risk items")
        cb_rec = recommended_vendor.cost_breakdown
        exposure_str = (
            f"{recommended_vendor.currency} {cb_rec.total_estimated_procurement_exposure_usd:,.2f}"
            if cb_rec.total_estimated_procurement_exposure_usd is not None
            else "UNKNOWN"
        )
        landed_str = (
            f"{recommended_vendor.currency} {cb_rec.normalized_landed_cost:,.2f}"
            if cb_rec.normalized_landed_cost is not None
            else "UNKNOWN"
        )
        rec_summary = (
            f"Conditional award candidate: {recommended_vendor.vendor_name} "
            f"({recommended_vendor.vendor_id}) at Total Estimated Exposure of {exposure_str} "
            f"(Landed Cost {landed_str}; all {recommended_vendor.mandatory_passed} mandatory specs passed), "
            f"contingent on human buyer resolution of "
            + " and ".join(blocker_notes)
            + "."
        )

    overall_conf = ConfidenceScore.from_counts(
        confirmed=sum(e.confidence.confirmed_fields for e in ranked_evals),
        estimated=sum(e.confidence.estimated_fields for e in ranked_evals),
        missing=sum(e.confidence.missing_fields for e in ranked_evals),
        conflicting=sum(e.confidence.conflicting_fields for e in ranked_evals),
        cited_items=sum(1 for e in ranked_evals if e.citations),
        total_items=max(1, len(ranked_evals)),
        basis="unified_decision_evidence_completeness_not_accuracy",
    )

    assumptions = [
        "Normalized landed cost equals confirmed base cost plus quantified excluded scope items; unquantified UNKNOWN commercial items are excluded from summation and surfaced separately.",
        "Total estimated procurement exposure combines normalized landed cost with contractual target-overrun delay exposure only (never double-counted with baseline slip exposure).",
        "Confidence score reflects verified evidence completeness and source citation coverage, never real-world outcome accuracy.",
    ]
    if effective_daily_cost is not None:
        assumptions.append(
            f"Schedule delay exposure calculated from user-supplied rate of ${effective_daily_cost:,.2f}/day (scenario estimate only, not guaranteed liquidated damages)."
        )
    else:
        assumptions.append(
            "Daily delay cost not provided; vendors completing past target day retain UNKNOWN schedule exposure rather than $0."
        )

    findings = [
        AgentFinding(
            finding_id=f"dec_vendor_{ev.vendor_id}",
            category="unified_procurement_decision",
            title=f"#{ev.rank} {ev.vendor_name}: {ev.decision_status}",
            severity=(
                RiskSeverity.LOW
                if ev.decision_status == "RECOMMENDED"
                else (RiskSeverity.CRITICAL if ev.disqualified_for_mandatory_non_compliance else RiskSeverity.HIGH)
            ),
            information_status=(
                InformationStatus.MISSING
                if ev.cost_breakdown.total_estimated_procurement_exposure_usd is None
                else (
                    InformationStatus.ESTIMATED
                    if ev.cost_breakdown.has_unquantified_risks
                    or ev.cost_breakdown.exposure_completeness_status == "ESTIMATED"
                    else InformationStatus.CONFIRMED
                )
            ),
            compliance_state=(
                ComplianceState.NON_COMPLIANT
                if ev.disqualified_for_mandatory_non_compliance
                else (
                    ComplianceState.COMPLIANT
                    if ev.eligible
                    else ComplianceState.UNKNOWN
                )
            ),
            summary=f"{ev.decision_status}: " + "; ".join(ev.decision_reasons + ev.rejection_reasons or ev.calculation_breakdown[:1]),
            metrics={
                "vendor_id": ev.vendor_id,
                "rank": ev.rank,
                "eligible": ev.eligible,
                "normalized_landed_cost": ev.cost_breakdown.normalized_landed_cost,
                "schedule_exposure_vs_target_usd": ev.cost_breakdown.schedule_exposure_vs_target_usd,
                "total_estimated_exposure_usd": ev.cost_breakdown.total_estimated_procurement_exposure_usd,
            },
            citations=ev.citations[:4],
            confidence=ev.confidence,
        )
        for ev in ranked_evals
    ]

    run_id = f"decrun_{uuid.uuid4().hex[:12]}"
    generated_at = datetime.now(timezone.utc)
    fingerprint = compute_project_package_fingerprint(settings, safe_project_id)

    agent_status = (
        "completed"
        if rec_status == "RECOMMENDED_VENDOR_IDENTIFIED"
        else ("blocked" if package_integrity_status in {"PARTIAL_AGENT_FAILURE", "STALE_NEEDS_RERUN"} or any(e.disqualified_for_mandatory_non_compliance for e in ranked_evals) else "insufficient_evidence")
    )

    agent_res = AgentResult(
        agent_name=AgentName.DECISION_ENGINE,
        project_id=safe_project_id,
        vendor_id=rec_vid,
        status=agent_status,
        summary=rec_summary,
        findings=findings,
        metrics={
            "vendor_count": len(ranked_evals),
            "eligible_count": len(eligible_evals),
            "recommended_vendor_id": rec_vid,
            "package_integrity_status": package_integrity_status,
            "human_review_open_count": sum(1 for q in review_queue if q.review_status == "OPEN"),
        },
        confidence=overall_conf,
        citations=[c for ev in ranked_evals for c in ev.citations[:2]][:15],
        generated_at=generated_at,
    )

    report = ProcurementDecisionReport(
        run_id=run_id,
        project_id=safe_project_id,
        package_fingerprint=fingerprint,
        package_integrity_status=package_integrity_status,  # type: ignore[arg-type]
        any_agent_stale=any_stale,
        stale_warnings=stale_warnings,
        partial_failure_warnings=partial_warnings,
        recommendation_status=rec_status,  # type: ignore[arg-type]
        recommended_vendor_id=rec_vid,
        recommended_vendor_name=rec_vname,
        recommendation_summary=rec_summary,
        daily_delay_cost_usd=effective_daily_cost,
        agent_runs=agent_refs,
        vendor_evaluations=ranked_evals,
        human_review_queue=review_queue,
        assumptions=assumptions,
        overall_confidence=overall_conf,
        agent_result=agent_res,
        generated_at=generated_at,
    )
    if persist:
        save_decision_run(settings, report)
    return report
