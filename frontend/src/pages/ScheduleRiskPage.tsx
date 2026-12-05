import { type FormEvent, useState } from "react";
import { resolveChronoState } from "../lib/agents";
import type { DocumentRecord, ScheduleRiskReport } from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { AgentHeaderStrip } from "../components/mascots/AgentMascots";
import { ScheduleDependencyGraph } from "../components/ScheduleDependencyGraph";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { AlertBanner, EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper } from "../components/ui/FormControls";
import { PlayIcon, ScheduleIcon } from "../components/ui/Icons";
import { StatusBadge, toneForSeverity } from "../components/ui/StatusBadge";

interface ScheduleRiskPageProps {
  projectId: string;
  scheduleDocs: DocumentRecord[];
  quotationCount: number;
  report: ScheduleRiskReport | null;
  analyzing: boolean;
  loadingSampleSchedule: boolean;
  uploadingSchedule: boolean;
  dailyDelayCostInput: string;
  onDailyDelayCostChange: (val: string) => void;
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
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
  publicDemoRestricted?: boolean;
}

function usdFmt(val: number | null | undefined): string {
  if (val === null || val === undefined) return "Not provided (UNKNOWN)";
  return `$${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function ScheduleRiskPage({
  projectId,
  scheduleDocs,
  quotationCount,
  report,
  analyzing,
  loadingSampleSchedule,
  uploadingSchedule,
  dailyDelayCostInput,
  onDailyDelayCostChange,
  onUploadScheduleFile,
  onLoadSampleSchedule,
  onRunAnalysis,
  onSimulateWhatIf,
  onInspectEvidence,
  publicDemoRestricted = false,
}: ScheduleRiskPageProps) {
  const [localFile, setLocalFile] = useState<File | null>(null);
  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [whatIfDelayDays, setWhatIfDelayDays] = useState<number>(
    report?.what_if_delay_days_applied ?? 0
  );
  const [whatIfVendorId, setWhatIfVendorId] = useState<string>("");
  const [graphScope, setGraphScope] = useState<string>("BASELINE");

  const parsedDailyCost =
    dailyDelayCostInput.trim() === ""
      ? null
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

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    if (!localFile) return;
    await onUploadScheduleFile(localFile);
    setLocalFile(null);
  }

  const chronoState = resolveChronoState(report, analyzing);

  return (
    <div className="space-y-5">
      <AgentHeaderStrip
        agent="chrono"
        state={chronoState}
        runId={report?.run_id}
        detail={
          report
            ? `${report.schedule_filename} • ${report.baseline_tasks.length} tasks analyzed via NetworkX CPM`
            : `${scheduleDocs.length} schedule(s) ready • NetworkX critical-path & delivery simulation engine`
        }
        actions={
          <Button
            variant="primary"
            size="sm"
            loading={analyzing}
            disabled={scheduleDocs.length === 0}
            icon={<PlayIcon className="h-3.5 w-3.5" />}
            onClick={() =>
              onRunAnalysis({
                scheduleDocumentId: selectedDocId || undefined,
                dailyDelayCostUsd: parsedDailyCost,
                whatIfDelayDays: 0,
              })
            }
          >
            Run Schedule Risk Analysis
          </Button>
        }
      />

      {/* Schedule Ingestion + What-If Simulator */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <CardHeader
            eyebrow="Schedule Baseline"
            title="Upload or Select Project Schedule"
            subtitle={`${scheduleDocs.length} schedule(s) in package ${projectId} • ${quotationCount} linked quotation(s)`}
          />

          <form onSubmit={handleUpload} className="mt-4 space-y-3 text-xs">
            {scheduleDocs.length > 0 && (
              <div>
                <label className="mb-1 block text-[11px] font-bold text-[var(--ag-ink-muted)]">
                  Target Schedule File
                </label>
                <select
                  value={selectedDocId || scheduleDocs[0]?.document_id || ""}
                  onChange={(e) => setSelectedDocId(e.target.value)}
                  className="ag-input w-full px-3 py-1.5 text-xs font-semibold"
                >
                  {scheduleDocs.map((d) => (
                    <option key={d.document_id} value={d.document_id}>
                      {d.sanitized_filename} (v{d.document_version ?? 1})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2">
              <input
                type="file"
                accept=".xlsx,.csv,.json"
                onChange={(e) => setLocalFile(e.target.files?.[0] ?? null)}
                className="block flex-1 text-xs font-medium text-[var(--ag-ink-muted)] file:mr-2.5 file:cursor-pointer file:rounded-lg file:border-2 file:border-[var(--ag-border)] file:bg-[#FFCC00] file:px-2.5 file:py-1 file:text-xs file:font-bold file:text-[#202020]"
              />
              <Button
                type="submit"
                variant="secondary"
                size="xs"
                loading={uploadingSchedule}
                disabled={publicDemoRestricted || !localFile}
              >
                {publicDemoRestricted ? "Restricted (Demo)" : "Upload"}
              </Button>
            </div>
          </form>

          <div className="mt-4 flex flex-wrap gap-2 border-t-2 border-[var(--ag-border)] pt-3">
            <Button
              variant="secondary"
              size="xs"
              loading={loadingSampleSchedule}
              onClick={onLoadSampleSchedule}
            >
              Load Sample Schedule (.xlsx)
            </Button>
            <Button
              variant="primary"
              size="xs"
              loading={analyzing}
              disabled={scheduleDocs.length === 0}
              icon={<PlayIcon className="h-3 w-3" />}
              onClick={() =>
                onRunAnalysis({
                  scheduleDocumentId: selectedDocId || undefined,
                  dailyDelayCostUsd: parsedDailyCost,
                  whatIfDelayDays: 0,
                })
              }
            >
              Run Schedule Risk Analysis
            </Button>
          </div>
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader
            eyebrow="Interactive Scenario Modeling"
            title="What-If Delivery Delta & Financial Exposure Simulator"
            subtitle="Separates equipment arrival delta, float absorption, baseline project slip, and contractual target overrun."
          />

          <div className="mt-4 grid gap-3 sm:grid-cols-3 text-xs">
            <div>
              <label className="mb-1 block text-[11px] font-bold text-[var(--ag-ink-muted)]">
                Daily Delay Cost (USD/d, Opt.)
              </label>
              <input
                type="number"
                min={0}
                step={1000}
                value={dailyDelayCostInput}
                onChange={(e) => onDailyDelayCostChange(e.target.value)}
                placeholder="Blank = UNKNOWN"
                className="ag-input w-full px-2.5 py-1.5 font-mono font-bold"
              />
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-bold text-[var(--ag-ink-muted)]">
                What-If Delivery Shift (Days)
              </label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={-180}
                  max={365}
                  value={whatIfDelayDays}
                  onChange={(e) => setWhatIfDelayDays(Number(e.target.value) || 0)}
                  className="ag-input w-20 px-2 py-1.5 font-mono font-bold"
                />
                <input
                  type="range"
                  min={-30}
                  max={90}
                  value={Math.max(-30, Math.min(90, whatIfDelayDays))}
                  onChange={(e) => setWhatIfDelayDays(Number(e.target.value))}
                  className="flex-1 accent-[#F97316]"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-bold text-[var(--ag-ink-muted)]">
                Target Vendor
              </label>
              <select
                value={whatIfVendorId}
                onChange={(e) => setWhatIfVendorId(e.target.value)}
                className="ag-input w-full px-2.5 py-1.5 font-semibold"
              >
                <option value="">All Vendors</option>
                {(report?.vendor_simulations ?? []).map((s) => (
                  <option key={s.vendor_id} value={s.vendor_id}>
                    {s.vendor_name} ({s.vendor_id})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t-2 border-[var(--ag-border)] pt-3 text-xs">
            <span className="text-[11px] font-medium text-[var(--ag-ink-muted)]">
              Scenario estimates require user-provided daily delay rates and never invent $0
              exposure when costs are unknown.
            </span>
            <Button
              variant="primary"
              size="xs"
              loading={analyzing}
              disabled={scheduleDocs.length === 0}
              onClick={() =>
                onSimulateWhatIf({
                  scheduleDocumentId: selectedDocId || undefined,
                  dailyDelayCostUsd: parsedDailyCost,
                  whatIfDelayDays,
                  whatIfVendorId: whatIfVendorId || undefined,
                })
              }
            >
              Simulate What-If ({whatIfDelayDays >= 0 ? `+${whatIfDelayDays}` : whatIfDelayDays}d)
            </Button>
          </div>
        </Card>
      </div>

      {!report && (
        <EmptyState
          icon={<ScheduleIcon className="h-5 w-5" />}
          title="Schedule Risk Intelligence not run yet"
          description="Upload an .xlsx, .csv, or .json project schedule (or load the built-in Master Switchgear Schedule), then run Schedule Risk Analysis."
          action={
            scheduleDocs.length > 0 ? (
              <Button
                variant="primary"
                size="sm"
                loading={analyzing}
                onClick={() =>
                  onRunAnalysis({
                    scheduleDocumentId: selectedDocId || undefined,
                    dailyDelayCostUsd: parsedDailyCost,
                    whatIfDelayDays: 0,
                  })
                }
              >
                Run Schedule Risk Analysis
              </Button>
            ) : (
              <Button
                variant="secondary"
                size="sm"
                loading={loadingSampleSchedule}
                onClick={onLoadSampleSchedule}
              >
                Load Sample Schedule
              </Button>
            )
          }
        />
      )}

      {report && !report.graph_valid && (
        <AlertBanner
          tone="rose"
          title={`Schedule Graph Validation Failed (${report.validation_issues.length} structural issue(s))`}
          description={
            <ul className="mt-1 list-disc space-y-1 pl-4">
              {report.validation_issues.map((iss) => (
                <li key={iss.issue_id}>
                  <span className="font-mono font-bold">{iss.issue_type}:</span>{" "}
                  {iss.message}{" "}
                  {iss.affected_task_ids.length > 0 &&
                    `[${iss.affected_task_ids.join(", ")}]`}
                </li>
              ))}
            </ul>
          }
        />
      )}

      {report && report.graph_valid && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <StatTile
              label="Baseline Completion"
              value={`Day ${report.baseline_project_duration_days}`}
              hint={`${report.schedule_filename} (${report.source_format.toUpperCase()})`}
            />
            <StatTile
              label="Contractual Target"
              value={
                report.target_completion_day !== null &&
                report.target_completion_day !== undefined
                  ? `Day ${report.target_completion_day}`
                  : "Not Set"
              }
              hint={`Baseline float margin: ${report.baseline_schedule_margin_days ?? 0}d`}
            />
            <StatTile
              label="Critical Path Tasks"
              value={`${report.baseline_critical_path_ids.length} / ${report.baseline_tasks.length}`}
              hint={`${report.dependencies.length} DAG edges`}
            />
            <StatTile
              label="What-If Delta Applied"
              value={
                report.what_if_delay_days_applied >= 0
                  ? `+${report.what_if_delay_days_applied}d`
                  : `${report.what_if_delay_days_applied}d`
              }
              tone={report.what_if_delay_days_applied > 0 ? "amber" : "default"}
              hint={
                report.daily_delay_cost_usd !== null &&
                report.daily_delay_cost_usd !== undefined
                  ? `$${report.daily_delay_cost_usd.toLocaleString()}/day`
                  : "Daily delay cost unknown"
              }
            />
            <StatTile
              label="Schedule Review Alerts"
              value={report.human_review_alerts.length}
              tone={report.human_review_alerts.length > 0 ? "amber" : "emerald"}
              hint="Missing / EXW / negative float checks"
            />
          </div>

          {/* Vendor Delivery Comparison */}
          <Card>
            <CardHeader
              eyebrow="Float vs. Completion Impact"
              title="Vendor Delivery Commitments & Project Completion Forecast"
              subtitle="Clearly separates equipment arrival delta from baseline project slip and contractual target overrun."
            />

            <DataTableWrapper className="mt-4">
              <table className="w-full min-w-[980px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                    <th className="px-3 py-2.5">Vendor</th>
                    <th className="px-3 py-2.5">Quoted &amp; Arrival</th>
                    <th className="px-3 py-2.5">Branch Float / Absorbed</th>
                    <th className="px-3 py-2.5">Baseline vs Revised Finish</th>
                    <th className="px-3 py-2.5">Target Overrun &amp; Margin</th>
                    <th className="px-3 py-2.5">Est. Financial Exposure</th>
                    <th className="px-3 py-2.5">Risk &amp; Evidence</th>
                    <th className="px-3 py-2.5 text-right">DAG</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--ag-border-soft)]">
                  {report.vendor_simulations.map((sim) => {
                    const isOverlay =
                      graphScope === sim.vendor_id && activeSim?.vendor_id === sim.vendor_id;
                    return (
                      <tr
                        key={sim.vendor_id}
                        className={`transition-colors hover:bg-[var(--ag-surface-muted)]/60 ${
                          isOverlay ? "bg-[var(--ag-yellow-tint)]" : ""
                        }`}
                      >
                        <td className="px-3 py-3 align-top">
                          <div className="font-display font-bold text-[var(--ag-ink)]">
                            {sim.vendor_name}
                          </div>
                          <div className="font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                            {sim.vendor_id}
                          </div>
                        </td>

                        <td className="px-3 py-3 align-top font-mono">
                          {sim.commitment.delivery_status === "MISSING" ? (
                            <StatusBadge tone="rose" label="MISSING COMMITMENT" />
                          ) : (
                            <>
                              <div className="font-bold text-[var(--ag-ink)]">
                                Arrival Day {sim.commitment.predicted_site_arrival_days}
                              </div>
                              <div className="text-[11px] text-[var(--ag-ink-muted)]">
                                Quoted: {sim.commitment.quoted_delivery_days}d (
                                {sim.commitment.incoterms || "N/A"})
                              </div>
                            </>
                          )}
                        </td>

                        <td className="px-3 py-3 align-top font-mono">
                          <div className="font-semibold text-[var(--ag-ink)]">
                            Float: {sim.available_branch_float_days ?? "—"}d
                          </div>
                          <div className="text-[11px] font-bold text-[var(--ag-emerald-text)]">
                            Absorbed: {sim.delay_absorbed_by_float_days ?? "—"}d
                          </div>
                        </td>

                        <td className="px-3 py-3 align-top font-mono">
                          {sim.revised_project_duration_days !== null &&
                          sim.revised_project_duration_days !== undefined ? (
                            <>
                              <div className="font-bold text-[var(--ag-ink)]">
                                D{sim.baseline_project_duration_days} -&gt; D
                                {sim.revised_project_duration_days}
                              </div>
                              <div className="text-[11px] text-[var(--ag-ink-muted)]">
                                Baseline Slip: +{sim.project_delay_vs_baseline_days ?? 0}d
                              </div>
                              {sim.critical_path_shifted && (
                                <span className="mt-1 inline-block rounded border border-[var(--ag-border)] bg-[#FFCC00] px-1.5 py-0.2 text-[10px] font-bold text-[#202020]">
                                  CRITICAL PATH SHIFTED
                                </span>
                              )}
                            </>
                          ) : (
                            <span className="font-bold text-[var(--ag-rose-text)]">
                              UNSIMULATED
                            </span>
                          )}
                        </td>

                        <td className="px-3 py-3 align-top font-mono">
                          <div
                            className={
                              (sim.project_delay_vs_target_days ?? 0) > 0
                                ? "font-bold text-[var(--ag-rose-text)]"
                                : "font-bold text-[var(--ag-emerald-text)]"
                            }
                          >
                            Overrun: +{sim.project_delay_vs_target_days ?? "—"}d
                          </div>
                          <div className="text-[11px] text-[var(--ag-ink-muted)]">
                            Margin:{" "}
                            {sim.revised_schedule_margin_days !== null &&
                            sim.revised_schedule_margin_days !== undefined
                              ? `${sim.revised_schedule_margin_days}d`
                              : "—"}
                          </div>
                        </td>

                        <td className="px-3 py-3 align-top">
                          <div className="font-mono font-bold text-[var(--ag-amber-text)]">
                            {usdFmt(sim.estimated_financial_exposure_vs_target_usd)}
                          </div>
                          <div className="mt-0.5 max-w-[180px] text-[10px] text-[var(--ag-ink-muted)]">
                            {sim.financial_exposure_note}
                          </div>
                        </td>

                        <td className="px-3 py-3 align-top">
                          <StatusBadge
                            tone={toneForSeverity(sim.risk_level)}
                            label={sim.risk_level}
                          />
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {sim.commitment.citations.map((cit) => (
                              <button
                                key={cit.citation_id}
                                type="button"
                                onClick={() =>
                                  onInspectEvidence({
                                    citation: cit,
                                    extractedValue:
                                      sim.commitment.predicted_site_arrival_days !== null
                                        ? `Day ${sim.commitment.predicted_site_arrival_days}`
                                        : "MISSING",
                                    requirementContext: `${sim.vendor_name} Delivery Commitment`,
                                  })
                                }
                                className="ag-btn cursor-pointer rounded-md bg-[#FFCC00] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#202020]"
                              >
                                p.{cit.page_number}
                              </button>
                            ))}
                          </div>
                        </td>

                        <td className="px-3 py-3 text-right align-top">
                          <Button
                            variant={isOverlay ? "primary" : "secondary"}
                            size="xs"
                            onClick={() => setGraphScope(sim.vendor_id)}
                          >
                            {isOverlay ? "Viewing" : "Inspect"}
                          </Button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </DataTableWrapper>
          </Card>

          {/* Scenario Overlay Switcher + Zoom/Pan DAG */}
          <div className="space-y-3">
            <div className="ag-card flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 text-xs">
              <span className="font-bold text-[var(--ag-ink)]">Graph Scenario Overlay:</span>
              <div className="flex flex-wrap gap-1.5">
                <Button
                  variant={graphScope === "BASELINE" ? "primary" : "secondary"}
                  size="xs"
                  onClick={() => setGraphScope("BASELINE")}
                >
                  Baseline ({report.baseline_project_duration_days}d)
                </Button>
                {report.vendor_simulations.map((s) => (
                  <Button
                    key={s.vendor_id}
                    variant={graphScope === s.vendor_id ? "primary" : "secondary"}
                    size="xs"
                    onClick={() => setGraphScope(s.vendor_id)}
                  >
                    {s.vendor_name} (
                    {s.revised_project_duration_days !== null &&
                    s.revised_project_duration_days !== undefined
                      ? `${s.revised_project_duration_days}d`
                      : s.simulation_status}
                    )
                  </Button>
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
                  ? "Baseline Master Project Dependency Network"
                  : `Simulated Schedule Network — ${activeSim.vendor_name}`
              }
            />
          </div>

          {activeSim && (
            <div className="grid gap-5 lg:grid-cols-2">
              <Card>
                <CardHeader
                  eyebrow="Ripple Effect"
                  title={`Downstream Affected Activities — ${activeSim.vendor_name} (${activeSim.affected_downstream_activities.length})`}
                  subtitle="Subsequent activities whose earliest start or completion shifts."
                />
                {activeSim.affected_downstream_activities.length === 0 ? (
                  <div className="mt-4 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-emerald-bg)] p-4 text-xs font-semibold text-[var(--ag-emerald-text)]">
                    No downstream activities delayed relative to baseline (absorbed within
                    available float or missing commitment).
                  </div>
                ) : (
                  <DataTableWrapper className="mt-4">
                    <table className="w-full border-collapse text-left text-xs">
                      <thead>
                        <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] font-bold text-[var(--ag-ink)]">
                          <th className="px-3 py-2">Activity</th>
                          <th className="px-3 py-2">Baseline</th>
                          <th className="px-3 py-2">Revised</th>
                          <th className="px-3 py-2 text-right">Slip</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--ag-border-soft)]">
                        {activeSim.affected_downstream_activities.map((a) => (
                          <tr key={a.task_id}>
                            <td className="px-3 py-2">
                              <span className="font-mono font-bold text-[var(--ag-ink)]">
                                {a.task_id}
                              </span>{" "}
                              <span className="text-[var(--ag-ink-muted)]">{a.name}</span>
                            </td>
                            <td className="px-3 py-2 font-mono text-[var(--ag-ink-muted)]">
                              D{a.baseline_early_start_day}..D{a.baseline_early_finish_day}
                            </td>
                            <td className="px-3 py-2 font-mono font-bold text-[var(--ag-amber-text)]">
                              D{a.revised_early_start_day}..D{a.revised_early_finish_day}
                            </td>
                            <td className="px-3 py-2 text-right font-mono font-bold text-[var(--ag-rose-text)]">
                              +{a.finish_slip_days}d
                              {a.became_critical && (
                                <div className="text-[10px] text-[#F97316]">BECAME CRITICAL</div>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </DataTableWrapper>
                )}
              </Card>

              <Card>
                <CardHeader
                  eyebrow="Recovery Options"
                  title={`Evidence-Backed Mitigations (${activeSim.mitigation_options.length})`}
                  subtitle="Recovery recommendations grounded in schedule dependencies and quotation clauses."
                />
                <div className="mt-4 space-y-2.5">
                  {activeSim.mitigation_options.length === 0 ? (
                    <div className="ag-card-subtle p-4 text-xs font-medium text-[var(--ag-ink-muted)]">
                      No mitigation actions triggered for this vendor delivery scenario.
                    </div>
                  ) : (
                    activeSim.mitigation_options.map((m) => (
                      <div
                        key={m.mitigation_id}
                        className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-[var(--ag-ink)]">{m.title}</span>
                          {m.potential_days_recoverable !== null &&
                            m.potential_days_recoverable !== undefined && (
                              <StatusBadge
                                tone="emerald"
                                label={`Up to ${m.potential_days_recoverable}d recoverable`}
                              />
                            )}
                        </div>
                        <p className="mt-1 text-[var(--ag-ink-muted)]">{m.description}</p>
                        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--ag-ink-subtle)]">
                          <span>Basis: {m.evidence_basis}</span>
                          <div className="flex flex-wrap gap-1">
                            {m.citations.map((cit) => (
                              <button
                                key={cit.citation_id}
                                type="button"
                                onClick={() =>
                                  onInspectEvidence({
                                    citation: cit,
                                    requirementContext: m.title,
                                  })
                                }
                                className="ag-btn cursor-pointer rounded-md bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold text-[#202020]"
                              >
                                {cit.document_name} p.{cit.page_number}
                              </button>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
}
