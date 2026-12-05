"""Phase 7 Held-Out Evaluation Suite across all 3 specialist agents and Unified Decision Engine.

Loads static unseen synthetic procurement packages and independently computed ground truth from
`tests/evaluation/` without modifying application rules from expected answers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.schemas.bid_intelligence import BidIntelligenceReport
from app.schemas.decision import (
    HumanReviewDecisionRecord,
    ProcurementDecisionReport,
    WorkflowExecutionReport,
)
from app.schemas.schedule_risk import ScheduleRiskReport
from app.schemas.technical_compliance import TechnicalComplianceReport

REPO_ROOT = Path(__file__).resolve().parents[2]
EVAL_ROOT = REPO_ROOT / "tests" / "evaluation"
MANIFEST = json.loads((EVAL_ROOT / "manifest.json").read_text(encoding="utf-8"))
CASES_BY_ID = {c["case_id"]: c for c in MANIFEST["cases"]}


def _gt(case_id: str) -> dict[str, Any]:
    path = EVAL_ROOT / CASES_BY_ID[case_id]["ground_truth_file"]
    return json.loads(path.read_text(encoding="utf-8"))["expected"]


def _upload_case(client: TestClient, case_id: str) -> dict[str, list[dict[str, Any]]]:
    case = CASES_BY_ID[case_id]
    uploaded: dict[str, list[dict[str, Any]]] = {}
    for spec in case["files"]:
        fpath = EVAL_ROOT / spec["path"]
        ext = fpath.suffix.lower()
        mime = (
            "application/pdf"
            if ext == ".pdf"
            else "text/csv"
            if ext == ".csv"
            else "application/json"
            if ext == ".json"
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        data = {"project_id": case["project_id"], "document_type": spec["document_type"]}
        if spec.get("vendor_id"):
            data["vendor_id"] = spec["vendor_id"]
        resp = client.post(
            "/api/v1/documents/upload",
            data=data,
            files={"file": (fpath.name, fpath.read_bytes(), mime)},
        )
        assert resp.status_code == 201, f"{case_id}/{fpath.name} failed: {resp.text}"
        uploaded.setdefault(spec["document_type"], []).append(resp.json()["document"])
    return uploaded


def test_phase7_bid_intelligence_held_out_cases(client: TestClient) -> None:
    """Measure Bid Intelligence accuracy across unseen commercial layouts, hidden costs, duplicates & conflicts."""
    bid_case_ids = ["EV-01", "EV-02", "EV-03", "EV-04", "EV-05", "EV-06", "EV-07", "EV-20", "EV-22", "EV-24"]

    tp_hidden = 0
    fp_hidden = 0
    fn_hidden = 0
    field_total = 0
    field_correct = 0

    for cid in bid_case_ids:
        case = CASES_BY_ID[cid]
        gt = _gt(cid)
        _upload_case(client, cid)
        r = client.post(f"/api/v1/projects/{case['project_id']}/bid-intelligence/analyze", json={})
        assert r.status_code == 200, f"{cid}: {r.text}"
        rep = BidIntelligenceReport.model_validate(r.json())
        by_vid = {v.vendor_id: v for v in rep.vendors}

        for vid, exp in gt["vendors_bid"].items():
            v = by_vid[vid]
            if "headline" in exp:
                field_total += 1
                if v.quoted_headline_total == exp["headline"]:
                    field_correct += 1
                assert v.quoted_headline_total == exp["headline"], f"{cid}/{vid} headline={v.quoted_headline_total}"
            if "confirmed_base" in exp:
                field_total += 1
                if v.confirmed_base_cost == exp["confirmed_base"]:
                    field_correct += 1
                assert v.confirmed_base_cost == exp["confirmed_base"], f"{cid}/{vid} base={v.confirmed_base_cost}"
            if "est_adj" in exp:
                field_total += 1
                if v.estimated_adjustments_total == exp["est_adj"]:
                    field_correct += 1
                assert v.estimated_adjustments_total == exp["est_adj"], f"{cid}/{vid} adj={v.estimated_adjustments_total} hc={v.hidden_costs}"
            if "normalized" in exp:
                field_total += 1
                if v.normalized_total_known_and_estimated == exp["normalized"]:
                    field_correct += 1
                assert v.normalized_total_known_and_estimated == exp["normalized"], f"{cid}/{vid} norm={v.normalized_total_known_and_estimated}"
            if "optional_adders" in exp:
                assert v.optional_adders_total == exp["optional_adders"]
            if "unknown_count" in exp:
                assert v.unknown_cost_item_count == exp["unknown_count"], f"{cid}/{vid} unknown={v.unknown_cost_item_count} hc={v.hidden_costs}"
            if "hidden_categories" in exp:
                actual_cats = {hc.category for hc in v.hidden_costs}
                expected_cats = set(exp["hidden_categories"])
                tp_hidden += len(actual_cats & expected_cats)
                fp_hidden += len(actual_cats - expected_cats)
                fn_hidden += len(expected_cats - actual_cats)
                assert expected_cats.issubset(actual_cats), f"{cid}/{vid} actual={actual_cats} expected={expected_cats}"
            elif "hidden_count" in exp:
                if exp["hidden_count"] == 0:
                    fp_hidden += len(v.hidden_costs)
                assert len(v.hidden_costs) == exp["hidden_count"], f"{cid}/{vid} hidden={v.hidden_costs}"
            if "arithmetic_consistent" in exp:
                assert v.arithmetic_consistent is exp["arithmetic_consistent"]
            if "warranty_status" in exp:
                assert v.warranty_status.value == exp["warranty_status"]
            if "conflict_id" in exp:
                assert any(cf.conflict_id == exp["conflict_id"] for cf in v.conflicts)
            if "min_conflicts" in exp:
                assert len(v.conflicts) >= exp["min_conflicts"], f"{cid}/{vid} conflicts={v.conflicts}"
            if exp.get("must_detect_duplicate_line"):
                assert any("duplicate line" in cf.topic.lower() for cf in v.conflicts), v.conflicts
            if exp.get("must_flag_review"):
                assert v.flag_for_human_review is True
            if "missing_boq_count" in exp:
                assert len(v.missing_boq_items) == exp["missing_boq_count"]
            if "currency" in exp:
                assert v.currency == exp["currency"]
            # Every vendor bid with extracted lines/headline must carry verified citations
            assert len(v.citations) >= 1 and all(c.verified for c in v.citations)

    precision = tp_hidden / max(1, tp_hidden + fp_hidden)
    recall = tp_hidden / max(1, tp_hidden + fn_hidden)
    assert field_correct == field_total
    assert precision == 1.0 and recall == 1.0


def test_phase7_technical_compliance_held_out_cases(client: TestClient) -> None:
    """Validate unit normalization, IP digits, mandatory failure blocking & UNKNOWN default across held-out cases."""
    tech_case_ids = ["EV-01", "EV-02", "EV-08", "EV-09", "EV-10", "EV-11", "EV-20"]

    for cid in tech_case_ids:
        case = CASES_BY_ID[cid]
        gt = _gt(cid)
        _upload_case(client, cid)
        r = client.post(
            f"/api/v1/projects/{case['project_id']}/technical-compliance/analyze",
            json={},
        )
        assert r.status_code == 200, f"{cid}: {r.text}"
        rep = TechnicalComplianceReport.model_validate(r.json())
        by_vid = {v.vendor_id: v for v in rep.vendors}

        for vid, exp in gt["vendors_tech"].items():
            v = by_vid[vid]
            if "eligible" in exp:
                expected_blocked = not exp["eligible"]
                assert v.auto_recommendation_blocked is expected_blocked, f"{cid}/{vid} blocked={v.auto_recommendation_blocked} checks={v.checks}"
            if "eligibility_status" in exp:
                assert v.eligibility_status == exp["eligibility_status"]
            for field_name, exp_key in (
                ("mandatory_passed", "mandatory_passed"),
                ("mandatory_failed", "mandatory_failed"),
                ("mandatory_missing", "mandatory_missing"),
                ("mandatory_conflicting", "mandatory_conflicting"),
                ("mandatory_uncertain", "mandatory_uncertain"),
            ):
                if exp_key in exp:
                    assert getattr(v, field_name) == exp[exp_key], f"{cid}/{vid} {field_name}={getattr(v, field_name)} checks={v.checks}"
            chk_by_req = {c.requirement_id: c for c in v.checks}
            if "failed_req_ids" in exp:
                actual_fails = sorted(
                    c.requirement_id for c in v.checks if c.classification.value == "NON_COMPLIANT" and c.is_mandatory
                )
                assert actual_fails == sorted(exp["failed_req_ids"]), f"{cid}/{vid} actual_fails={actual_fails}"
            if "conflicting_req_id" in exp:
                req_id = exp["conflicting_req_id"]
                assert chk_by_req[req_id].classification.value == "CONFLICTING"
                assert chk_by_req[req_id].compliance_state.value == "UNKNOWN"
            if "check_classifications" in exp:
                for rid, cls_name in exp["check_classifications"].items():
                    assert chk_by_req[rid].classification.value == cls_name, f"{cid}/{vid}/{rid}: {chk_by_req[rid]}"
                    assert chk_by_req[rid].compliance_state.value == "UNKNOWN"
            if "normalized_expected_values" in exp:
                for rid, expected_num in exp["normalized_expected_values"].items():
                    norm = chk_by_req[rid].normalized_proposed
                    assert norm is not None and abs((norm.numeric_value or 0.0) - expected_num) <= 0.1


def test_phase7_schedule_risk_held_out_cases(client: TestClient) -> None:
    """Validate CPM forward/backward passes, float absorption, JSON SS+lag, XLSX weeks & invalid graph checks."""
    # Positive schedule cases
    for cid in ("EV-01", "EV-12", "EV-13", "EV-14", "EV-24"):
        case = CASES_BY_ID[cid]
        gt = _gt(cid)
        _upload_case(client, cid)
        r = client.post(
            f"/api/v1/projects/{case['project_id']}/schedule-risk/analyze",
            json={"daily_delay_cost_usd": case.get("daily_delay_cost_usd")},
        )
        assert r.status_code == 200, f"{cid}: {r.text}"
        rep = ScheduleRiskReport.model_validate(r.json())
        assert rep.graph_valid is True

        if "schedule_baseline" in gt:
            sb = gt["schedule_baseline"]
            assert rep.baseline_project_duration_days == sb["duration"]
            assert rep.baseline_schedule_margin_days == sb["margin"]
            if "critical_path" in sb:
                assert rep.baseline_critical_path_ids == sb["critical_path"]
            if "tasks_es_ef" in sb:
                tmap = {t.task_id: t for t in rep.baseline_tasks}
                for tid, (es, ef) in sb["tasks_es_ef"].items():
                    assert [tmap[tid].early_start_day, tmap[tid].early_finish_day] == [es, ef]

        if "schedule_simulations" in gt:
            sim_by_vid = {s.vendor_id: s for s in rep.vendor_simulations}
            for vid, s_exp in gt["schedule_simulations"].items():
                sim = sim_by_vid[vid]
                if "revised_duration" in s_exp:
                    assert sim.revised_project_duration_days == s_exp["revised_duration"]
                if "baseline_slip" in s_exp:
                    assert sim.project_delay_vs_baseline_days == s_exp["baseline_slip"]
                if "target_overrun" in s_exp:
                    assert sim.project_delay_vs_target_days == s_exp["target_overrun"]
                if "overrun_exposure" in s_exp:
                    assert sim.estimated_financial_exposure_vs_target_usd == s_exp["overrun_exposure"]
                if "absorbed_float" in s_exp:
                    assert sim.delay_absorbed_by_float_days == s_exp["absorbed_float"]
                if "cp_shifted" in s_exp:
                    assert sim.critical_path_shifted is s_exp["cp_shifted"]
                if "affected_downstream_ids" in s_exp:
                    down_ids = [a.task_id for a in sim.affected_downstream_activities]
                    for expected_id in s_exp["affected_downstream_ids"]:
                        assert expected_id in down_ids

    # Invalid & cyclic schedules (EV-19)
    ev19_docs = _upload_case(client, "EV-19")["PROJECT_SCHEDULE"]
    gt19 = _gt("EV-19")
    for doc, expected_types in (
        (ev19_docs[0], gt19["cyclic_issue_types"]),
        (ev19_docs[1], gt19["bad_pred_issue_types"]),
    ):
        r = client.post(
            "/api/v1/projects/eval-ev19/schedule-risk/analyze",
            json={"schedule_document_id": doc["document_id"]},
        )
        assert r.status_code == 200
        rep = ScheduleRiskReport.model_validate(r.json())
        assert rep.graph_valid is False
        issue_types = {iss.issue_type for iss in rep.validation_issues}
        for et in expected_types:
            assert et in issue_types, f"Expected {et} in {issue_types}"


def test_phase7_decision_engine_staleness_reviews_and_partial_failures(client: TestClient) -> None:
    """Validate end-to-end Decision Engine rules across EV-05, EV-09..EV-12, EV-15..EV-18, EV-23."""
    # Standard workflow comparisons
    for cid in ("EV-01", "EV-03", "EV-09", "EV-10", "EV-12", "EV-15", "EV-16", "EV-20"):
        case = CASES_BY_ID[cid]
        gt = _gt(cid)
        _upload_case(client, cid)
        wf_resp = client.post(
            f"/api/v1/projects/{case['project_id']}/workflow/run",
            json={"daily_delay_cost_usd": case.get("daily_delay_cost_usd")},
        )
        assert wf_resp.status_code == 200, f"{cid}: {wf_resp.text}"
        wf = WorkflowExecutionReport.model_validate(wf_resp.json())
        dec = wf.decision_report
        assert dec is not None
        d_exp = gt["decision"]
        assert dec.recommendation_status == d_exp["status"], f"{cid}: {dec.recommendation_status}"
        assert dec.recommended_vendor_id == d_exp["winner"], f"{cid}: {dec.recommended_vendor_id}"
        if "winner_exposure" in d_exp and dec.recommended_vendor_id:
            w_eval = next(v for v in dec.vendor_evaluations if v.vendor_id == dec.recommended_vendor_id)
            assert w_eval.cost_breakdown.total_estimated_procurement_exposure_usd == d_exp["winner_exposure"]
        if "price_override_blocked_vendor" in d_exp:
            b_eval = next(v for v in dec.vendor_evaluations if v.vendor_id == d_exp["price_override_blocked_vendor"])
            assert b_eval.price_override_blocked is True
            assert b_eval.decision_status == "DISQUALIFIED"
        if "schedule_exposure_status_H19" in d_exp:
            h19 = next(v for v in dec.vendor_evaluations if v.vendor_id == "VND-H19")
            assert h19.cost_breakdown.schedule_exposure_status == d_exp["schedule_exposure_status_H19"]
            assert h19.cost_breakdown.total_estimated_procurement_exposure_usd is None
        if "workflow_status" in d_exp:
            assert wf.status == d_exp["workflow_status"]

    # EV-05: Missing prices -> incomplete exposure status & CONDITIONAL_REVIEW
    _upload_case(client, "EV-05")
    wf05 = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev05/workflow/run", json={"daily_delay_cost_usd": 10000.0}).json()
    )
    assert wf05.decision_report is not None
    ev_h07 = wf05.decision_report.vendor_evaluations[0]
    assert ev_h07.cost_breakdown.exposure_completeness_status == "PARTIAL_UNKNOWN_COSTS"
    assert ev_h07.cost_breakdown.has_unquantified_risks is True
    assert wf05.status == "COMPLETED_WITH_BLOCKERS"

    # EV-11: Conflicting tech claim -> verified human review clarification resolves & preserves original
    docs11 = _upload_case(client, "EV-11")
    gt11 = _gt("EV-11")
    wf11_before = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev11/workflow/run", json={"daily_delay_cost_usd": 10000.0}).json()
    )
    assert wf11_before.decision_report is not None
    assert wf11_before.decision_report.recommendation_status == gt11["decision_before_review"]["status"]
    clr = gt11["human_review_clarification"]
    add_doc_id = docs11["ADDENDUM"][0]["document_id"]
    rev_resp = client.post(
        "/api/v1/projects/eval-ev11/reviews",
        json={
            "vendor_id": clr["vendor_id"],
            "target_type": clr["target_type"],
            "target_key": clr["target_key"],
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "HeldOut Reviewer",
            "reviewer_role": "Lead Engineer",
            "corrected_value": clr["corrected_value"],
            "reason": "Confirmed by UL test report addendum",
            "supporting_document_id": add_doc_id,
            "supporting_page_number": 1,
            "supporting_quote": clr["supporting_quote"],
            "recalculate": True,
        },
    )
    assert rev_resp.status_code == 200, rev_resp.text
    rev_rec = HumanReviewDecisionRecord.model_validate(rev_resp.json()["review"])
    assert rev_rec.status == "APPLIED"
    assert rev_rec.original_value_json["classification"] == "CONFLICTING"
    wf11_after = WorkflowExecutionReport.model_validate(rev_resp.json()["workflow"])
    assert wf11_after.decision_report is not None
    assert wf11_after.decision_report.recommended_vendor_id == clr["post_review_winner"]
    # Scenario delay rate ($10k/d) preserved cleanly across human review recalculation
    assert wf11_after.daily_delay_cost_usd == 10000.0

    # Clear delay rate explicitly -> reverts to UNKNOWN rather than stale schedule rate
    cleared_dec = ProcurementDecisionReport.model_validate(
        client.post(
            "/api/v1/projects/eval-ev11/decision/evaluate",
            json={"daily_delay_cost_usd": None, "clear_daily_delay_cost": True},
        ).json()
    )
    assert cleared_dec.daily_delay_cost_usd is None

    # EV-17: Revision v1 -> v2 triggers STALE_NEEDS_RERUN, re-run restores VALID with v2 price
    _upload_case(client, "EV-17")
    gt17 = _gt("EV-17")
    wf17_v1 = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev17/workflow/run", json={"daily_delay_cost_usd": 10000.0}).json()
    )
    assert wf17_v1.decision_report is not None
    assert wf17_v1.decision_report.vendor_evaluations[0].cost_breakdown.total_estimated_procurement_exposure_usd == gt17["v1_exposure"]

    rev_spec = CASES_BY_ID["EV-17"]["revision_file"]
    rev_path = EVAL_ROOT / rev_spec["path"]
    up_v2 = client.post(
        "/api/v1/documents/upload",
        data={"project_id": "eval-ev17", "document_type": rev_spec["document_type"], "vendor_id": rev_spec["vendor_id"]},
        files={"file": (rev_path.name, rev_path.read_bytes(), "application/pdf")},
    )
    assert up_v2.status_code == 201 and up_v2.json()["document"]["document_version"] == 2
    dec_stale = ProcurementDecisionReport.model_validate(
        client.get("/api/v1/projects/eval-ev17/decision/latest").json()
    )
    assert dec_stale.package_integrity_status == gt17["stale_status"]
    assert dec_stale.recommendation_status == gt17["stale_rec_status"]
    assert dec_stale.recommended_vendor_id is None

    wf17_v2 = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev17/workflow/run", json={"daily_delay_cost_usd": 10000.0}).json()
    )
    assert wf17_v2.decision_report is not None
    assert wf17_v2.decision_report.package_integrity_status == "VALID"
    assert wf17_v2.decision_report.vendor_evaluations[0].cost_breakdown.total_estimated_procurement_exposure_usd == gt17["v2_exposure"]

    # EV-18: Partial agent failure isolation
    _upload_case(client, "EV-18")
    gt18 = _gt("EV-18")
    wf18 = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev18/workflow/run", json={}).json()
    )
    assert wf18.status == gt18["workflow_status"]
    assert wf18.decision_report is not None
    assert wf18.decision_report.package_integrity_status == gt18["package_integrity_status"]
    assert wf18.decision_report.recommended_vendor_id is None

    # EV-23: Non-overridable mandatory failure + COMPLETED_WITH_BLOCKERS + partial completeness
    docs23 = _upload_case(client, "EV-23")
    gt23 = _gt("EV-23")
    wf23 = WorkflowExecutionReport.model_validate(
        client.post("/api/v1/projects/eval-ev23/workflow/run", json={"daily_delay_cost_usd": 10000.0}).json()
    )
    assert wf23.status == gt23["workflow_status"]
    assert wf23.decision_report is not None
    assert wf23.decision_report.recommended_vendor_id == gt23["candidate_winner"]
    win23 = next(v for v in wf23.decision_report.vendor_evaluations if v.vendor_id == gt23["candidate_winner"])
    assert win23.cost_breakdown.exposure_completeness_status == gt23["winner_exposure_completeness"]
    assert win23.cost_breakdown.has_unquantified_risks is True
    assert wf23.decision_report.recommendation_summary.startswith("Conditional award candidate:")

    block_attempt = client.post(
        "/api/v1/projects/eval-ev23/reviews",
        json={
            "vendor_id": gt23["locked_vendor"],
            "target_type": "TECHNICAL_SPEC_VERIFICATION",
            "target_key": gt23["locked_req"],
            "decision_action": "VERIFY_CORRECTION",
            "reviewer_name": "Bypass Tester",
            "reviewer_role": "Manager",
            "corrected_value": "40 kA",
            "reason": "Attempt to waive failed short-circuit rating",
            "supporting_document_id": docs23["RFQ"][0]["document_id"],
            "supporting_page_number": 1,
            "supporting_quote": "REQ-H-03",
        },
    )
    assert block_attempt.status_code == 400
    assert any(
        r["status"] == "REJECTED_POLICY_BLOCK"
        for r in client.get("/api/v1/projects/eval-ev23/reviews").json()
    )
