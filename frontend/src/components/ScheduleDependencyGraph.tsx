import { type MouseEvent, useMemo, useRef, useState } from "react";
import type {
  ScheduleActivityResult,
  ScheduleDependency,
} from "../types/procurement";
import { Card, CardHeader } from "./ui/Card";
import { Tabs } from "./ui/FormControls";
import { StatusBadge } from "./ui/StatusBadge";

interface ScheduleDependencyGraphProps {
  tasks: ScheduleActivityResult[];
  dependencies: ScheduleDependency[];
  criticalPathIds: string[];
  targetCompletionDay?: number | null;
  projectDurationDays?: number | null;
  highlightedTaskId?: string | null;
  affectedTaskIds?: string[];
  title?: string;
}

interface PositionedNode {
  task: ScheduleActivityResult;
  level: number;
  x: number;
  y: number;
}

const NODE_W = 194;
const NODE_H = 68;
const COL_GAP = 64;
const ROW_GAP = 18;
const PAD = 24;

export function ScheduleDependencyGraph({
  tasks,
  dependencies,
  criticalPathIds,
  targetCompletionDay,
  projectDurationDays,
  highlightedTaskId,
  affectedTaskIds = [],
  title = "Interactive Activity Dependency Network & Critical Path",
}: ScheduleDependencyGraphProps) {
  const [viewMode, setViewMode] = useState<"dag" | "timeline">("dag");
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(
    highlightedTaskId ?? criticalPathIds[0] ?? tasks[0]?.task_id ?? null
  );
  const [zoom, setZoom] = useState<number>(1);
  const [pan, setPan] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const draggingRef = useRef<{ startX: number; startY: number; origX: number; origY: number } | null>(null);
  const movedRef = useRef(false);

  const affectedSet = useMemo(() => new Set(affectedTaskIds), [affectedTaskIds]);
  const criticalSet = useMemo(() => new Set(criticalPathIds), [criticalPathIds]);

  const layout = useMemo(() => {
    if (tasks.length === 0) {
      return {
        nodes: [] as PositionedNode[],
        nodeMap: new Map<string, PositionedNode>(),
        edges: [] as {
          dep: ScheduleDependency;
          from: PositionedNode;
          to: PositionedNode;
          isCriticalEdge: boolean;
          isAffectedEdge: boolean;
        }[],
        width: 600,
        height: 220,
      };
    }

    const byId = new Map<string, ScheduleActivityResult>();
    tasks.forEach((t) => byId.set(t.task_id, t));

    const preds = new Map<string, string[]>();
    const levels = new Map<string, number>();
    tasks.forEach((t) => {
      preds.set(t.task_id, []);
      levels.set(t.task_id, 0);
    });

    dependencies.forEach((d) => {
      if (byId.has(d.predecessor_id) && byId.has(d.successor_id)) {
        preds.get(d.successor_id)?.push(d.predecessor_id);
      }
    });

    for (let iter = 0; iter < tasks.length; iter += 1) {
      let changed = false;
      for (const t of tasks) {
        const pList = preds.get(t.task_id) ?? [];
        if (pList.length === 0) continue;
        const maxPred = Math.max(...pList.map((pid) => levels.get(pid) ?? 0));
        const nextLevel = maxPred + 1;
        if (nextLevel > (levels.get(t.task_id) ?? 0)) {
          levels.set(t.task_id, nextLevel);
          changed = true;
        }
      }
      if (!changed) break;
    }

    const columns = new Map<number, ScheduleActivityResult[]>();
    tasks.forEach((t) => {
      const lvl = levels.get(t.task_id) ?? 0;
      const bucket = columns.get(lvl) ?? [];
      bucket.push(t);
      columns.set(lvl, bucket);
    });

    const sortedLevels = Array.from(columns.keys()).sort((a, b) => a - b);
    let maxRows = 1;
    sortedLevels.forEach((lvl) => {
      const bucket = columns.get(lvl) ?? [];
      bucket.sort((a, b) => {
        if (a.is_critical !== b.is_critical) return a.is_critical ? -1 : 1;
        if (a.early_start_day !== b.early_start_day) {
          return a.early_start_day - b.early_start_day;
        }
        return a.task_id.localeCompare(b.task_id);
      });
      maxRows = Math.max(maxRows, bucket.length);
    });

    const maxContentH = maxRows * NODE_H + Math.max(0, maxRows - 1) * ROW_GAP;
    const nodes: PositionedNode[] = [];
    const nodeMap = new Map<string, PositionedNode>();

    sortedLevels.forEach((lvl, colIdx) => {
      const bucket = columns.get(lvl) ?? [];
      const colH = bucket.length * NODE_H + Math.max(0, bucket.length - 1) * ROW_GAP;
      const startY = PAD + (maxContentH - colH) / 2;
      const x = PAD + colIdx * (NODE_W + COL_GAP);

      bucket.forEach((task, rowIdx) => {
        const y = startY + rowIdx * (NODE_H + ROW_GAP);
        const placed: PositionedNode = { task, level: lvl, x, y };
        nodes.push(placed);
        nodeMap.set(task.task_id, placed);
      });
    });

    const edges = dependencies
      .map((dep) => {
        const from = nodeMap.get(dep.predecessor_id);
        const to = nodeMap.get(dep.successor_id);
        if (!from || !to) return null;
        const isCriticalEdge =
          from.task.is_critical &&
          to.task.is_critical &&
          criticalSet.has(from.task.task_id) &&
          criticalSet.has(to.task.task_id);
        const isAffectedEdge =
          affectedSet.has(from.task.task_id) || affectedSet.has(to.task.task_id);
        return { dep, from, to, isCriticalEdge, isAffectedEdge };
      })
      .filter((item): item is NonNullable<typeof item> => item !== null);

    const width =
      PAD * 2 +
      Math.max(1, sortedLevels.length) * NODE_W +
      Math.max(0, sortedLevels.length - 1) * COL_GAP;
    const height = PAD * 2 + maxContentH;

    return { nodes, nodeMap, edges, width, height };
  }, [tasks, dependencies, criticalSet, affectedSet]);

  const effectiveSelectedId =
    selectedTaskId && layout.nodeMap.has(selectedTaskId)
      ? selectedTaskId
      : highlightedTaskId && layout.nodeMap.has(highlightedTaskId)
      ? highlightedTaskId
      : criticalPathIds[0] ?? tasks[0]?.task_id ?? null;

  const selectedTask = effectiveSelectedId
    ? layout.nodeMap.get(effectiveSelectedId)?.task ?? null
    : null;

  const successorsOfSelected = useMemo(() => {
    if (!effectiveSelectedId) return [];
    return dependencies.filter((d) => d.predecessor_id === effectiveSelectedId);
  }, [dependencies, effectiveSelectedId]);

  const maxTimelineDay = Math.max(
    1,
    projectDurationDays ?? 1,
    targetCompletionDay ?? 1,
    ...tasks.map((t) => Math.max(t.early_finish_day, t.late_finish_day))
  );

  function handleMouseDown(e: MouseEvent<HTMLDivElement>) {
    movedRef.current = false;
    draggingRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      origX: pan.x,
      origY: pan.y,
    };
  }

  function handleMouseMove(e: MouseEvent<HTMLDivElement>) {
    if (!draggingRef.current) return;
    const dx = e.clientX - draggingRef.current.startX;
    const dy = e.clientY - draggingRef.current.startY;
    if (Math.abs(dx) > 4 || Math.abs(dy) > 4) {
      movedRef.current = true;
    }
    setPan({
      x: draggingRef.current.origX + dx,
      y: draggingRef.current.origY + dy,
    });
  }

  function handleMouseUp() {
    draggingRef.current = null;
  }

  if (tasks.length === 0) return null;

  return (
    <Card>
      <CardHeader
        eyebrow="NetworkX Dependency Graph &amp; CPM"
        title={title}
        subtitle="Drag canvas to pan, adjust zoom level, or click any node to inspect ES/EF/LS/LF, float, and dependency edges."
        actions={
          <Tabs
            value={viewMode}
            onChange={setViewMode}
            options={[
              { key: "dag", label: "DAG Network" },
              { key: "timeline", label: "Critical Path Timeline" },
            ]}
          />
        }
      />

      {/* Critical Path Strip */}
      <div className="mt-4 flex flex-wrap items-center gap-1.5 rounded-lg border border-slate-800 bg-[#090d16] px-3 py-2 text-xs">
        <span className="mr-1 font-semibold text-amber-400">Critical Path:</span>
        {criticalPathIds.length === 0 ? (
          <span className="text-slate-400">Unavailable</span>
        ) : (
          criticalPathIds.map((cid, idx) => (
            <span key={cid} className="inline-flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setSelectedTaskId(cid)}
                className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold transition-colors ${
                  effectiveSelectedId === cid
                    ? "bg-amber-400 text-slate-950"
                    : "bg-amber-500/15 text-amber-300 hover:bg-amber-500/25"
                }`}
              >
                {cid}
              </button>
              {idx < criticalPathIds.length - 1 && (
                <span className="text-slate-600">-&gt;</span>
              )}
            </span>
          ))
        )}
      </div>

      {viewMode === "dag" ? (
        <div className="mt-3 space-y-2">
          {/* Zoom & Pan Bar */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
            <div className="flex flex-wrap items-center gap-4">
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-xs border border-amber-400 bg-amber-500/30" />
                Critical
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-xs border border-rose-400 bg-rose-500/30" />
                Slipped / Affected
              </span>
              <span className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-xs border border-sky-400 bg-sky-500/30" />
                Delivery Milestone
              </span>
            </div>

            <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-[#090d16] p-1">
              <button
                type="button"
                aria-label="Zoom out graph"
                onClick={() => setZoom((z) => Math.max(0.55, +(z - 0.15).toFixed(2)))}
                className="rounded px-2 py-0.5 font-mono text-slate-300 hover:bg-slate-800"
              >
                -
              </button>
              <span className="px-1.5 font-mono text-slate-200 tabular-nums">
                {Math.round(zoom * 100)}%
              </span>
              <button
                type="button"
                aria-label="Zoom in graph"
                onClick={() => setZoom((z) => Math.min(1.8, +(z + 0.15).toFixed(2)))}
                className="rounded px-2 py-0.5 font-mono text-slate-300 hover:bg-slate-800"
              >
                +
              </button>
              <button
                type="button"
                onClick={() => {
                  setZoom(1);
                  setPan({ x: 0, y: 0 });
                }}
                className="ml-1 rounded border-l border-slate-800 px-2 py-0.5 text-slate-400 hover:text-white"
              >
                Reset
              </button>
            </div>
          </div>

          <div
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            className="relative h-[380px] cursor-grab overflow-hidden rounded-xl border border-slate-800 bg-[#090d16] active:cursor-grabbing"
          >
            <div
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                transformOrigin: "0 0",
              }}
              className="inline-block select-none"
            >
              <svg
                width={layout.width}
                height={layout.height}
                viewBox={`0 0 ${layout.width} ${layout.height}`}
              >
                <defs>
                  <marker
                    id="arrow-norm"
                    viewBox="0 0 10 10"
                    refX="8"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
                  </marker>
                  <marker
                    id="arrow-crit"
                    viewBox="0 0 10 10"
                    refX="8"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b" />
                  </marker>
                  <marker
                    id="arrow-aff"
                    viewBox="0 0 10 10"
                    refX="8"
                    refY="5"
                    markerWidth="6"
                    markerHeight="6"
                    orient="auto-start-reverse"
                  >
                    <path d="M 0 1 L 10 5 L 0 9 z" fill="#f43f5e" />
                  </marker>
                </defs>

                {layout.edges.map(({ dep, from, to, isCriticalEdge, isAffectedEdge }) => {
                  const x1 = from.x + NODE_W;
                  const y1 = from.y + NODE_H / 2;
                  const x2 = to.x;
                  const y2 = to.y + NODE_H / 2;
                  const dx = Math.max(24, (x2 - x1) * 0.5);
                  const stroke = isAffectedEdge
                    ? "#f43f5e"
                    : isCriticalEdge
                    ? "#f59e0b"
                    : "#475569";
                  const marker = isAffectedEdge
                    ? "url(#arrow-aff)"
                    : isCriticalEdge
                    ? "url(#arrow-crit)"
                    : "url(#arrow-norm)";

                  return (
                    <path
                      key={`${dep.predecessor_id}-${dep.successor_id}-${dep.dependency_type}`}
                      d={`M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`}
                      fill="none"
                      stroke={stroke}
                      strokeWidth={isCriticalEdge || isAffectedEdge ? 2.1 : 1.3}
                      strokeDasharray={dep.dependency_type === "FS" ? undefined : "4 3"}
                      markerEnd={marker}
                      opacity={isCriticalEdge || isAffectedEdge ? 0.95 : 0.65}
                    />
                  );
                })}

                {layout.nodes.map(({ task, x, y }) => {
                  const isSelected = effectiveSelectedId === task.task_id;
                  const isHighlighted = highlightedTaskId === task.task_id;
                  const isAffected = affectedSet.has(task.task_id);

                  let fill = "#0e1524";
                  let stroke = "#334155";
                  if (task.is_critical) {
                    fill = "#2a1608";
                    stroke = "#f59e0b";
                  }
                  if (isAffected) {
                    fill = "#2d0b16";
                    stroke = "#f43f5e";
                  }
                  if (isHighlighted) {
                    stroke = "#38bdf8";
                  }
                  if (isSelected) {
                    stroke = "#fbbf24";
                  }

                  const shortName =
                    task.name.length > 26 ? `${task.name.slice(0, 24)}..` : task.name;

                  return (
                    <g
                      key={task.task_id}
                      transform={`translate(${x}, ${y})`}
                      onClick={() => {
                        if (!movedRef.current) setSelectedTaskId(task.task_id);
                      }}
                      className="cursor-pointer"
                    >
                      <rect
                        width={NODE_W}
                        height={NODE_H}
                        rx={8}
                        fill={fill}
                        stroke={stroke}
                        strokeWidth={isSelected || isHighlighted ? 2.3 : 1.3}
                      />
                      <text
                        x={10}
                        y={18}
                        fill={task.is_critical ? "#fcd34d" : "#f8fafc"}
                        fontSize={11}
                        fontWeight="bold"
                        fontFamily="ui-monospace, SFMono-Regular, monospace"
                      >
                        {task.task_id}
                        {task.is_delivery_milestone ? " [DELIV]" : ""}
                      </text>
                      <text
                        x={NODE_W - 10}
                        y={18}
                        textAnchor="end"
                        fill={task.total_float_days <= 0 ? "#fbbf24" : "#94a3b8"}
                        fontSize={10}
                        fontFamily="ui-monospace, SFMono-Regular, monospace"
                      >
                        TF:{task.total_float_days}d
                      </text>
                      <text x={10} y={36} fill="#e2e8f0" fontSize={11}>
                        {shortName}
                      </text>
                      <text
                        x={10}
                        y={54}
                        fill="#94a3b8"
                        fontSize={10}
                        fontFamily="ui-monospace, SFMono-Regular, monospace"
                      >
                        D:{task.duration_days}d | ES:{task.early_start_day} EF:
                        {task.early_finish_day}
                      </text>
                    </g>
                  );
                })}
              </svg>
            </div>
          </div>
        </div>
      ) : (
        <div className="mt-4 overflow-x-auto rounded-xl border border-slate-800 bg-[#090d16] p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between text-xs text-slate-400">
            <span>
              Timeline: Day 0 to Day {maxTimelineDay}
              {targetCompletionDay !== null && targetCompletionDay !== undefined
                ? ` • Contractual Target: Day ${targetCompletionDay}`
                : ""}
            </span>
            <span>Solid = Activity Window (ES..EF) • Dashed = Total Float (EF..LF)</span>
          </div>

          <div className="min-w-[680px] space-y-2">
            {[...tasks]
              .sort(
                (a, b) =>
                  a.early_start_day - b.early_start_day || a.task_id.localeCompare(b.task_id)
              )
              .map((t) => {
                const startPct = (t.early_start_day / maxTimelineDay) * 100;
                const durPct = Math.max(1.2, (t.duration_days / maxTimelineDay) * 100);
                const floatPct =
                  t.total_float_days > 0
                    ? Math.min(
                        100 - startPct - durPct,
                        (t.total_float_days / maxTimelineDay) * 100
                      )
                    : 0;
                const targetPct =
                  targetCompletionDay !== null && targetCompletionDay !== undefined
                    ? Math.min(100, (targetCompletionDay / maxTimelineDay) * 100)
                    : null;
                const isAff = affectedSet.has(t.task_id);

                return (
                  <button
                    key={t.task_id}
                    type="button"
                    onClick={() => setSelectedTaskId(t.task_id)}
                    className={`grid w-full grid-cols-12 items-center gap-3 rounded-md px-2 py-1.5 text-left text-xs transition-colors ${
                      effectiveSelectedId === t.task_id
                        ? "bg-slate-800/80 ring-1 ring-amber-400/50"
                        : "hover:bg-slate-900"
                    }`}
                  >
                    <div className="col-span-4 truncate">
                      <span className="font-mono font-semibold text-white">{t.task_id}</span>{" "}
                      <span className="text-slate-300">{t.name}</span>
                    </div>

                    <div className="relative col-span-6 h-5 rounded bg-slate-900 ring-1 ring-slate-800">
                      {targetPct !== null && (
                        <div
                          className="absolute top-0 bottom-0 z-10 border-l-2 border-dashed border-sky-400/70"
                          style={{ left: `${targetPct}%` }}
                          title={`Target Completion Day ${targetCompletionDay}`}
                        />
                      )}
                      <div
                        className={`absolute top-1 bottom-1 rounded-xs ${
                          isAff
                            ? "bg-rose-500"
                            : t.is_critical
                            ? "bg-amber-500"
                            : t.is_delivery_milestone
                            ? "bg-sky-500"
                            : "bg-slate-500"
                        }`}
                        style={{
                          left: `${Math.min(98.5, startPct)}%`,
                          width: `${Math.min(100 - startPct, durPct)}%`,
                        }}
                      />
                      {floatPct > 0 && (
                        <div
                          className="absolute top-1.5 bottom-1.5 rounded-r-xs border border-dashed border-slate-500 bg-slate-700/40"
                          style={{
                            left: `${Math.min(99, startPct + durPct)}%`,
                            width: `${floatPct}%`,
                          }}
                        />
                      )}
                    </div>

                    <div className="col-span-2 text-right font-mono text-[11px] text-slate-300 tabular-nums">
                      D{t.early_start_day}-D{t.early_finish_day}{" "}
                      <span
                        className={
                          t.total_float_days < 0
                            ? "text-rose-300"
                            : t.total_float_days === 0
                            ? "text-amber-300"
                            : "text-emerald-300"
                        }
                      >
                        (TF:{t.total_float_days}d)
                      </span>
                    </div>
                  </button>
                );
              })}
          </div>
        </div>
      )}

      {/* Selected Activity Node Inspector */}
      {selectedTask && (
        <div className="mt-4 rounded-xl border border-slate-800 bg-[#090d16] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="font-mono text-xs font-bold text-amber-400">
                {selectedTask.task_id}
              </span>{" "}
              <span className="text-xs font-semibold text-white">{selectedTask.name}</span>
              {selectedTask.equipment_ref && (
                <StatusBadge
                  tone="sky"
                  label={`Equipment: ${selectedTask.equipment_ref}`}
                  className="ml-2"
                />
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge tone="slate" label={`WBS ${selectedTask.wbs_code}`} />
              <StatusBadge
                tone={selectedTask.is_critical ? "amber" : "slate"}
                label={selectedTask.is_critical ? "CRITICAL PATH" : "NON-CRITICAL"}
              />
            </div>
          </div>

          <div className="mt-3 grid gap-2 text-xs sm:grid-cols-6">
            {[
              ["Duration", `${selectedTask.duration_days} d`],
              [
                "Early (ES / EF)",
                `D${selectedTask.early_start_day} / D${selectedTask.early_finish_day}`,
              ],
              [
                "Late (LS / LF)",
                `D${selectedTask.late_start_day} / D${selectedTask.late_finish_day}`,
              ],
              ["Total Float", `${selectedTask.total_float_days} d`],
              ["Free Float", `${selectedTask.free_float_days} d`],
              [
                "Edges",
                `${selectedTask.predecessors.length} in / ${successorsOfSelected.length} out`,
              ],
            ].map(([lbl, val]) => (
              <div
                key={lbl}
                className="rounded-lg border border-slate-800/80 bg-[#0d1422] p-2.5"
              >
                <div className="text-[10px] text-slate-400">{lbl}</div>
                <div className="mt-0.5 font-mono font-semibold text-white tabular-nums">
                  {val}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}
