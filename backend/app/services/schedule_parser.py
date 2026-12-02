"""Multi-format project schedule parser (XLSX, CSV, JSON) with structural validation."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Literal, Optional

from openpyxl import load_workbook

from app.core.security import sanitize_untrusted_text
from app.schemas.common import RiskSeverity
from app.schemas.schedule import ScheduleDependency
from app.schemas.schedule_risk import ScheduleValidationIssue

PRED_EDGE_RE = re.compile(
    r"^\s*([A-Za-z0-9_.-]+)\s*(?::?\s*(FS|SS|FF|SF))?\s*(?:([+-]\s*\d+))?\s*$",
    re.IGNORECASE,
)
DURATION_UNIT_RE = re.compile(
    r"^\s*(-?\d+(?:\.\d+)?)\s*(d|day|days|w|wk|wks|week|weeks)?\s*$",
    re.IGNORECASE,
)


@dataclass
class ParsedTaskInput:
    """Normalized activity row parsed from XLSX, CSV, or JSON prior to CPM validation."""

    task_id: str
    wbs_code: str
    name: str
    duration_days: Optional[int]
    milestone_target_day: Optional[int] = None
    equipment_ref: Optional[str] = None
    is_delivery_milestone: bool = False
    raw_duration_text: Optional[str] = None
    has_invalid_duration: bool = False


@dataclass
class ParsedScheduleBundle:
    """Parsed schedule dataset ready for DAG validation and CPM calculation."""

    source_format: Literal["xlsx", "csv", "json"]
    target_completion_day: Optional[int]
    tasks: list[ParsedTaskInput] = field(default_factory=list)
    dependencies: list[ScheduleDependency] = field(default_factory=list)
    validation_issues: list[ScheduleValidationIssue] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)


def _clean_str(val: Any) -> str:
    if val is None:
        return ""
    return " ".join(sanitize_untrusted_text(str(val)).split())


def _parse_duration_days(raw: Any) -> tuple[Optional[int], bool]:
    """Parse duration into calendar days; return (days, is_invalid)."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None, True
    if isinstance(raw, bool):
        return None, True
    if isinstance(raw, (int, float)):
        if raw < 0 or raw != raw:  # negative or NaN
            return None, True
        return int(round(raw)), False
    txt = _clean_str(raw)
    m = DURATION_UNIT_RE.match(txt)
    if not m:
        return None, True
    val = float(m.group(1))
    if val < 0:
        return None, True
    unit = (m.group(2) or "d").lower()
    if unit.startswith("w"):
        return int(round(val * 7.0)), False
    return int(round(val)), False


def _parse_optional_int(raw: Any) -> Optional[int]:
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return int(round(raw))
    m = re.search(r"-?\d+", _clean_str(raw))
    return int(m.group(0)) if m else None


def _parse_bool_flag(raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    txt = _clean_str(raw).lower()
    return txt in {"true", "yes", "1", "y", "delivery", "milestone"}


def _parse_predecessor_expr(
    raw: Any, successor_id: str, issues: list[ScheduleValidationIssue]
) -> list[ScheduleDependency]:
    if raw is None:
        return []
    if isinstance(raw, list):
        deps: list[ScheduleDependency] = []
        for item in raw:
            if isinstance(item, str):
                deps.extend(_parse_predecessor_expr(item, successor_id, issues))
            elif isinstance(item, dict):
                pred_id = _clean_str(item.get("predecessor_id") or item.get("id") or item.get("task_id"))
                if pred_id:
                    dtype = (_clean_str(item.get("dependency_type") or item.get("type") or "FS")).upper()
                    if dtype not in {"FS", "SS", "FF", "SF"}:
                        dtype = "FS"
                    lag = _parse_optional_int(item.get("lag_days") or item.get("lag")) or 0
                    deps.append(
                        ScheduleDependency(
                            predecessor_id=pred_id,
                            successor_id=successor_id,
                            dependency_type=dtype,  # type: ignore[arg-type]
                            lag_days=lag,
                        )
                    )
        return deps

    txt = _clean_str(raw)
    if not txt or txt.lower() in {"none", "-", "n/a", "na"}:
        return []
    deps = []
    for part in re.split(r"[;,|]", txt):
        token = part.strip()
        if not token:
            continue
        m = PRED_EDGE_RE.match(token)
        if not m:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_pred_{successor_id}",
                    issue_type="INCOMPLETE_SCHEDULE",
                    severity=RiskSeverity.HIGH,
                    message=f"Unparseable predecessor token '{token}' on task '{successor_id}'.",
                    affected_task_ids=[successor_id],
                )
            )
            continue
        pred_id = m.group(1)
        dtype = (m.group(2) or "FS").upper()
        lag_raw = (m.group(3) or "0").replace(" ", "")
        deps.append(
            ScheduleDependency(
                predecessor_id=pred_id,
                successor_id=successor_id,
                dependency_type=dtype,  # type: ignore[arg-type]
                lag_days=int(lag_raw),
            )
        )
    return deps


def _column_lookup(headers: list[str]) -> dict[str, int]:
    col_map: dict[str, int] = {}
    for idx, raw_h in enumerate(headers):
        h = _clean_str(raw_h).lower()
        if not h:
            continue
        if "task_id" not in col_map and h in {"task_id", "id", "activity_id", "task id", "activity id"}:
            col_map["task_id"] = idx
        elif "wbs_code" not in col_map and h in {"wbs", "wbs_code", "wbs code"}:
            col_map["wbs_code"] = idx
        elif "name" not in col_map and h in {"name", "task_name", "task name", "activity", "activity_name", "description"}:
            col_map["name"] = idx
        elif "duration" not in col_map and any(k in h for k in ("duration_days", "duration", "days")):
            col_map["duration"] = idx
        elif "predecessors" not in col_map and any(k in h for k in ("predecessor", "depends_on", "dependency", "dependencies")):
            col_map["predecessors"] = idx
        elif "target" not in col_map and any(k in h for k in ("milestone_target", "target_day", "target")):
            col_map["target"] = idx
        elif "equipment" not in col_map and any(k in h for k in ("equipment", "item_code", "package", "resource")):
            col_map["equipment"] = idx
        elif "delivery" not in col_map and any(k in h for k in ("is_delivery", "delivery_milestone", "role")):
            col_map["delivery"] = idx
    return col_map


def _parse_flat_task_rows(
    headers: list[str],
    data_rows: list[list[Any]],
    issues: list[ScheduleValidationIssue],
) -> tuple[list[ParsedTaskInput], list[ScheduleDependency], Optional[int]]:
    col_map = _column_lookup(headers)
    if "task_id" not in col_map or "name" not in col_map or "duration" not in col_map:
        issues.append(
            ScheduleValidationIssue(
                issue_id="issue_missing_columns",
                issue_type="INCOMPLETE_SCHEDULE",
                severity=RiskSeverity.CRITICAL,
                message="Schedule must contain task_id, name/activity, and duration/duration_days columns.",
            )
        )
        return [], [], None

    tasks: list[ParsedTaskInput] = []
    deps: list[ScheduleDependency] = []
    inferred_target: Optional[int] = None

    for row_idx, row in enumerate(data_rows, start=2):
        if not any(c is not None and _clean_str(c) != "" for c in row):
            continue
        tid = _clean_str(row[col_map["task_id"]]) if col_map["task_id"] < len(row) else ""
        name = _clean_str(row[col_map["name"]]) if col_map["name"] < len(row) else ""
        if not tid or not name:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_row_{row_idx}",
                    issue_type="INCOMPLETE_SCHEDULE",
                    severity=RiskSeverity.HIGH,
                    message=f"Row {row_idx} is missing required task_id or activity name.",
                    affected_task_ids=[tid] if tid else [],
                )
            )
            continue

        raw_dur = row[col_map["duration"]] if col_map["duration"] < len(row) else None
        dur_days, invalid_dur = _parse_duration_days(raw_dur)
        if invalid_dur:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_dur_{tid}",
                    issue_type="INVALID_DURATION",
                    severity=RiskSeverity.CRITICAL,
                    message=f"Task '{tid}' ({name}) has missing or invalid negative/non-numeric duration '{raw_dur}'.",
                    affected_task_ids=[tid],
                )
            )

        wbs = (
            _clean_str(row[col_map["wbs_code"]])
            if "wbs_code" in col_map and col_map["wbs_code"] < len(row)
            else str(len(tasks) + 1)
        ) or str(len(tasks) + 1)
        target_day = (
            _parse_optional_int(row[col_map["target"]])
            if "target" in col_map and col_map["target"] < len(row)
            else None
        )
        if target_day is not None:
            inferred_target = max(inferred_target or 0, target_day)

        equip_ref = (
            _clean_str(row[col_map["equipment"]])
            if "equipment" in col_map and col_map["equipment"] < len(row)
            else None
        ) or None
        is_deliv = (
            _parse_bool_flag(row[col_map["delivery"]])
            if "delivery" in col_map and col_map["delivery"] < len(row)
            else False
        )
        if "predecessors" in col_map and col_map["predecessors"] < len(row):
            deps.extend(_parse_predecessor_expr(row[col_map["predecessors"]], tid, issues))

        tasks.append(
            ParsedTaskInput(
                task_id=tid,
                wbs_code=wbs,
                name=name,
                duration_days=dur_days,
                milestone_target_day=target_day,
                equipment_ref=equip_ref,
                is_delivery_milestone=is_deliv,
                raw_duration_text=_clean_str(raw_dur) if raw_dur is not None else None,
                has_invalid_duration=invalid_dur,
            )
        )

    return tasks, deps, inferred_target


def parse_schedule_file(file_path: Path, extension: str) -> ParsedScheduleBundle:
    """Parse an uploaded .xlsx, .csv, or .json project schedule safely."""
    ext = extension.lower()
    issues: list[ScheduleValidationIssue] = []
    assumptions = [
        "All activity durations and milestone dates use continuous 7-day calendar days from Notice to Proceed (Day 0).",
    ]

    if ext == ".xlsx":
        wb = load_workbook(str(file_path), read_only=True, data_only=True)
        try:
            sheet_names = list(wb.sheetnames)
            target_day: Optional[int] = None
            tasks: list[ParsedTaskInput] = []
            deps: list[ScheduleDependency] = []

            if "Project_Info" in sheet_names:
                for row in wb["Project_Info"].iter_rows(min_row=2, values_only=True):
                    if not row or not row[0]:
                        continue
                    k = _clean_str(row[0]).lower()
                    if k in {"target_energization_day", "target_completion_day", "target_day"}:
                        target_day = _parse_optional_int(row[1])
                    elif k == "calendar_unit" and row[1]:
                        assumptions.append(f"Schedule workbook declares calendar_unit='{_clean_str(row[1])}'.")

            if "Baseline_Tasks" in sheet_names:
                task_rows = list(wb["Baseline_Tasks"].iter_rows(values_only=True))
                if task_rows:
                    t_headers = [_clean_str(c) for c in task_rows[0]]
                    tasks, inline_deps, inferred_t = _parse_flat_task_rows(
                        t_headers, [list(r) for r in task_rows[1:]], issues
                    )
                    deps.extend(inline_deps)
                    if target_day is None:
                        target_day = inferred_t
            else:
                # Single-sheet or custom-named XLSX schedule (supports metadata banner rows above header)
                ws = wb[sheet_names[0]]
                all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
                if all_rows:
                    header_idx = 0
                    for r_pos, raw_r in enumerate(all_rows[:25]):
                        strs = [_clean_str(c) for c in raw_r]
                        cmap = _column_lookup(strs)
                        if {"task_id", "name", "duration"}.issubset(cmap.keys()):
                            header_idx = r_pos
                            break
                        if len(strs) >= 2 and raw_r[0] is not None and raw_r[1] is not None:
                            mk = _clean_str(raw_r[0]).lower()
                            if mk in {"target_energization_day", "target_completion_day", "target completion day", "target_day"} and target_day is None:
                                target_day = _parse_optional_int(raw_r[1])
                            elif mk == "calendar_unit":
                                assumptions.append(f"Schedule workbook declares calendar_unit='{_clean_str(raw_r[1])}'.")

                    headers = [_clean_str(c) for c in all_rows[header_idx]]
                    tasks, inline_deps, inferred_t = _parse_flat_task_rows(
                        headers, all_rows[header_idx + 1 :], issues
                    )
                    deps.extend(inline_deps)
                    if target_day is None:
                        target_day = inferred_t

            if "Dependencies" in sheet_names:
                dep_rows = list(wb["Dependencies"].iter_rows(values_only=True))
                if dep_rows:
                    d_headers = [_clean_str(c).lower() for c in dep_rows[0]]
                    col_p = next((i for i, h in enumerate(d_headers) if "pred" in h), 0)
                    col_s = next((i for i, h in enumerate(d_headers) if "succ" in h), 1)
                    col_t = next((i for i, h in enumerate(d_headers) if "type" in h), 2)
                    col_l = next((i for i, h in enumerate(d_headers) if "lag" in h), 3)
                    for r in dep_rows[1:]:
                        if not r or not r[col_p] or not r[col_s]:
                            continue
                        dtype = (_clean_str(r[col_t]) if col_t < len(r) else "FS").upper() or "FS"
                        if dtype not in {"FS", "SS", "FF", "SF"}:
                            dtype = "FS"
                        lag = _parse_optional_int(r[col_l]) if col_l < len(r) else 0
                        deps.append(
                            ScheduleDependency(
                                predecessor_id=_clean_str(r[col_p]),
                                successor_id=_clean_str(r[col_s]),
                                dependency_type=dtype,  # type: ignore[arg-type]
                                lag_days=lag or 0,
                            )
                        )
        finally:
            wb.close()

        return ParsedScheduleBundle(
            source_format="xlsx",
            target_completion_day=target_day,
            tasks=tasks,
            dependencies=deps,
            validation_issues=issues,
            assumptions=assumptions,
        )

    if ext == ".csv":
        raw_text = sanitize_untrusted_text(file_path.read_text(encoding="utf-8"))
        target_day = None
        clean_lines: list[str] = []
        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                m_t = re.search(
                    r"(?:target_completion_day|target_energization_day|target_day)\s*[:=]\s*(\d+)",
                    stripped,
                    re.IGNORECASE,
                )
                if m_t:
                    target_day = int(m_t.group(1))
                continue
            clean_lines.append(line)

        rows = list(csv.reader(clean_lines))
        if not rows:
            issues.append(
                ScheduleValidationIssue(
                    issue_id="issue_empty_csv",
                    issue_type="INCOMPLETE_SCHEDULE",
                    severity=RiskSeverity.CRITICAL,
                    message="CSV schedule file contains no activity rows.",
                )
            )
            return ParsedScheduleBundle(
                source_format="csv",
                target_completion_day=target_day,
                validation_issues=issues,
                assumptions=assumptions,
            )

        headers = [_clean_str(c) for c in rows[0]]
        tasks, deps, inferred_t = _parse_flat_task_rows(headers, [list(r) for r in rows[1:]], issues)
        return ParsedScheduleBundle(
            source_format="csv",
            target_completion_day=target_day if target_day is not None else inferred_t,
            tasks=tasks,
            dependencies=deps,
            validation_issues=issues,
            assumptions=assumptions,
        )

    if ext == ".json":
        raw_text = sanitize_untrusted_text(file_path.read_text(encoding="utf-8"))
        try:
            parsed = json.loads(raw_text)
        except Exception as exc:
            issues.append(
                ScheduleValidationIssue(
                    issue_id="issue_invalid_json",
                    issue_type="UNPARSEABLE_FILE",
                    severity=RiskSeverity.CRITICAL,
                    message=f"Unable to parse JSON schedule: {exc}",
                )
            )
            return ParsedScheduleBundle(
                source_format="json",
                target_completion_day=None,
                validation_issues=issues,
                assumptions=assumptions,
            )

        target_day = None
        raw_tasks: list[Any] = []
        raw_deps: list[Any] = []
        if isinstance(parsed, dict):
            target_day = _parse_optional_int(
                parsed.get("target_completion_day")
                or parsed.get("target_energization_day")
                or parsed.get("target_milestone_day")
            )
            raw_tasks = list(parsed.get("tasks") or parsed.get("activities") or [])
            raw_deps = list(parsed.get("dependencies") or parsed.get("edges") or [])
            if parsed.get("calendar_unit"):
                assumptions.append(f"JSON schedule specifies calendar_unit='{_clean_str(parsed['calendar_unit'])}'.")
        elif isinstance(parsed, list):
            raw_tasks = parsed
        else:
            issues.append(
                ScheduleValidationIssue(
                    issue_id="issue_json_root",
                    issue_type="UNPARSEABLE_FILE",
                    severity=RiskSeverity.CRITICAL,
                    message="JSON schedule root must be an object with 'tasks' or an array of task objects.",
                )
            )

        tasks = []
        deps: list[ScheduleDependency] = []
        inferred_t: Optional[int] = None
        for idx, t in enumerate(raw_tasks, start=1):
            if not isinstance(t, dict):
                continue
            tid = _clean_str(t.get("task_id") or t.get("id") or t.get("activity_id"))
            name = _clean_str(t.get("name") or t.get("activity") or t.get("title"))
            if not tid or not name:
                issues.append(
                    ScheduleValidationIssue(
                        issue_id=f"issue_json_task_{idx}",
                        issue_type="INCOMPLETE_SCHEDULE",
                        severity=RiskSeverity.HIGH,
                        message=f"JSON task at index {idx - 1} is missing task_id or name.",
                    )
                )
                continue
            raw_dur = t.get("duration_days") if "duration_days" in t else t.get("duration")
            dur_days, invalid_dur = _parse_duration_days(raw_dur)
            if invalid_dur:
                issues.append(
                    ScheduleValidationIssue(
                        issue_id=f"issue_dur_{tid}",
                        issue_type="INVALID_DURATION",
                        severity=RiskSeverity.CRITICAL,
                        message=f"Task '{tid}' ({name}) has missing or invalid duration '{raw_dur}'.",
                        affected_task_ids=[tid],
                    )
                )
            m_target = _parse_optional_int(t.get("milestone_target_day") or t.get("target_day"))
            if m_target is not None:
                inferred_t = max(inferred_t or 0, m_target)

            if "predecessors" in t or "depends_on" in t:
                deps.extend(
                    _parse_predecessor_expr(
                        t.get("predecessors") if "predecessors" in t else t.get("depends_on"),
                        tid,
                        issues,
                    )
                )

            tasks.append(
                ParsedTaskInput(
                    task_id=tid,
                    wbs_code=_clean_str(t.get("wbs_code") or t.get("wbs") or str(idx)) or str(idx),
                    name=name,
                    duration_days=dur_days,
                    milestone_target_day=m_target,
                    equipment_ref=_clean_str(t.get("equipment_ref") or t.get("item_code")) or None,
                    is_delivery_milestone=bool(t.get("is_delivery_milestone", False)),
                    raw_duration_text=_clean_str(raw_dur) if raw_dur is not None else None,
                    has_invalid_duration=invalid_dur,
                )
            )

        for d in raw_deps:
            if not isinstance(d, dict):
                continue
            pred = _clean_str(d.get("predecessor_id") or d.get("from") or d.get("source"))
            succ = _clean_str(d.get("successor_id") or d.get("to") or d.get("target"))
            if pred and succ:
                dtype = (_clean_str(d.get("dependency_type") or d.get("type") or "FS")).upper() or "FS"
                if dtype not in {"FS", "SS", "FF", "SF"}:
                    dtype = "FS"
                lag = _parse_optional_int(d.get("lag_days") or d.get("lag")) or 0
                deps.append(
                    ScheduleDependency(
                        predecessor_id=pred,
                        successor_id=succ,
                        dependency_type=dtype,  # type: ignore[arg-type]
                        lag_days=lag,
                    )
                )

        return ParsedScheduleBundle(
            source_format="json",
            target_completion_day=target_day if target_day is not None else inferred_t,
            tasks=tasks,
            dependencies=deps,
            validation_issues=issues,
            assumptions=assumptions,
        )

    issues.append(
        ScheduleValidationIssue(
            issue_id="issue_unsupported_fmt",
            issue_type="UNPARSEABLE_FILE",
            severity=RiskSeverity.CRITICAL,
            message=f"Unsupported schedule format '{ext}'. Supported formats: .xlsx, .csv, .json.",
        )
    )
    return ParsedScheduleBundle(
        source_format="xlsx",
        target_completion_day=None,
        validation_issues=issues,
        assumptions=assumptions,
    )
