"""Verify synthetic dataset integrity, CPM float derivation via NetworkX, and zero vendor hardcoding."""

import json
from pathlib import Path

from openpyxl import load_workbook

from scripts.generate_dataset import compute_cpm_from_graph

REPO_ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC_DIR = REPO_ROOT / "data" / "synthetic" / "dc_switchgear_pkg"
GROUND_TRUTH_DIR = REPO_ROOT / "data" / "ground_truth" / "dc_switchgear_pkg"
APP_DIR = REPO_ROOT / "backend" / "app"


def test_ground_truth_json_files_exist_and_encode_epistemic_rules() -> None:
    expected_files = [
        "rfq_requirements.json",
        "commercial_quotations.json",
        "technical_compliance.json",
        "schedule_baseline.json",
        "expected_evidence_checks.json",
    ]
    for fname in expected_files:
        assert (GROUND_TRUTH_DIR / fname).is_file(), f"Missing ground truth file: {fname}"

    tech_gt = json.loads(
        (GROUND_TRUTH_DIR / "technical_compliance.json").read_text(encoding="utf-8")
    )
    comm_gt = json.loads(
        (GROUND_TRUTH_DIR / "commercial_quotations.json").read_text(encoding="utf-8")
    )

    assert tech_gt["mandatory_price_override_allowed"] is False
    assert tech_gt["default_compliance_state"] == "UNKNOWN"

    # Verify VND-002 has lowest headline price yet is disqualified for mandatory failures + UNKNOWN missing check
    v2_comm = next(v for v in comm_gt["vendors"] if v["vendor_id"] == "VND-002")
    v2_tech = next(v for v in tech_gt["vendors"] if v["vendor_id"] == "VND-002")
    assert v2_comm["quoted_subtotal"] < 2845000.0
    assert v2_comm["overall_status"] == "CONFLICTING"
    assert v2_tech["disqualified_for_mandatory_non_compliance"] is True
    assert any(
        c["compliance_state"] == "UNKNOWN" and c["status"] == "MISSING"
        for c in v2_tech["checks"]
    )


def test_schedule_float_derived_deterministically_from_xlsx_dependency_graph() -> None:
    xlsx_path = SYNTHETIC_DIR / "schedule" / "master_project_schedule.xlsx"
    sched_gt = json.loads(
        (GROUND_TRUTH_DIR / "schedule_baseline.json").read_text(encoding="utf-8")
    )

    wb = load_workbook(str(xlsx_path), read_only=True, data_only=True)
    try:
        info = {r[0]: r[1] for r in wb["Project_Info"].iter_rows(min_row=2, values_only=True) if r[0]}
        target_day = int(info["target_energization_day"])

        tasks = [
            {
                "task_id": r[0],
                "wbs_code": str(r[1]),
                "name": r[2],
                "duration_days": int(r[3]),
                "milestone_target_day": int(r[4]),
            }
            for r in wb["Baseline_Tasks"].iter_rows(min_row=2, values_only=True)
            if r[0]
        ]
        deps = [
            {
                "predecessor_id": r[0],
                "successor_id": r[1],
                "dependency_type": r[2],
                "lag_days": int(r[3]),
            }
            for r in wb["Dependencies"].iter_rows(min_row=2, values_only=True)
            if r[0]
        ]
        scenarios = list(
            wb["Vendor_Lead_Time_Scenarios"].iter_rows(min_row=2, values_only=True)
        )
    finally:
        wb.close()

    recomputed_base = compute_cpm_from_graph(tasks, deps, target_milestone_day=target_day)
    assert recomputed_base["project_duration_days"] == sched_gt["baseline_cpm"]["project_duration_days"]
    assert recomputed_base["schedule_margin_days"] == 14

    # Parallel civil branch T-08 has higher float than procurement critical chain
    base_task_floats = {t["task_id"]: t["total_float_days"] for t in recomputed_base["tasks"]}
    assert base_task_floats["T-08"] > base_task_floats["T-05"]

    # Vendor 3 (Solstice) 26-week lead time produces deterministic negative float
    v3_row = next(r for r in scenarios if r[0] == "VND-003")
    v3_tasks = [dict(t) for t in tasks]
    for t in v3_tasks:
        if t["task_id"] == "T-04":
            t["duration_days"] = int(v3_row[2])
        elif t["task_id"] == "T-05":
            t["duration_days"] = int(v3_row[3])
        elif t["task_id"] == "T-06":
            t["duration_days"] = int(v3_row[4])
        elif t["task_id"] == "T-07":
            t["duration_days"] = int(v3_row[5])
    v3_cpm = compute_cpm_from_graph(v3_tasks, deps, target_milestone_day=target_day)
    assert v3_cpm["has_negative_float"] is True
    assert v3_cpm["schedule_margin_days"] < 0
    assert v3_cpm["schedule_margin_days"] == sched_gt["vendor_cpm_scenarios"]["VND-003"]["schedule_margin_days"]


def test_application_code_never_hardcodes_synthetic_vendors() -> None:
    forbidden_literals = [
        "Meridian Switchgear",
        "Apex Power Systems",
        "Solstice Electrical",
        "VND-001",
        "VND-002",
        "VND-003",
    ]
    for py_file in APP_DIR.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for literal in forbidden_literals:
            assert literal not in content, f"Hardcoded vendor literal '{literal}' found in {py_file}"
