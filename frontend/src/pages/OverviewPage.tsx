import type { AppRouteKey } from "../lib/router";
import type {
  BidIntelligenceReport,
  DocumentRecord,
  ProcurementDecisionReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
  WorkflowExecutionReport,
} from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState, WorkspaceSkeleton } from "../components/ui/FeedbackStates";
import {
  BidIcon,
  ComplianceIcon,
  DecisionIcon,
  DocumentsIcon,
  PlayIcon,
  ScheduleIcon,
} from "../components/ui/Icons";
import {
  ConfidenceMeter,
  StatusBadge,
  toneForEpistemic,
} from "../components/ui/StatusBadge";

interface OverviewPageProps {
  projectId: string;
  loading: boolean;
  runningWorkflow: boolean;
  loadingSample: boolean;
  documents: DocumentRecord[];
  bidReport: BidIntelligenceReport | null;
  techReport: TechnicalComplianceReport | null;
  scheduleReport: ScheduleRiskReport | null;
  decisionReport: ProcurementDecisionReport | null;
  workflowReport: WorkflowExecutionReport | null;
  onNavigate: (route: AppRouteKey) => void;
  onLoadSamplePackage: () => Promise<void>;
  onRunCompleteAnalysis: () => Promise<void>;
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
}

function moneyShort(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "UNKNOWN";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function OverviewPage({
  projectId,
  loading,
  runningWorkflow,
  loadingSample,
  documents,
  bidReport,
  techReport,
  scheduleReport,
  decisionReport,
  workflowReport,
  onNavigate,
  onLoadSamplePackage,
  onRunCompleteAnalysis,
  onInspectEvidence,
}: OverviewPageProps) {
  if (loading && documents.length === 0) {
    return <WorkspaceSkeleton />;
  }

  const activeDocs = documents.filter((d) => d.is_active_version !== false);
  const vendorIdsSet = new Set<string>();
  activeDocs.forEach((d) => {
    if (d.vendor_id) vendorIdsSet.add(d.vendor_id);
  });
  decisionReport?.vendor_evaluations.forEach((v) => vendorIdsSet.add(v.vendor_id));
  bidReport?.vendors.forEach((v) => vendorIdsSet.add(v.vendor_id));

  const eligibleVendors = decisionReport
    ? decisionReport.vendor_evaluations.filter((v) => v.eligible)
    : techReport?.eligible_vendor_ids ?? [];

  const recommendedEval = decisionReport?.vendor_evaluations.find(
    (v) => v.vendor_id === decisionReport.recommended_vendor_id
  );

  const lowestExposureVendor =
    decisionReport?.vendor_evaluations.find(
      (v) => v.cost_breakdown.total_estimated_procurement_exposure_usd !== null &&
        v.cost_breakdown.total_estimated_procurement_exposure_usd !== undefined
    ) ?? null;

  const scheduleForecast =
    scheduleReport?.graph_valid && scheduleReport.vendor_simulations.length > 0
      ? (() => {
          const sims = scheduleReport.vendor_simulations.filter(
            (s) => s.revised_project_duration_days !== null
          );
          if (!sims.length) return `${scheduleReport.baseline_project_duration_days}d baseline`;
          const minD = Math.min(...sims.map((s) => s.revised_project_duration_days!));
          const maxD = Math.max(...sims.map((s) => s.revised_project_duration_days!));
          return minD === maxD ? `Day ${minD}` : `Day ${minD}–${maxD}`;
        })()
      : scheduleReport?.baseline_project_duration_days
      ? `Day ${scheduleReport.baseline_project_duration_days} (Base)`
      : "Pending";

  const openAlerts =
    decisionReport?.human_review_queue.filter((q) => q.review_status === "OPEN").length ??
    ((bidReport?.human_review_alerts.length ?? 0) +
      (techReport?.human_review_alerts.length ?? 0) +
      (scheduleReport?.human_review_alerts.length ?? 0));

  const overallConf =
    decisionReport?.overall_confidence.score ??
    techReport?.overall_confidence.score ??
    bidReport?.overall_confidence.score ??
    scheduleReport?.overall_confidence.score ??
    null;

  // Chart series: use Decision Engine evaluations first, else Bid evaluations
  const chartRows =
    decisionReport && decisionReport.vendor_evaluations.length > 0
      ? decisionReport.vendor_evaluations.map((v) => {
          const cb = v.cost_breakdown;
          const base = cb.confirmed_base_cost ?? 0;
          const adj = cb.estimated_commercial_adjustments ?? 0;
          const delay = cb.schedule_exposure_vs_target_usd ?? 0;
          return {
            vendorId: v.vendor_id,
            vendorName: v.vendor_name,
            currency: v.currency,
            base,
            adj,
            delay,
            totalShown: base + adj + delay,
            hasUnknownCost: cb.has_unquantified_risks || cb.normalized_landed_cost === null,
            badgeLabel: v.decision_status,
            badgeTone: toneForEpistemic(v.decision_status),
          };
        })
      : (bidReport?.vendors ?? []).map((v) => ({
          vendorId: v.vendor_id,
          vendorName: v.vendor_name,
          currency: v.currency,
          base: v.confirmed_base_cost ?? 0,
          adj: v.estimated_adjustments_total,
          delay: 0,
          totalShown: (v.confirmed_base_cost ?? 0) + v.estimated_adjustments_total,
          hasUnknownCost: v.has_unquantified_unknown_costs || v.confirmed_base_cost === null,
          badgeLabel: v.cost_completeness_status,
          badgeTone: toneForEpistemic(v.cost_completeness_status),
        }));

  const maxChartVal = Math.max(1, ...chartRows.map((r) => r.totalShown));

  return (
    <div className="space-y-5">
      {/* Package Readiness Bar */}
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
                Active Package
              </span>
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs font-medium text-white">
                {projectId}
              </span>
              {decisionReport && (
                <StatusBadge
                  dot
                  tone={
                    decisionReport.package_integrity_status === "VALID"
                      ? "emerald"
                      : decisionReport.any_agent_stale
                      ? "amber"
                      : "rose"
                  }
                  label={decisionReport.package_integrity_status.replace(/_/g, " ")}
                />
              )}
              {workflowReport && (
                <StatusBadge
                  tone={
                    workflowReport.status === "COMPLETED"
                      ? "emerald"
                      : workflowReport.status === "PARTIAL_FAILURE" ||
                        workflowReport.status === "FAILED"
                      ? "rose"
                      : "amber"
                  }
                  label={
                    workflowReport.status === "COMPLETED_WITH_BLOCKERS"
                      ? "COMPLETED WITH BLOCKERS (Approval Pending)"
                      : workflowReport.status
                  }
                />
              )}
            </div>
            <p className="text-xs text-slate-400">
              Evidence-backed evaluation across RFQ commercial baselines, unit-normalized
              technical specifications, and NetworkX critical-path schedules.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              loading={loadingSample}
              onClick={onLoadSamplePackage}
            >
              Load Sample Switchgear Data
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={runningWorkflow}
              icon={<PlayIcon className="h-3.5 w-3.5" />}
              onClick={onRunCompleteAnalysis}
              disabled={activeDocs.length === 0}
            >
              Run Complete Procurement Analysis
            </Button>
          </div>
        </div>
      </Card>

      {activeDocs.length === 0 ? (
        <EmptyState
          icon={<DocumentsIcon className="h-5 w-5" />}
          title={`No procurement artifacts in package ${projectId}`}
          description="Upload an RFQ baseline, vendor quotations, technical submittals, and a project schedule (or load the built-in Data Center Switchgear sample dataset) to launch analysis."
          action={
            <>
              <Button variant="primary" size="sm" loading={loadingSample} onClick={onLoadSamplePackage}>
                Load Sample Switchgear Dataset
              </Button>
              <Button variant="secondary" size="sm" onClick={() => onNavigate("documents")}>
                Go to Document Upload
              </Button>
            </>
          }
        />
      ) : (
        <>
          {/* Executive KPI Strip */}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile
              label="Active Documents"
              value={activeDocs.length}
              hint={`${documents.length} total stored revision(s)`}
              onClick={() => onNavigate("documents")}
            />
            <StatTile
              label="Evaluated Vendors"
              value={vendorIdsSet.size}
              hint="Auto-linked across bids & submittals"
            />
            <StatTile
              label="Technical Eligibility"
              value={
                techReport
                  ? `${eligibleVendors.length} / ${techReport.vendors.length} Eligible`
                  : "Pending"
              }
              tone={
                techReport
                  ? eligibleVendors.length > 0
                    ? "emerald"
                    : "rose"
                  : "default"
              }
              hint={
                techReport
                  ? `${techReport.blocked_vendor_ids.length} blocked by mandatory gate`
                  : "Run Technical Compliance"
              }
              onClick={() => onNavigate("technical")}
            />
            {(() => {
              const targetEval = recommendedEval ?? lowestExposureVendor;
              const isPartial = Boolean(
                targetEval &&
                  (targetEval.cost_breakdown.has_unquantified_risks ||
                    targetEval.cost_breakdown.exposure_completeness_status ===
                      "PARTIAL_UNKNOWN_COSTS" ||
                    targetEval.cost_breakdown.exposure_completeness_status === "MISSING")
              );
              return (
                <StatTile
                  label={
                    isPartial
                      ? "Lowest Partial Exposure (Incomplete)"
                      : "Lowest Total Exposure"
                  }
                  value={
                    recommendedEval
                      ? moneyShort(
                          recommendedEval.cost_breakdown
                            .total_estimated_procurement_exposure_usd,
                          recommendedEval.currency
                        )
                      : lowestExposureVendor
                      ? moneyShort(
                          lowestExposureVendor.cost_breakdown
                            .total_estimated_procurement_exposure_usd,
                          lowestExposureVendor.currency
                        )
                      : bidReport
                      ? "Unquantified"
                      : "Pending"
                  }
                  tone={
                    isPartial
                      ? "amber"
                      : recommendedEval
                      ? "emerald"
                      : "amber"
                  }
                  hint={
                    isPartial && targetEval
                      ? `${targetEval.vendor_name} • Partial (${targetEval.cost_breakdown.unknown_commercial_cost_count} unknown item(s))`
                      : recommendedEval
                      ? `${recommendedEval.vendor_name} (Rank #1)`
                      : decisionReport
                      ? "See Decision Intelligence"
                      : "Run Workflow to compute"
                  }
                  onClick={() => onNavigate("decision")}
                />
              );
            })()}
            <StatTile
              label="Project Completion Forecast"
              value={scheduleForecast}
              hint={
                scheduleReport?.target_completion_day
                  ? `Contractual Target: Day ${scheduleReport.target_completion_day}`
                  : "CPM dependency forecast"
              }
              onClick={() => onNavigate("schedule")}
            />
            <StatTile
              label="Open Review Alerts"
              value={openAlerts}
              tone={openAlerts > 0 ? "amber" : "emerald"}
              hint="Clarifications & mandatory blocks"
              onClick={() => onNavigate("review")}
            />
            <StatTile
              label="Evidence Confidence"
              value={overallConf !== null ? `${Math.round(overallConf * 100)}%` : "—"}
              tone={
                overallConf !== null && overallConf >= 0.8
                  ? "emerald"
                  : overallConf !== null
                  ? "amber"
                  : "default"
              }
              hint="Evidence completeness (not accuracy)"
            />
            <StatTile
              label="Decision Recommendation"
              value={
                decisionReport?.recommended_vendor_id
                  ? decisionReport.recommended_vendor_name ||
                    decisionReport.recommended_vendor_id
                  : decisionReport
                  ? "No Auto-Award"
                  : "Not Run"
              }
              tone={decisionReport?.recommended_vendor_id ? "emerald" : "amber"}
              hint={
                decisionReport
                  ? decisionReport.recommendation_status.replace(/_/g, " ")
                  : "Run Complete Analysis"
              }
              onClick={() => onNavigate("decision")}
            />
          </div>

          {/* Specialist Agent Execution Status Row */}
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {[
              {
                key: "bid" as AppRouteKey,
                title: "Bid Intelligence",
                icon: <BidIcon className="h-4 w-4 text-amber-400" />,
                status: bidReport?.agent_result.status ?? "not_run",
                runId: bidReport?.run_id,
                summary:
                  bidReport?.agent_result.summary ??
                  "Extract BOQ pricing, normalized landed cost, and hidden exclusions.",
              },
              {
                key: "technical" as AppRouteKey,
                title: "Technical Compliance",
                icon: <ComplianceIcon className="h-4 w-4 text-amber-400" />,
                status: techReport?.agent_result.status ?? "not_run",
                runId: techReport?.run_id,
                summary:
                  techReport?.agent_result.summary ??
                  "Unit-normalized spec comparison and non-overridable mandatory checks.",
              },
              {
                key: "schedule" as AppRouteKey,
                title: "Schedule Risk",
                icon: <ScheduleIcon className="h-4 w-4 text-amber-400" />,
                status: scheduleReport?.agent_result.status ?? "not_run",
                runId: scheduleReport?.run_id,
                summary:
                  scheduleReport?.agent_result.summary ??
                  "NetworkX CPM float absorption, critical path shifts, and overrun exposure.",
              },
              {
                key: "decision" as AppRouteKey,
                title: "Decision Engine",
                icon: <DecisionIcon className="h-4 w-4 text-amber-400" />,
                status: decisionReport?.agent_result.status ?? "not_run",
                runId: decisionReport?.run_id,
                summary:
                  decisionReport?.recommendation_summary ??
                  "Synthesizes all specialist runs into ranked procurement decisions.",
              },
            ].map((agent) => (
              <Card key={agent.key} className="flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {agent.icon}
                      <span className="text-xs font-semibold text-white">
                        {agent.title}
                      </span>
                    </div>
                    <StatusBadge
                      dot
                      tone={
                        agent.status === "completed"
                          ? "emerald"
                          : agent.status === "blocked"
                          ? "rose"
                          : agent.status === "insufficient_evidence"
                          ? "amber"
                          : "slate"
                      }
                      label={agent.status.replace(/_/g, " ")}
                    />
                  </div>
                  <p className="mt-2 line-clamp-2 text-[11px] leading-relaxed text-slate-400">
                    {agent.summary}
                  </p>
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-800/70 pt-2.5 text-[11px]">
                  <span className="font-mono text-slate-500">
                    {agent.runId ?? "No run yet"}
                  </span>
                  <button
                    type="button"
                    onClick={() => onNavigate(agent.key)}
                    className="font-medium text-amber-300 hover:text-amber-200"
                  >
                    Open -&gt;
                  </button>
                </div>
              </Card>
            ))}
          </div>

          {/* Recommended Vendor Summary + Vendor Comparison Chart */}
          <div className="grid gap-5 lg:grid-cols-12">
            <Card className="lg:col-span-5">
              <CardHeader
                eyebrow="Decision Summary"
                title={
                  recommendedEval
                    ? `${recommendedEval.vendor_name} (${recommendedEval.vendor_id})`
                    : decisionReport
                    ? "No Automatic Vendor Recommended"
                    : "Awaiting Complete Workflow"
                }
                subtitle={
                  recommendedEval
                    ? "Recommendation candidate subject to final human purchasing sign-off."
                    : decisionReport?.recommendation_summary ||
                      "Execute Run Complete Analysis to evaluate commercial, technical, and schedule risk together."
                }
                actions={
                  <Button
                    variant="secondary"
                    size="xs"
                    onClick={() => onNavigate("decision")}
                  >
                    Full Decision View
                  </Button>
                }
              />

              {recommendedEval ? (
                <div className="mt-4 space-y-3">
                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
                      <div className="text-[11px] text-slate-400">Normalized Landed</div>
                      <div className="mt-0.5 font-mono font-semibold text-white tabular-nums">
                        {moneyShort(
                          recommendedEval.cost_breakdown.normalized_landed_cost,
                          recommendedEval.currency
                        )}
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
                      <div className="text-[11px] text-slate-400">
                        {recommendedEval.cost_breakdown.has_unquantified_risks
                          ? "Partial Est. Exposure (Incomplete)"
                          : "Total Est. Exposure"}
                      </div>
                      <div
                        className={`mt-0.5 font-mono font-semibold tabular-nums ${
                          recommendedEval.cost_breakdown.has_unquantified_risks ||
                          recommendedEval.cost_breakdown.exposure_completeness_status ===
                            "PARTIAL_UNKNOWN_COSTS"
                            ? "text-amber-300"
                            : "text-emerald-300"
                        }`}
                      >
                        {moneyShort(
                          recommendedEval.cost_breakdown
                            .total_estimated_procurement_exposure_usd,
                          recommendedEval.currency
                        )}
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
                      <div className="text-[11px] text-slate-400">Mandatory Specs</div>
                      <div className="mt-0.5 font-mono font-semibold text-emerald-300">
                        {recommendedEval.mandatory_passed} Passed / 0 Failed
                      </div>
                    </div>
                    <div className="rounded-lg border border-slate-800 bg-[#090d16] p-3">
                      <div className="text-[11px] text-slate-400">Schedule Margin</div>
                      <div className="mt-0.5 font-mono font-semibold text-slate-100">
                        {recommendedEval.schedule_margin_days ?? 0}d vs target
                      </div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-[#090d16] px-3 py-2">
                    <ConfidenceMeter score={recommendedEval.confidence.score} />
                    <div className="flex flex-wrap gap-1.5">
                      {recommendedEval.citations.slice(0, 2).map((cit) => (
                        <button
                          key={cit.citation_id}
                          type="button"
                          onClick={() =>
                            onInspectEvidence({
                              citation: cit,
                              requirementContext: "Recommendation Evidence",
                            })
                          }
                          className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] text-amber-300 hover:bg-amber-500/20"
                        >
                          {cit.document_name} p.{cit.page_number}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="mt-4 space-y-2 text-xs text-slate-400">
                  {decisionReport?.vendor_evaluations
                    .filter((v) => v.rejection_reasons.length > 0)
                    .slice(0, 3)
                    .map((v) => (
                      <div
                        key={v.vendor_id}
                        className="rounded-lg border border-slate-800 bg-[#090d16] p-2.5"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-medium text-white">{v.vendor_name}</span>
                          <StatusBadge
                            tone={toneForEpistemic(v.decision_status)}
                            label={v.decision_status}
                          />
                        </div>
                        <p className="mt-1 text-[11px] text-slate-400">
                          {v.rejection_reasons[0]}
                        </p>
                      </div>
                    ))}
                </div>
              )}
            </Card>

            <Card className="lg:col-span-7">
              <CardHeader
                eyebrow="Cross-Vendor Visualization"
                title="Vendor Normalized Cost & Estimated Exposure"
                subtitle="Stacked breakdown from actual Bid Intelligence & Decision Engine outputs. Missing costs remain flagged as UNKNOWN."
              />

              {chartRows.length === 0 ? (
                <div className="mt-4 rounded-lg border border-dashed border-slate-800 p-6 text-center text-xs text-slate-400">
                  Run Bid Intelligence or Complete Analysis to visualize vendor cost breakdown.
                </div>
              ) : (
                <div className="mt-4 space-y-3.5">
                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
                    <span className="flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-xs bg-emerald-500" /> Confirmed Base
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-xs bg-amber-500" /> Est. Commercial Adj.
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-2.5 w-2.5 rounded-xs bg-rose-500" /> Target Overrun Exposure
                    </span>
                  </div>

                  {chartRows.map((row) => {
                    const baseW = (row.base / maxChartVal) * 100;
                    const adjW = (row.adj / maxChartVal) * 100;
                    const delW = (row.delay / maxChartVal) * 100;
                    return (
                      <div
                        key={row.vendorId}
                        className="rounded-lg border border-slate-800/80 bg-[#090d16] p-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-white">{row.vendorName}</span>
                            <span className="font-mono text-[11px] text-slate-500">
                              {row.vendorId}
                            </span>
                            <StatusBadge tone={row.badgeTone} label={row.badgeLabel} />
                          </div>
                          <div className="font-mono text-xs font-semibold text-slate-100 tabular-nums">
                            {row.hasUnknownCost
                              ? `${moneyShort(row.totalShown, row.currency)} + UNKNOWN`
                              : moneyShort(row.totalShown, row.currency)}
                          </div>
                        </div>

                        <div className="mt-2 flex h-3 w-full overflow-hidden rounded-full bg-slate-900">
                          {baseW > 0 && (
                            <div className="bg-emerald-500" style={{ width: `${baseW}%` }} />
                          )}
                          {adjW > 0 && (
                            <div className="bg-amber-500" style={{ width: `${adjW}%` }} />
                          )}
                          {delW > 0 && (
                            <div className="bg-rose-500" style={{ width: `${delW}%` }} />
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </div>

          {/* Advanced Package Diagnostics behind expandable panel */}
          {decisionReport && (
            <details className="rounded-xl border border-slate-800/80 bg-[#0d1422] p-4 text-xs">
              <summary className="cursor-pointer font-medium text-slate-300 hover:text-white">
                Advanced Package Integrity, Modeling Assumptions &amp; Agent Checksums
              </summary>
              <div className="mt-3 grid gap-4 border-t border-slate-800 pt-3 md:grid-cols-2">
                <div>
                  <div className="text-[11px] font-semibold text-amber-400 uppercase">
                    Package Fingerprint &amp; Confidence Notice
                  </div>
                  <p className="mt-1 font-mono text-[11px] text-slate-300">
                    Fingerprint: {decisionReport.package_fingerprint}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    {decisionReport.confidence_epistemic_disclaimer}
                  </p>
                </div>
                <div>
                  <div className="text-[11px] font-semibold text-amber-400 uppercase">
                    Modeling Assumptions ({decisionReport.assumptions.length})
                  </div>
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] text-slate-400">
                    {decisionReport.assumptions.map((a, idx) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </details>
          )}
        </>
      )}
    </div>
  );
}
