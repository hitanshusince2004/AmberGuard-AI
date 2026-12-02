"""Deterministic NetworkX Critical Path Method (CPM) engine and delivery simulator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import networkx as nx

from app.schemas.common import RiskSeverity
from app.schemas.schedule import ScheduleDependency
from app.schemas.schedule_risk import (
    AffectedDownstreamActivity,
    ScheduleActivityResult,
    ScheduleValidationIssue,
)
from app.services.schedule_parser import ParsedTaskInput


class ScheduleGraphError(ValueError):
    """Raised when a schedule dependency graph contains structural or cyclic errors."""

    def __init__(self, issues: list[ScheduleValidationIssue]) -> None:
        self.issues = issues
        super().__init__("; ".join(i.message for i in issues))


@dataclass
class CPMComputationResult:
    """Complete NetworkX forward/backward pass output."""

    project_duration_days: int
    target_completion_day: int
    schedule_margin_days: int
    has_negative_float: bool
    critical_path_ids: list[str]
    tasks: list[ScheduleActivityResult]
    graph: nx.DiGraph


def validate_and_compute_cpm(
    tasks: list[ParsedTaskInput],
    dependencies: list[ScheduleDependency],
    target_completion_day: Optional[int] = None,
    existing_issues: Optional[list[ScheduleValidationIssue]] = None,
) -> tuple[bool, list[ScheduleValidationIssue], Optional[CPMComputationResult]]:
    """Validate DAG integrity and execute deterministic CPM forward and backward passes."""
    issues: list[ScheduleValidationIssue] = list(existing_issues or [])

    if not tasks:
        issues.append(
            ScheduleValidationIssue(
                issue_id="issue_no_tasks",
                issue_type="INCOMPLETE_SCHEDULE",
                severity=RiskSeverity.CRITICAL,
                message="Schedule contains zero valid tasks.",
            )
        )
        return False, issues, None

    task_map: dict[str, ParsedTaskInput] = {}
    for t in tasks:
        if t.task_id in task_map:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_dup_{t.task_id}",
                    issue_type="DUPLICATE_TASK_ID",
                    severity=RiskSeverity.CRITICAL,
                    message=f"Duplicate task_id '{t.task_id}' detected in schedule.",
                    affected_task_ids=[t.task_id],
                )
            )
        else:
            task_map[t.task_id] = t

    graph = nx.DiGraph()
    for tid, tdata in task_map.items():
        if tdata.duration_days is None or tdata.has_invalid_duration or tdata.duration_days < 0:
            if not any(
                i.issue_type == "INVALID_DURATION" and tid in i.affected_task_ids
                for i in issues
            ):
                issues.append(
                    ScheduleValidationIssue(
                        issue_id=f"issue_dur_{tid}",
                        issue_type="INVALID_DURATION",
                        severity=RiskSeverity.CRITICAL,
                        message=f"Task '{tid}' has missing or invalid duration.",
                        affected_task_ids=[tid],
                    )
                )
        graph.add_node(tid, duration=tdata.duration_days or 0)

    preds_by_task: dict[str, list[ScheduleDependency]] = {tid: [] for tid in task_map}
    for edge in dependencies:
        if edge.predecessor_id not in task_map:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_missing_pred_{edge.predecessor_id}_{edge.successor_id}",
                    issue_type="MISSING_PREDECESSOR",
                    severity=RiskSeverity.CRITICAL,
                    message=(
                        f"Task '{edge.successor_id}' references missing predecessor "
                        f"'{edge.predecessor_id}'."
                    ),
                    affected_task_ids=[edge.successor_id],
                )
            )
            continue
        if edge.successor_id not in task_map:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_missing_succ_{edge.predecessor_id}_{edge.successor_id}",
                    issue_type="MISSING_PREDECESSOR",
                    severity=RiskSeverity.CRITICAL,
                    message=(
                        f"Dependency references unknown successor task '{edge.successor_id}'."
                    ),
                    affected_task_ids=[edge.predecessor_id],
                )
            )
            continue
        if edge.predecessor_id == edge.successor_id:
            issues.append(
                ScheduleValidationIssue(
                    issue_id=f"issue_self_cycle_{edge.predecessor_id}",
                    issue_type="CYCLIC_DEPENDENCY",
                    severity=RiskSeverity.CRITICAL,
                    message=f"Self-referencing dependency cycle on task '{edge.predecessor_id}'.",
                    affected_task_ids=[edge.predecessor_id],
                )
            )
            continue

        graph.add_edge(
            edge.predecessor_id,
            edge.successor_id,
            dependency_type=edge.dependency_type,
            lag_days=int(edge.lag_days),
        )
        preds_by_task[edge.successor_id].append(edge)

    if not nx.is_directed_acyclic_graph(graph):
        try:
            cycle_edges = nx.find_cycle(graph, orientation="original")
            cycle_nodes = list(dict.fromkeys([u for u, _, _ in cycle_edges] + [cycle_edges[-1][1]]))
        except Exception:
            cycle_nodes = []
        issues.append(
            ScheduleValidationIssue(
                issue_id="issue_cycle_detected",
                issue_type="CYCLIC_DEPENDENCY",
                severity=RiskSeverity.CRITICAL,
                message=(
                    "Schedule contains a cyclic dependency loop"
                    + (f": {' -> '.join(cycle_nodes)}" if cycle_nodes else ".")
                ),
                affected_task_ids=cycle_nodes,
            )
        )

    if any(i.severity == RiskSeverity.CRITICAL for i in issues):
        return False, issues, None

    topo_order = list(nx.topological_sort(graph))

    # Forward pass (earliest start & earliest finish)
    es: dict[str, int] = {}
    ef: dict[str, int] = {}
    for tid in topo_order:
        preds = list(graph.predecessors(tid))
        dur = int(graph.nodes[tid]["duration"])
        if not preds:
            es[tid] = 0
        else:
            candidates: list[int] = []
            for p in preds:
                edata = graph.edges[p, tid]
                lag = int(edata["lag_days"])
                dtype = edata["dependency_type"]
                if dtype == "FS":
                    candidates.append(ef[p] + lag)
                elif dtype == "SS":
                    candidates.append(es[p] + lag)
                elif dtype == "FF":
                    candidates.append(ef[p] + lag - dur)
                elif dtype == "SF":
                    candidates.append(es[p] + lag - dur)
            es[tid] = max(0, max(candidates))
        ef[tid] = es[tid] + dur

    project_duration = max(ef.values()) if ef else 0
    target_day = target_completion_day if target_completion_day is not None else project_duration

    # Target-anchored backward pass (latest start & latest finish)
    ls: dict[str, int] = {}
    lf: dict[str, int] = {}
    for tid in reversed(topo_order):
        succs = list(graph.successors(tid))
        dur = int(graph.nodes[tid]["duration"])
        if not succs:
            lf[tid] = target_day
        else:
            finish_candidates: list[int] = []
            for s in succs:
                edata = graph.edges[tid, s]
                lag = int(edata["lag_days"])
                dtype = edata["dependency_type"]
                if dtype == "FS":
                    finish_candidates.append(ls[s] - lag)
                elif dtype == "SS":
                    finish_candidates.append(ls[s] - lag + dur)
                elif dtype == "FF":
                    finish_candidates.append(lf[s] - lag)
                elif dtype == "SF":
                    finish_candidates.append(lf[s] - lag + dur)
            lf[tid] = min(finish_candidates)
        ls[tid] = lf[tid] - dur

    project_margin = target_day - project_duration
    critical_path_ids = [
        tid for tid in topo_order if (ls[tid] - es[tid]) == project_margin
    ]
    critical_set = set(critical_path_ids)

    computed_tasks: list[ScheduleActivityResult] = []
    for tid in topo_order:
        t_in = task_map[tid]
        total_float = ls[tid] - es[tid]
        succs = list(graph.successors(tid))
        if not succs:
            free_float = target_day - ef[tid]
        else:
            ff_candidates = []
            for s in succs:
                edata = graph.edges[tid, s]
                if edata["dependency_type"] == "FS":
                    ff_candidates.append(es[s] - ef[tid] - int(edata["lag_days"]))
                else:
                    ff_candidates.append(total_float)
            free_float = min(ff_candidates)

        computed_tasks.append(
            ScheduleActivityResult(
                task_id=tid,
                wbs_code=t_in.wbs_code,
                name=t_in.name,
                equipment_ref=t_in.equipment_ref,
                is_delivery_milestone=t_in.is_delivery_milestone,
                duration_days=int(t_in.duration_days or 0),
                early_start_day=es[tid],
                early_finish_day=ef[tid],
                late_start_day=ls[tid],
                late_finish_day=lf[tid],
                total_float_days=total_float,
                free_float_days=free_float,
                is_critical=(tid in critical_set or total_float <= 0),
                predecessors=preds_by_task[tid],
            )
        )

    return (
        True,
        issues,
        CPMComputationResult(
            project_duration_days=project_duration,
            target_completion_day=target_day,
            schedule_margin_days=project_margin,
            has_negative_float=project_duration > target_day,
            critical_path_ids=critical_path_ids,
            tasks=computed_tasks,
            graph=graph,
        ),
    )


def identify_delivery_task_and_vendor_chain(
    baseline: CPMComputationResult,
) -> tuple[str, list[str]]:
    """Locate the primary equipment site delivery milestone and vendor-controlled upstream chain."""
    explicit_deliv = [t for t in baseline.tasks if t.is_delivery_milestone]
    if explicit_deliv:
        deliv_task = explicit_deliv[-1]
    else:
        delivery_keywords = ("ddp", "freight", "delivery", "arrival", "shipment", "equipment supply")
        candidates = [
            t
            for t in baseline.tasks
            if any(k in t.name.lower() for k in delivery_keywords)
        ]
        if candidates:
            # Choose the latest procurement/freight delivery activity feeding site installation
            deliv_task = max(candidates, key=lambda t: t.early_finish_day)
        else:
            # Fallback to middle activity before commissioning/energization
            non_zero = [t for t in baseline.tasks if t.duration_days > 0]
            deliv_task = non_zero[len(non_zero) // 2] if non_zero else baseline.tasks[0]

    # Collect vendor-controlled procurement/fabrication/FAT/freight ancestors directly driving delivery task
    vendor_chain_keywords = (
        "procurement",
        "long-lead",
        "long lead",
        "fabrication",
        "manufacturing",
        "factory",
        "fat",
        "freight",
        "delivery",
        "shipment",
        "equipment",
        "supply",
        "assembly",
    )
    ancestors = nx.ancestors(baseline.graph, deliv_task.task_id)
    chain_ids = [
        t.task_id
        for t in baseline.tasks
        if t.task_id in ancestors
        and t.duration_days > 0
        and any(kw in t.name.lower() for kw in vendor_chain_keywords)
        and not any(ow in t.name.lower() for ow in ("owner", "review", "civil", "submittal prep"))
    ]
    chain_ids.append(deliv_task.task_id)
    return deliv_task.task_id, chain_ids


def simulate_delivery_on_schedule(
    *,
    original_tasks: list[ParsedTaskInput],
    dependencies: list[ScheduleDependency],
    baseline: CPMComputationResult,
    predicted_arrival_days: int,
    what_if_delay_days: int = 0,
) -> tuple[
    str,
    int,
    int,
    int,
    int,
    CPMComputationResult,
    list[AffectedDownstreamActivity],
]:
    """Update the equipment delivery milestone chain for a vendor scenario and recompute CPM."""
    delivery_task_id, vendor_chain_ids = identify_delivery_task_and_vendor_chain(baseline)
    baseline_by_id = {t.task_id: t for t in baseline.tasks}
    base_deliv = baseline_by_id[delivery_task_id]

    target_arrival = max(0, predicted_arrival_days + what_if_delay_days)
    delta_days = target_arrival - base_deliv.early_finish_day

    # Intrinsic branch float relative to baseline project completion (how much delay is absorbed before extending project)
    intrinsic_branch_float = max(
        0, base_deliv.total_float_days - baseline.schedule_margin_days
    )

    sim_tasks = [
        ParsedTaskInput(
            task_id=t.task_id,
            wbs_code=t.wbs_code,
            name=t.name,
            duration_days=t.duration_days,
            milestone_target_day=t.milestone_target_day,
            equipment_ref=t.equipment_ref,
            is_delivery_milestone=t.is_delivery_milestone,
        )
        for t in original_tasks
    ]
    sim_by_id = {t.task_id: t for t in sim_tasks}

    if delta_days > 0:
        # Increase duration on the delivery/long-lead driver task so EF reaches target_arrival
        target_t = sim_by_id[delivery_task_id]
        target_t.duration_days = (target_t.duration_days or 0) + delta_days
    elif delta_days < 0:
        # Reduce durations cleanly across vendor-controlled chain without dropping below 0
        remaining_reduction = abs(delta_days)
        # Reduce upstream fabrication/procurement first, preserving FAT/freight minimum 1 day if possible
        for cid in vendor_chain_ids:
            if remaining_reduction <= 0:
                break
            ct = sim_by_id[cid]
            cur_dur = ct.duration_days or 0
            floor = 1 if cid == delivery_task_id and cur_dur > 0 else 0
            reducible = max(0, cur_dur - floor)
            take = min(reducible, remaining_reduction)
            ct.duration_days = cur_dur - take
            remaining_reduction -= take

    ok, issues, revised = validate_and_compute_cpm(
        sim_tasks,
        dependencies,
        target_completion_day=baseline.target_completion_day,
    )
    if not ok or revised is None:
        raise ScheduleGraphError(issues)

    rev_by_id = {t.task_id: t for t in revised.tasks}
    descendants = nx.descendants(baseline.graph, delivery_task_id)
    affected_downstream: list[AffectedDownstreamActivity] = []
    for t in revised.tasks:
        if t.task_id not in descendants:
            continue
        base_t = baseline_by_id[t.task_id]
        affected_downstream.append(
            AffectedDownstreamActivity(
                task_id=t.task_id,
                name=t.name,
                baseline_early_start_day=base_t.early_start_day,
                baseline_early_finish_day=base_t.early_finish_day,
                revised_early_start_day=t.early_start_day,
                revised_early_finish_day=t.early_finish_day,
                start_slip_days=t.early_start_day - base_t.early_start_day,
                finish_slip_days=t.early_finish_day - base_t.early_finish_day,
                baseline_is_critical=base_t.is_critical,
                revised_is_critical=t.is_critical,
                became_critical=(not base_t.is_critical and t.is_critical),
            )
        )

    revised_deliv_ef = rev_by_id[delivery_task_id].early_finish_day
    return (
        delivery_task_id,
        base_deliv.early_finish_day,
        revised_deliv_ef,
        intrinsic_branch_float,
        delta_days,
        revised,
        affected_downstream,
    )
