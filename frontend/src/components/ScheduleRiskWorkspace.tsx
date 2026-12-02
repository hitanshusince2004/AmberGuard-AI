import { FormEvent, useState } from "react";
import type {
  DocumentRecord,
  EvidenceCitation,
  RiskSeverity,
  ScheduleRiskReport,
} from "../types/procurement";
import { ScheduleDependencyGraph } from "./ScheduleDependencyGraph";

interface ScheduleRiskWorkspaceProps {
  projectId: string;
  scheduleDocs: DocumentRecord[];
  quotationDocsCount: number;
  report: ScheduleRiskReport | null;
  analyzing: boolean;
  loadingSampleSchedule: boolean;
  uploadingSchedule: boolean;
  onUploadScheduleFile: (file: File) => Promise<void>;
  onLoadSampleSchedule: () => Promise<void>;
  onRunAnalysis: (params: {
    scheduleDocumentId?: string;
    dailyDelayCostUsd: number | null;
    whatIfDelayDays: number;
    whatIfVendorId?: string;
  }) => Promise<void>;
  onSimulateWhatIf: (params: {
    scheduleDocumentId?: string;
    dailyDelayCostUsd: number | null;
    whatIfDelayDays: number;
    whatIfVendorId?: string;
  }) => Promise<void>;
  onSelectCitation: (citation: EvidenceCitation) => void;
}

function severityPillClass(severity: RiskSeverity): string {
  switch (severity) {
    case "CRITICAL":
      return "bg-rose-600/25 text-rose-200 ring-rose-500/50";
    case "HIGH":
      return "bg-rose-500/20 text-rose-300 ring-rose-500/40";
    case "MEDIUM":
      return "bg-amber-500/20 text-amber-300 ring-amber-500/40";
    default:
      return "bg-emerald-500/20 text-emerald-300 ring-emerald-500/40";
  }
}

function formatUsd(val: number | null | undefined): string {
  if (val === null || val === undefined) return "Not provided";
  return `$${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function ScheduleRiskWorkspace({
  projectId,
  scheduleDocs,
  quotationDocsCount,
  report,
  analyzing,
  loadingSampleSchedule,
  uploadingSchedule,
  onUploadScheduleFile,
  onLoadSampleSchedule,
  onRunAnalysis,
  onSimulateWhatIf,
  onSelectCitation,
}: ScheduleRiskWorkspaceProps) {
  const [localScheduleFile, setLocalScheduleFile] = useState<File | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [dailyDelayCostInput, setDailyDelayCostInput] = useState<string>("");
  const [whatIfDelayDays, setWhatIfDelayDays] = useState<number>(
    report?.what_if_delay_days_applied ?? 0
  );
  const [whatIfVendorId, setWhatIfVendorId] = useState<string>("");
  const [graphScope, setGraphScope] = useState<string>("BASELINE");

  const parsedDailyCost =
    dailyDelayCostInput.trim() === ""
      ? report?.daily_delay_cost_usd ?? null
      : Number.isFinite(Number(dailyDelayCostInput)) && Number(dailyDelayCostInput) >= 0
      ? Number(dailyDelayCostInput)
      : null;

  const activeSim =
    graphScope === "BASELINE"
      ? report?.vendor_simulations[0] ?? null
      : report?.vendor_simulations.find((s) => s.vendor_id === graphScope) ??
        report?.vendor_simulations[0] ??
        null;

  const graphTasks =
    graphScope !== "BASELINE" && activeSim && activeSim.revised_tasks.length > 0
      ? activeSim.revised_tasks
      : report?.baseline_tasks ?? [];

  const graphCriticalPath =
    graphScope !== "BASELINE" && activeSim && activeSim.revised_critical_path_ids.length > 0
      ? activeSim.revised_critical_path_ids
      : report?.baseline_critical_path_ids ?? [];

  const graphAffectedIds =
    graphScope !== "BASELINE" && activeSim
      ? activeSim.affected_downstream_activities.map((a) => a.task_id)
      : [];

  async function handleLocalScheduleUpload(e: FormEvent) {
    e.preventDefault();
    if (!localScheduleFile) return;
    await onUploadScheduleFile(localScheduleFile);
    setLocalScheduleFile(null);
  }

  return (
    <section className="space-y-6">
      {/* Schedule Ingestion & Simulation Controls */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
              Schedule Risk Intelligence Agent (NetworkX CPM)
            </p>
            <h2 className="mt-0.5 text-base font-semibold text-white">
              Schedule Controls, Upload &amp; What-If Simulator
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Computes Critical Path Method (forward/backward pass) from CSV, JSON, or XLSX
              dependency graphs, tests float absorption against vendor delivery commitments,
              and measures downstream task slips.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => onLoadSampleSchedule()}
              disabled={loadingSampleSchedule}
              className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-semibold text-amber-300 transition hover:bg-amber-500/20 disabled:opacity-50"
            >
              {loadingSampleSchedule
                ? "Loading Schedule..."
                : "Load Sample Project Schedule"}
            </button>

            <button
              type="button"
              onClick={() =>
                onRunAnalysis({
                  scheduleDocumentId: selectedDocId || undefined,
                  dailyDelayCostUsd: parsedDailyCost,
                  whatIfDelayDays: 0,
                  whatIfVendorId: undefined,
                })
              }
              disabled={analyzing || scheduleDocs.length === 0}
              className="rounded-lg bg-amber-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-amber-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {analyzing ? "Computing CPM..." : "Run Schedule Risk Analysis"}
            </button>
          </div>
        </div>

        {/* Upload Schedule + What-If Controls */}
        <div className="mt-5 grid gap-4 lg:grid-cols-12">
          <form
            onSubmit={handleLocalScheduleUpload}
            className="rounded-lg border border-slate-800 bg-slate-950/70 p-4 lg:col-span-5"
          >
            <div className="text-xs font-semibold text-white">
              Project Schedule Upload (.xlsx, .csv, .json)
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Active schedules for <span className="font-mono text-amber-300">{projectId}</span>:{" "}
              {scheduleDocs.length} | Linked quotations: {quotationDocsCount}
            </p>

            {scheduleDocs.length > 0 && (
              <div className="mt-2.5">
                <label className="block text-[11px] font-medium text-slate-400">
                  Target Schedule File
                </label>
                <select
                  value={selectedDocId || scheduleDocs[scheduleDocs.length - 1]?.document_id || ""}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-amber-400 focus:outline-none"
                >
                  {scheduleDocs.map((d) => (
                    <option key={d.document_id} value={d.document_id}>
                      {d.sanitized_filename} ({d.document_id})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="mt-3 flex flex-wrap items-center gap-2">
              <input
                type="file"
                accept=".xlsx,.csv,.json"
                onChange={(e) => setLocalScheduleFile(e.target.files?.[0] ?? null)}
                className="block flex-1 text-xs text-slate-300 file:mr-2.5 file:rounded-md file:border-0 file:bg-amber-500/20 file:px-2.5 file:py-1 file:text-xs file:font-semibold file:text-amber-300 hover:file:bg-amber-500/30"
              />
              <button
                type="submit"
                disabled={uploadingSchedule || !localScheduleFile}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-amber-300 ring-1 ring-amber-500/30 transition hover:bg-slate-700 disabled:opacity-50"
              >
                {uploadingSchedule ? "Uploading..." : "Upload Schedule"}
              </button>
            </div>
          </form>

          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4 lg:col-span-7">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-semibold text-white">
                What-If Delivery &amp; Delay Cost Simulation
              </div>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                Delay costs are strictly user-provided
              </span>
            </div>

            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <div>
                <label className="block text-[11px] font-medium text-slate-400">
                  Daily Delay Cost (USD / Day, Optional)
                </label>
                <input
                  type="number"
                  min={0}
                  step={500}
                  value={dailyDelayCostInput}
                  onChange={(e) => setDailyDelayCostInput(e.target.value)}
                  placeholder={
                    report?.daily_delay_cost_usd !== null &&
                    report?.daily_delay_cost_usd !== undefined
                      ? String(report.daily_delay_cost_usd)
                      : "e.g. 25000 (blank = none)"
                  }
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 font-mono text-xs text-white focus:border-amber-400 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[11px] font-medium text-slate-400">
                  What-If Delivery Delta (Days)
                </label>
                <div className="mt-1 flex items-center gap-2">
                  <input
                    type="number"
                    min={-180}
                    max={365}
                    value={whatIfDelayDays}
                    onChange={(e) => setWhatIfDelayDays(Number(e.target.value) || 0)}
                    className="w-24 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 font-mono text-xs text-white focus:border-amber-400 focus:outline-none"
                  />
                  <input
                    type="range"
                    min={-30}
                    max={90}
                    value={Math.max(-30, Math.min(90, whatIfDelayDays))}
                    onChange={(e) => setWhatIfDelayDays(Number(e.target.value))}
                    className="flex-1 accent-amber-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-medium text-slate-400">
                  Simulate For Vendor
                </label>
                <select
                  value={whatIfVendorId}
                  onChange={(e) => setWhatIfVendorId(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-amber-400 focus:outline-none"
                >
                  <option value="">All Vendors</option>
                  {(report?.vendor_simulations ?? []).map((v) => (
                    <option key={v.vendor_id} value={v.vendor_id}>
                      {v.vendor_name} ({v.vendor_id})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] text-slate-400">
                Applies +{whatIfDelayDays} calendar day(s) to site equipment delivery and
                recomputes downstream tasks via NetworkX CPM.
              </span>
              <button
                type="button"
                onClick={() =>
                  onSimulateWhatIf({
                    scheduleDocumentId: selectedDocId || undefined,
                    dailyDelayCostUsd: parsedDailyCost,
                    whatIfDelayDays,
                    whatIfVendorId: whatIfVendorId || undefined,
                  })
                }
                disabled={analyzing || scheduleDocs.length === 0}
                className="rounded-lg border border-amber-500/40 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-amber-300 transition hover:bg-slate-700 disabled:opacity-50"
              >
                {analyzing ? "Simulating..." : "Run What-If Simulation"}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Empty state if schedule analysis has not run yet */}
      {!report && (
        <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/40 p-8 text-center text-xs text-slate-400">
          {scheduleDocs.length === 0
            ? "Upload a project schedule (.xlsx, .csv, or .json) or click Load Sample Project Schedule above, then run Schedule Risk Analysis."
            : `Detected ${scheduleDocs.length} project schedule file(s). Click Run Schedule Risk Analysis above to compute the Critical Path and simulate vendor deliveries.`}
        </div>
      )}

      {/* Structural Validation Error Banner */}
      {report && !report.graph_valid && (
        <div className="rounded-xl border border-rose-500/50 bg-rose-950/30 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-rose-200">
                Schedule Validation Blocked — Structural Graph Errors Detected
              </h3>
              <p className="mt-1 text-xs text-rose-300/90">
                Schedule simulations were blocked because {report.schedule_filename} contains
                dependency or duration errors that make CPM invalid.
              </p>
            </div>
            <span className="rounded-full bg-rose-500/20 px-3 py-1 font-mono text-xs font-semibold text-rose-200">
              {report.validation_issues.length} Issue(s)
            </span>
          </div>

          <div className="mt-4 space-y-2.5">
            {report.validation_issues.map((issue) => (
              <div
                key={issue.issue_id}
                className="rounded-lg border border-rose-500/30 bg-slate-950/80 p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-amber-300">
                    {issue.issue_type}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${severityPillClass(
                      issue.severity
                    )}`}
                  >
                    {issue.severity}
                  </span>
                </div>
                <p className="mt-1 text-slate-200">{issue.message}</p>
                {issue.affected_task_ids.length > 0 && (
                  <p className="mt-1 font-mono text-[11px] text-slate-400">
                    Affected Tasks: {issue.affected_task_ids.join(", ")}
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Valid CPM Summary KPIs + Vendor Delivery Comparison */}
      {report && report.graph_valid && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Schedule Baseline</div>
              <div className="mt-1 text-lg font-bold text-white">
                {report.baseline_project_duration_days} d
              </div>
              <div className="mt-0.5 truncate text-[11px] text-slate-500">
                {report.schedule_filename} ({report.source_format.toUpperCase()})
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Target Completion</div>
              <div className="mt-1 text-lg font-bold text-amber-300">
                {report.target_completion_day !== null &&
                report.target_completion_day !== undefined
                  ? `Day ${report.target_completion_day}`
                  : "Not specified"}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">
                Baseline margin:{" "}
                {report.baseline_schedule_margin_days !== null &&
                report.baseline_schedule_margin_days !== undefined
                  ? `${report.baseline_schedule_margin_days} d`
                  : "N/A"}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Critical Activities</div>
              <div className="mt-1 text-lg font-bold text-white">
                {report.baseline_critical_path_ids.length} / {report.baseline_tasks.length}
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">
                {report.dependencies.length} dependency edges
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">What-If / Cost Input</div>
              <div className="mt-1 font-mono text-base font-bold text-slate-100">
                {report.what_if_delay_days_applied >= 0
                  ? `+${report.what_if_delay_days_applied}d`
                  : `${report.what_if_delay_days_applied}d`}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                {report.daily_delay_cost_usd !== null &&
                report.daily_delay_cost_usd !== undefined
                  ? `${formatUsd(report.daily_delay_cost_usd)} / day`
                  : "Daily delay cost not provided"}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
              <div className="text-xs text-slate-400">Schedule Confidence</div>
              <div className="mt-1 text-lg font-bold text-emerald-300">
                {Math.round(report.overall_confidence.score * 100)}%
              </div>
              <div className="mt-0.5 text-[11px] text-slate-500">
                {report.human_review_alerts.length} review alert(s)
              </div>
            </div>
          </div>

          {/* Vendor Delivery Comparison Matrix */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-white">
                  Vendor Delivery Commitments &amp; Project Completion Impact
                </h3>
                <p className="mt-1 text-xs text-slate-400">
                  Compares each vendor&apos;s quoted commitment against baseline branch float.
                  Select a vendor to visualize their simulated DAG, downstream slip, and
                  mitigations.
                </p>
              </div>
              <span className="font-mono text-[11px] text-slate-400">
                Run {report.run_id}
              </span>
            </div>

            {report.vendor_simulations.length === 0 ? (
              <div className="mt-4 rounded-lg border border-dashed border-slate-700 p-4 text-xs text-slate-400">
                No vendor quotations found for project {projectId}. Baseline CPM is computed;
                upload vendor quotations to simulate vendor delivery scenarios.
              </div>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[980px] border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-400 uppercase">
                      <th className="py-2.5 pr-3">Vendor</th>
                      <th className="px-3 py-2.5">Quoted Commitment</th>
                      <th className="px-3 py-2.5">Predicted Site Arrival</th>
                      <th className="px-3 py-2.5">Completion (Orig -&gt; Rev)</th>
                      <th className="px-3 py-2.5">Branch Float &amp; Margin</th>
                      <th className="px-3 py-2.5">Est. Financial Exposure</th>
                      <th className="px-3 py-2.5">Risk &amp; Evidence</th>
                      <th className="py-2.5 pl-3 text-right">Scenario View</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80">
                    {report.vendor_simulations.map((sim) => {
                      const isSelected = activeSim?.vendor_id === sim.vendor_id && graphScope !== "BASELINE";
                      return (
                        <tr
                          key={sim.vendor_id}
                          className={`hover:bg-slate-800/30 ${
                            isSelected ? "bg-amber-500/5" : ""
                          }`}
                        >
                          <td className="py-3 pr-3 align-top">
                            <div className="font-semibold text-white">{sim.vendor_name}</div>
                            <div className="font-mono text-[11px] text-slate-400">
                              {sim.vendor_id}
                            </div>
                            <div className="mt-1 text-[10px] text-slate-500">
                              {sim.commitment.quotation_filename}
                            </div>
                          </td>

                          <td className="px-3 py-3 align-top">
                            {sim.commitment.delivery_status === "MISSING" ? (
                              <span className="rounded bg-rose-500/15 px-2 py-0.5 font-semibold text-rose-300">
                                MISSING COMMITMENT
                              </span>
                            ) : (
                              <>
                                <div className="font-mono font-semibold text-slate-100">
                                  {sim.commitment.quoted_delivery_days} d
                                  {sim.commitment.quoted_delivery_weeks !== null &&
                                  sim.commitment.quoted_delivery_weeks !== undefined
                                    ? ` (${sim.commitment.quoted_delivery_weeks} wks)`
                                    : ""}
                                </div>
                                <div className="text-[11px] text-slate-400">
                                  {sim.commitment.incoterms || "Incoterms N/A"} •{" "}
                                  {sim.commitment.delivery_status}
                                </div>
                              </>
                            )}
                          </td>

                          <td className="px-3 py-3 align-top font-mono">
                            {sim.commitment.predicted_site_arrival_days !== null &&
                            sim.commitment.predicted_site_arrival_days !== undefined ? (
                              <>
                                <div className="font-semibold text-white">
                                  Day {sim.commitment.predicted_site_arrival_days}
                                </div>
                                <div className="text-[10px] text-slate-400">
                                  {sim.commitment.predicted_is_estimated
                                    ? "ESTIMATED (EXW transit)"
                                    : "Direct DDP arrival"}
                                </div>
                              </>
                            ) : (
                              <span className="text-slate-500">—</span>
                            )}
                          </td>

                          <td className="px-3 py-3 align-top font-mono">
                            {sim.revised_project_duration_days !== null &&
                            sim.revised_project_duration_days !== undefined ? (
                              <>
                                <div className="text-white">
                                  {sim.baseline_project_duration_days}d -&gt;{" "}
                                  <span
                                    className={
                                      (sim.project_delay_vs_baseline_days ?? 0) > 0
                                        ? "font-bold text-rose-300"
                                        : "font-bold text-emerald-300"
                                    }
                                  >
                                    {sim.revised_project_duration_days}d
                                  </span>
                                </div>
                                <div className="text-[11px] text-slate-400">
                                  vs Baseline:{" "}
                                  {(sim.project_delay_vs_baseline_days ?? 0) >= 0
                                    ? `+${sim.project_delay_vs_baseline_days}`
                                    : sim.project_delay_vs_baseline_days}
                                  d
                                  {sim.project_delay_vs_target_days !== null &&
                                  sim.project_delay_vs_target_days !== undefined
                                    ? ` | vs Target: ${
                                        sim.project_delay_vs_target_days >= 0
                                          ? `+${sim.project_delay_vs_target_days}`
                                          : sim.project_delay_vs_target_days
                                      }d`
                                    : ""}
                                </div>
                                {sim.critical_path_shifted && (
                                  <div className="mt-1 text-[10px] font-semibold text-amber-300">
                                    CRITICAL PATH SHIFTED
                                  </div>
                                )}
                              </>
                            ) : (
                              <span className="text-rose-300">UNSIMULATED</span>
                            )}
                          </td>

                          <td className="px-3 py-3 align-top font-mono">
                            <div className="text-slate-200">
                              Branch Float:{" "}
                              {sim.available_branch_float_days !== null &&
                              sim.available_branch_float_days !== undefined
                                ? `${sim.available_branch_float_days}d`
                                : "—"}
                            </div>
                            <div className="text-[11px] text-slate-400">
                              Absorbed:{" "}
                              {sim.delay_absorbed_by_float_days !== null &&
                              sim.delay_absorbed_by_float_days !== undefined
                                ? `${sim.delay_absorbed_by_float_days}d`
                                : "—"}
                            </div>
                            <div
                              className={`text-[11px] ${
                                sim.has_negative_float
                                  ? "font-semibold text-rose-300"
                                  : "text-emerald-300"
                              }`}
                            >
                              Margin:{" "}
                              {sim.revised_schedule_margin_days !== null &&
                              sim.revised_schedule_margin_days !== undefined
                                ? `${sim.revised_schedule_margin_days}d`
                                : "—"}
                            </div>
                          </td>

                          <td className="px-3 py-3 align-top">
                            <div className="font-mono font-semibold text-amber-300">
                              {formatUsd(sim.estimated_financial_exposure_vs_target_usd)}
                            </div>
                            <div className="mt-0.5 max-w-[180px] text-[10px] text-slate-400">
                              {sim.financial_exposure_note}
                            </div>
                          </td>

                          <td className="px-3 py-3 align-top">
                            <span
                              className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${severityPillClass(
                                sim.risk_level
                              )}`}
                            >
                              {sim.risk_level}
                            </span>
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {sim.commitment.citations.map((cit) => (
                                <button
                                  key={cit.citation_id}
                                  type="button"
                                  onClick={() => onSelectCitation(cit)}
                                  className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-300 hover:bg-amber-500/20"
                                >
                                  p.{cit.page_number}
                                </button>
                              ))}
                            </div>
                          </td>

                          <td className="py-3 pl-3 text-right align-top">
                            <button
                              type="button"
                              onClick={() => setGraphScope(sim.vendor_id)}
                              className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                                isSelected
                                  ? "bg-amber-500 text-slate-950"
                                  : "border border-slate-700 bg-slate-800 text-slate-200 hover:bg-slate-700"
                              }`}
                            >
                              {isSelected ? "Active" : "Inspect"}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* Interactive DAG Selector + Visualization */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-900/60 px-4 py-2.5 text-xs">
              <span className="font-semibold text-slate-200">
                Network Graph Scenario Overlay:
              </span>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => setGraphScope("BASELINE")}
                  className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                    graphScope === "BASELINE"
                      ? "bg-amber-500 text-slate-950"
                      : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                  }`}
                >
                  Baseline Schedule ({report.baseline_project_duration_days}d)
                </button>
                {report.vendor_simulations.map((s) => (
                  <button
                    key={s.vendor_id}
                    type="button"
                    onClick={() => setGraphScope(s.vendor_id)}
                    className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                      graphScope === s.vendor_id
                        ? "bg-amber-500 text-slate-950"
                        : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                    }`}
                  >
                    {s.vendor_name} (
                    {s.revised_project_duration_days !== null &&
                    s.revised_project_duration_days !== undefined
                      ? `${s.revised_project_duration_days}d`
                      : s.simulation_status}
                    )
                  </button>
                ))}
              </div>
            </div>

            <ScheduleDependencyGraph
              tasks={graphTasks}
              dependencies={report.dependencies}
              criticalPathIds={graphCriticalPath}
              targetCompletionDay={report.target_completion_day}
              projectDurationDays={
                graphScope === "BASELINE"
                  ? report.baseline_project_duration_days
                  : activeSim?.revised_project_duration_days ??
                    report.baseline_project_duration_days
              }
              highlightedTaskId={activeSim?.target_delivery_task_id}
              affectedTaskIds={graphAffectedIds}
              title={
                graphScope === "BASELINE" || !activeSim
                  ? "Baseline Master Schedule Network & Critical Path"
                  : `Simulated Schedule Network — ${activeSim.vendor_name} (${activeSim.vendor_id})`
              }
            />
          </div>

          {/* Affected Downstream Activities + Mitigation Options for Selected Vendor */}
          {activeSim && (
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
                <h3 className="text-base font-semibold text-white">
                  Affected Downstream Activities — {activeSim.vendor_name} (
                  {activeSim.affected_downstream_activities.length})
                </h3>
                <p className="mt-1 text-xs text-slate-400">
                  Downstream activities whose earliest start or completion shifts relative to
                  the baseline CPM graph.
                </p>

                {activeSim.affected_downstream_activities.length === 0 ? (
                  <div className="mt-4 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-200">
                    {activeSim.simulation_status === "MISSING_DELIVERY_COMMITMENT"
                      ? "Cannot calculate downstream activity slip because delivery commitment is MISSING."
                      : "No downstream activities delayed relative to baseline schedule (absorbed within float or on-time)."}
                  </div>
                ) : (
                  <div className="mt-4 max-h-80 overflow-y-auto">
                    <table className="w-full border-collapse text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-800 text-slate-400">
                          <th className="py-2 pr-2">Task</th>
                          <th className="px-2 py-2">Baseline ES..EF</th>
                          <th className="px-2 py-2">Revised ES..EF</th>
                          <th className="py-2 pl-2 text-right">Finish Slip</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {activeSim.affected_downstream_activities.map((a) => (
                          <tr key={a.task_id}>
                            <td className="py-2 pr-2">
                              <div className="font-mono font-semibold text-white">
                                {a.task_id}
                              </div>
                              <div className="text-[11px] text-slate-400">{a.name}</div>
                            </td>
                            <td className="px-2 py-2 font-mono text-slate-300">
                              D{a.baseline_early_start_day}..D{a.baseline_early_finish_day}
                            </td>
                            <td className="px-2 py-2 font-mono text-amber-300">
                              D{a.revised_early_start_day}..D{a.revised_early_finish_day}
                            </td>
                            <td className="py-2 pl-2 text-right">
                              <span className="font-mono font-semibold text-rose-300">
                                +{a.finish_slip_days}d
                              </span>
                              {a.became_critical && (
                                <div className="text-[10px] font-semibold text-amber-400">
                                  BECAME CRITICAL
                                </div>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
                <h3 className="text-base font-semibold text-white">
                  Evidence-Backed Schedule Mitigation Options (
                  {activeSim.mitigation_options.length})
                </h3>
                <p className="mt-1 text-xs text-slate-400">
                  Recovery options grounded strictly in uploaded quotation clauses and
                  schedule dependencies.
                </p>

                <div className="mt-4 space-y-3">
                  {activeSim.mitigation_options.length === 0 ? (
                    <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-4 text-xs text-slate-400">
                      No schedule mitigation action required for this delivery scenario.
                    </div>
                  ) : (
                    activeSim.mitigation_options.map((m) => (
                      <div
                        key={m.mitigation_id}
                        className="rounded-lg border border-amber-500/25 bg-slate-950/70 p-3.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-white">{m.title}</span>
                          {m.potential_days_recoverable !== null &&
                            m.potential_days_recoverable !== undefined && (
                              <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-300">
                                Up to {m.potential_days_recoverable}d recoverable
                              </span>
                            )}
                        </div>
                        <p className="mt-1 text-slate-300">{m.description}</p>
                        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                          <span>Basis: {m.evidence_basis}</span>
                          {m.citations.length > 0 && (
                            <div className="flex flex-wrap gap-1">
                              {m.citations.map((cit) => (
                                <button
                                  key={cit.citation_id}
                                  type="button"
                                  onClick={() => onSelectCitation(cit)}
                                  className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300 hover:bg-amber-500/20"
                                >
                                  {cit.document_name} p.{cit.page_number}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          )}

          {/* Assumptions & Schedule Human Review Alerts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
              <h3 className="text-base font-semibold text-white">
                Schedule Modeling Assumptions ({report.assumptions.length})
              </h3>
              <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs text-slate-300">
                {report.assumptions.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
              <h3 className="text-base font-semibold text-white">
                Schedule Risk Human Review Alerts ({report.human_review_alerts.length})
              </h3>
              <div className="mt-3 space-y-2.5">
                {report.human_review_alerts.length === 0 ? (
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-200">
                    All vendor delivery schedules meet baseline milestones with confirmed
                    commitments.
                  </div>
                ) : (
                  report.human_review_alerts.map((alert) => (
                    <div
                      key={alert.alert_id}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 p-3.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-amber-300">
                          {alert.vendor_name} ({alert.vendor_id})
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${severityPillClass(
                            alert.severity
                          )}`}
                        >
                          {alert.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-200">{alert.reason}</p>
                      <p className="mt-1 text-[11px] text-slate-400">
                        Action: {alert.recommended_action}
                      </p>
                      {alert.citations.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {alert.citations.map((cit) => (
                            <button
                              key={cit.citation_id}
                              type="button"
                              onClick={() => onSelectCitation(cit)}
                              className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300 hover:bg-amber-500/20"
                            >
                              {cit.document_name} p.{cit.page_number}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
