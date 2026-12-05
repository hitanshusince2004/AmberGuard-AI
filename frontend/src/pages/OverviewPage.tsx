import { useState } from "react";
import type { AppRouteKey } from "../lib/router";
import {
  resolveAtlasState,
  resolveBoltState,
  resolveChronoState,
  STATE_LABELS,
} from "../lib/agents";
import {
  formatExposureCompleteness,
  formatRecommendationStatus,
  formatReviewStatus,
  formatVendorDecision,
  formatWorkflowStatus,
} from "../lib/statusLabels";
import type {
  BidIntelligenceReport,
  DocumentRecord,
  ProcurementDecisionReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
  WorkflowExecutionReport,
} from "../types/procurement";
import { AgentExplorer } from "../components/AgentExplorer";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import {
  MascotIllustration,
  visualStateBadgeTone,
} from "../components/mascots/AgentMascots";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState, WorkspaceSkeleton } from "../components/ui/FeedbackStates";
import { DecisionIcon, DocumentsIcon, PlayIcon } from "../components/ui/Icons";
import { Tooltip } from "../components/ui/Overlays";
import {
  ConfidenceMeter,
  StatusBadge,
  toneForEpistemic,
  toneForSeverity,
} from "../components/ui/StatusBadge";

interface OverviewPageProps {
  projectId: string;
  loading: boolean;
  runningWorkflow: boolean;
  loadingSample: boolean;
  analyzingBid?: boolean;
  analyzingTech?: boolean;
  analyzingSchedule?: boolean;
  documents: DocumentRecord[];
  bidReport: BidIntelligenceReport | null;
  techReport: TechnicalComplianceReport | null;
  scheduleReport: ScheduleRiskReport | null;
  decisionReport: ProcurementDecisionReport | null;
  workflowReport: WorkflowExecutionReport | null;
  onNavigate: (route: AppRouteKey) => void;
  onLoadSamplePackage: () => Promise<void>;
  onRunCompleteAnalysis: () => Promise<void>;
  onRunBidAnalysis?: () => Promise<void>;
  onRunTechnicalAnalysis?: () => Promise<void>;
  onRunScheduleAnalysis?: () => Promise<void>;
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
  analyzingBid = false,
  analyzingTech = false,
  analyzingSchedule = false,
  documents,
  bidReport,
  techReport,
  scheduleReport,
  decisionReport,
  workflowReport,
  onNavigate,
  onLoadSamplePackage,
  onRunCompleteAnalysis,
  onRunBidAnalysis,
  onRunTechnicalAnalysis,
  onRunScheduleAnalysis,
  onInspectEvidence,
}: OverviewPageProps) {
  const [hoveredVendorId, setHoveredVendorId] = useState<string | null>(null);
  const [hoveredScheduleVendorId, setHoveredScheduleVendorId] = useState<string | null>(
    null
  );

  if (loading && documents.length === 0) {
    return <WorkspaceSkeleton />;
  }

  const activeDocs = documents.filter((d) => d.is_active_version !== false);
  const rfqsCount = activeDocs.filter((d) => d.document_type === "RFQ").length;
  const quotesCount = activeDocs.filter((d) => d.document_type === "VENDOR_QUOTATION").length;
  const submittalsCount = activeDocs.filter((d) => d.document_type === "TECHNICAL_SUBMITTAL").length;
  const schedulesCount = activeDocs.filter((d) => d.document_type === "PROJECT_SCHEDULE").length;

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
      (v) =>
        v.cost_breakdown.total_estimated_procurement_exposure_usd !== null &&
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

  const boltState = resolveBoltState(bidReport, analyzingBid || runningWorkflow);
  const atlasState = resolveAtlasState(techReport, analyzingTech || runningWorkflow);
  const chronoState = resolveChronoState(scheduleReport, analyzingSchedule || runningWorkflow);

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

  const scheduleRows = (scheduleReport?.vendor_simulations ?? []).map((s) => ({
    vendorId: s.vendor_id,
    vendorName: s.vendor_name,
    arrivalDay: s.commitment.predicted_site_arrival_days,
    revisedFinishDay: s.revised_project_duration_days,
    targetDay: scheduleReport?.target_completion_day ?? null,
    overrunDays: s.project_delay_vs_target_days ?? 0,
    riskLevel: s.risk_level,
  }));
  const maxScheduleDay = Math.max(
    1,
    scheduleReport?.target_completion_day ?? 0,
    scheduleReport?.baseline_project_duration_days ?? 0,
    ...scheduleRows.map((r) => r.revisedFinishDay ?? 0)
  );

  const reviewAlertsPreview = decisionReport
    ? decisionReport.human_review_queue.filter(
        (q) => q.review_status === "OPEN" || q.review_status === "BLOCKED_MANDATORY"
      )
    : [];

  return (
    <div className="space-y-5">
      {/* Compact Welcome Hero Banner with Original AI Mascots */}
      <section className="ag-card overflow-hidden bg-[var(--ag-surface)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex min-w-0 flex-1 items-center gap-4">
            {/* Prominent Overlapping AI Crew Medallion */}
            <div className="hidden items-center -space-x-2 rounded-2xl border-2 border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] px-3.5 py-2 shadow-[var(--ag-shadow-sm)] sm:flex">
              <MascotIllustration agent="bolt" state={boltState} size="md" />
              <MascotIllustration agent="atlas" state={atlasState} size="md" />
              <MascotIllustration agent="chrono" state={chronoState} size="md" />
            </div>

            <div className="min-w-0 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-md border-2 border-[var(--ag-border)] bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#202020]">
                  Active Package
                </span>
                <span className="rounded-md border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-2 py-0.5 font-mono text-xs font-bold text-[var(--ag-ink)]">
                  {projectId}
                </span>
                {decisionReport && (
                  <Tooltip
                    content={`Backend integrity status: ${decisionReport.package_integrity_status}`}
                  >
                    <StatusBadge
                      dot
                      tone={
                        decisionReport.package_integrity_status === "VALID"
                          ? "emerald"
                          : decisionReport.any_agent_stale
                          ? "amber"
                          : "rose"
                      }
                      label={
                        decisionReport.package_integrity_status === "VALID"
                          ? "Inputs Up-to-Date"
                          : decisionReport.any_agent_stale
                          ? "Stale Documents — Re-Run Needed"
                          : decisionReport.package_integrity_status.replace(/_/g, " ")
                      }
                    />
                  </Tooltip>
                )}
                {workflowReport &&
                  (() => {
                    const wfLabel = formatWorkflowStatus(workflowReport.status);
                    return (
                      <Tooltip content={`Backend workflow status: ${wfLabel.code}`}>
                        <StatusBadge
                          tone={
                            workflowReport.status === "COMPLETED"
                              ? "emerald"
                              : workflowReport.status === "PARTIAL_FAILURE" ||
                                workflowReport.status === "FAILED"
                              ? "rose"
                              : "amber"
                          }
                          label={wfLabel.label}
                        />
                      </Tooltip>
                    );
                  })()}
              </div>

              <h2 className="font-display text-lg font-bold tracking-tight text-[var(--ag-ink)]">
                Evidence-Backed Procurement Crew: Bolt, Atlas &amp; Chrono
              </h2>
              <p className="max-w-2xl text-xs font-medium text-[var(--ag-ink-muted)]">
                Auditing commercial BOQs, normalized engineering specs, and NetworkX critical-path schedules with verified source bounding boxes.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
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
      </section>

      {activeDocs.length === 0 ? (
        <>
          <EmptyState
            icon={<DocumentsIcon className="h-5 w-5" />}
            title={`No procurement artifacts in package ${projectId}`}
            description="Upload an RFQ baseline, vendor quotations, technical submittals, and a project schedule (or load the built-in Data Center Switchgear sample dataset) to launch analysis."
            action={
              <>
                <Button
                  variant="primary"
                  size="sm"
                  loading={loadingSample}
                  onClick={onLoadSamplePackage}
                >
                  Load Sample Switchgear Dataset
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => onNavigate("documents")}
                >
                  Go to Document Upload
                </Button>
              </>
            }
          />
          <AgentExplorer
            bidReport={bidReport}
            techReport={techReport}
            scheduleReport={scheduleReport}
            runningWorkflow={runningWorkflow}
            analyzingBid={analyzingBid}
            analyzingTech={analyzingTech}
            analyzingSchedule={analyzingSchedule}
            hasDocs={false}
            onNavigate={onNavigate}
          />
        </>
      ) : (
        <>
          {/* Bento KPI Grid (Immediately Visible Above Fold) */}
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
              label="Award Candidate"
              value={
                decisionReport?.recommended_vendor_id
                  ? decisionReport.recommended_vendor_name ||
                    decisionReport.recommended_vendor_id
                  : decisionReport
                  ? "No Eligible Candidate"
                  : "Not Run"
              }
              tone={decisionReport?.recommended_vendor_id ? "emerald" : "amber"}
              hint={
                decisionReport
                  ? formatRecommendationStatus(decisionReport.recommendation_status).label
                  : "Run Complete Analysis"
              }
              onClick={() => onNavigate("decision")}
            />
          </div>

          {/* Animated Specialist Pipeline */}
          <Card>
            <CardHeader
              eyebrow="Orchestrated Pipeline"
              title="Multi-Agent Verification Pipeline"
              subtitle="Live execution states driven strictly by persisted FastAPI analysis runs."
            />
            <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-4">
              {[
                {
                  key: "bid" as AppRouteKey,
                  mascot: "bolt" as const,
                  visualState: boltState,
                  accent: "#FFCC00",
                  tint: "var(--ag-yellow-tint)",
                  title: "1. Bolt • Bid Intelligence",
                  runId: bidReport?.run_id,
                  summary:
                    bidReport?.agent_result.summary ??
                    "Extract BOQ pricing, normalized landed cost, and hidden exclusions.",
                },
                {
                  key: "technical" as AppRouteKey,
                  mascot: "atlas" as const,
                  visualState: atlasState,
                  accent: "#2563A6",
                  tint: "var(--ag-blue-tint)",
                  title: "2. Atlas • Tech Compliance",
                  runId: techReport?.run_id,
                  summary:
                    techReport?.agent_result.summary ??
                    "Unit-normalized spec comparison and non-overridable mandatory checks.",
                },
                {
                  key: "schedule" as AppRouteKey,
                  mascot: "chrono" as const,
                  visualState: chronoState,
                  accent: "#F97316",
                  tint: "var(--ag-orange-tint)",
                  title: "3. Chrono • Schedule Risk",
                  runId: scheduleReport?.run_id,
                  summary:
                    scheduleReport?.agent_result.summary ??
                    "NetworkX CPM float absorption, critical path shifts, and overrun exposure.",
                },
              ].map((stage) => (
                <div
                  key={stage.key}
                  className="ag-card-interactive flex flex-col justify-between p-3.5"
                  style={{ borderTopWidth: "5px", borderTopColor: stage.accent }}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <div
                          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border-2 border-[var(--ag-border)]"
                          style={{ backgroundColor: stage.tint }}
                        >
                          <MascotIllustration
                            agent={stage.mascot}
                            state={stage.visualState}
                            size="sm"
                            className="h-9 w-9"
                          />
                        </div>
                        <div>
                          <div className="font-display text-xs font-bold text-[var(--ag-ink)]">
                            {stage.title}
                          </div>
                          <div className="font-mono text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                            {stage.runId ?? "No run yet"}
                          </div>
                        </div>
                      </div>
                      <StatusBadge
                        dot
                        tone={visualStateBadgeTone(stage.visualState)}
                        label={STATE_LABELS[stage.visualState].label}
                      />
                    </div>
                    <p className="mt-2.5 line-clamp-2 text-[11px] leading-relaxed text-[var(--ag-ink-muted)]">
                      {stage.summary}
                    </p>
                  </div>

                  <div className="mt-3 flex items-center justify-end border-t border-[var(--ag-border-soft)] pt-2">
                    <button
                      type="button"
                      onClick={() => onNavigate(stage.key)}
                      className="font-mono text-[11px] font-bold text-[#2563A6] hover:underline"
                    >
                      Open Workspace -&gt;
                    </button>
                  </div>
                </div>
              ))}

              {/* Stage 4: Unified Decision Engine */}
              <div
                className="ag-card-interactive flex flex-col justify-between p-3.5"
                style={{
                  borderTopWidth: "5px",
                  borderTopColor: decisionReport?.recommended_vendor_id
                    ? "#16A34A"
                    : "#202020",
                }}
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-emerald-bg)] text-[var(--ag-emerald-text)]">
                        <DecisionIcon className="h-5 w-5" />
                      </div>
                      <div>
                        <div className="font-display text-xs font-bold text-[var(--ag-ink)]">
                          4. Decision Engine
                        </div>
                        <div className="font-mono text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                          {decisionReport?.run_id ?? "No run yet"}
                        </div>
                      </div>
                    </div>
                    <StatusBadge
                      dot
                      tone={
                        decisionReport?.recommended_vendor_id
                          ? "emerald"
                          : decisionReport
                          ? "amber"
                          : "slate"
                      }
                      label={
                        decisionReport
                          ? decisionReport.agent_result.status.replace(/_/g, " ")
                          : "Standby"
                      }
                    />
                  </div>
                  <p className="mt-2.5 line-clamp-2 text-[11px] leading-relaxed text-[var(--ag-ink-muted)]">
                    {decisionReport?.recommendation_summary ??
                      "Synthesizes specialist outputs under mandatory technical compliance gates."}
                  </p>
                </div>

                <div className="mt-3 flex items-center justify-end border-t border-[var(--ag-border-soft)] pt-2">
                  <button
                    type="button"
                    onClick={() => onNavigate("decision")}
                    className="font-mono text-[11px] font-bold text-[#2563A6] hover:underline"
                  >
                    Open Decision -&gt;
                  </button>
                </div>
              </div>
            </div>
          </Card>

          {/* Interactive Character Explorer */}
          <AgentExplorer
            bidReport={bidReport}
            techReport={techReport}
            scheduleReport={scheduleReport}
            runningWorkflow={runningWorkflow}
            analyzingBid={analyzingBid}
            analyzingTech={analyzingTech}
            analyzingSchedule={analyzingSchedule}
            hasDocs={activeDocs.length > 0}
            hasRfqs={rfqsCount > 0}
            hasQuotations={quotesCount > 0}
            hasSubmittals={submittalsCount > 0}
            hasSchedules={schedulesCount > 0}
            onNavigate={onNavigate}
            onRunBidAnalysis={onRunBidAnalysis}
            onRunTechnicalAnalysis={onRunTechnicalAnalysis}
            onRunScheduleAnalysis={onRunScheduleAnalysis}
          />

          {/* Decision Candidate + Interactive Vendor Cost Exposure Chart */}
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
                    ? openAlerts > 0 || recommendedEval.cost_breakdown.has_unquantified_risks
                      ? "Conditional award candidate — unresolved review blockers or unquantified items require human buyer sign-off."
                      : "Recommendation candidate subject to final human purchasing sign-off."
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
                    <div className="ag-card-subtle p-3">
                      <div className="text-[11px] font-bold text-[var(--ag-ink-muted)]">
                        Normalized Landed
                      </div>
                      <div className="font-display mt-0.5 font-mono font-bold text-[var(--ag-ink)] tabular-nums">
                        {moneyShort(
                          recommendedEval.cost_breakdown.normalized_landed_cost,
                          recommendedEval.currency
                        )}
                      </div>
                    </div>
                    <div className="ag-card-subtle p-3">
                      <div className="text-[11px] font-bold text-[var(--ag-ink-muted)]">
                        {recommendedEval.cost_breakdown.has_unquantified_risks
                          ? "Partial Est. Exposure (Incomplete)"
                          : "Total Est. Exposure"}
                      </div>
                      <div
                        className={`font-display mt-0.5 font-mono font-bold tabular-nums ${
                          recommendedEval.cost_breakdown.has_unquantified_risks ||
                          recommendedEval.cost_breakdown.exposure_completeness_status ===
                            "PARTIAL_UNKNOWN_COSTS"
                            ? "text-[var(--ag-amber-text)]"
                            : "text-[var(--ag-emerald-text)]"
                        }`}
                      >
                        {moneyShort(
                          recommendedEval.cost_breakdown
                            .total_estimated_procurement_exposure_usd,
                          recommendedEval.currency
                        )}
                      </div>
                    </div>
                    <div className="ag-card-subtle p-3">
                      <div className="text-[11px] font-bold text-[var(--ag-ink-muted)]">
                        Mandatory Specs
                      </div>
                      <div className="mt-0.5 font-mono font-bold text-[var(--ag-emerald-text)]">
                        {recommendedEval.mandatory_passed} Passed / 0 Failed
                      </div>
                    </div>
                    <div className="ag-card-subtle p-3">
                      <div className="text-[11px] font-bold text-[var(--ag-ink-muted)]">
                        Schedule Margin
                      </div>
                      <div className="mt-0.5 font-mono font-bold text-[var(--ag-ink)]">
                        {recommendedEval.schedule_margin_days ?? 0}d vs target
                      </div>
                    </div>
                  </div>

                  <div className="ag-card-subtle flex flex-wrap items-center justify-between gap-2 px-3 py-2.5">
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
                          className="ag-btn cursor-pointer rounded-lg bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold text-[#202020]"
                        >
                          {cit.document_name} p.{cit.page_number}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="mt-4 space-y-2 text-xs">
                  {decisionReport?.vendor_evaluations
                    .filter((v) => v.rejection_reasons.length > 0)
                    .slice(0, 3)
                    .map((v) => (
                      <div key={v.vendor_id} className="ag-card-subtle p-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-bold text-[var(--ag-ink)]">
                            {v.vendor_name}
                          </span>
                          <StatusBadge
                            tone={toneForEpistemic(v.decision_status)}
                            label={v.decision_status}
                          />
                        </div>
                        <p className="mt-1 text-[11px] font-medium text-[var(--ag-ink-muted)]">
                          {v.rejection_reasons[0]}
                        </p>
                      </div>
                    ))}
                </div>
              )}
            </Card>

            <Card className="lg:col-span-7">
              <CardHeader
                eyebrow="Financial Exposure Breakdown"
                title="Vendor Normalized Cost & Estimated Exposure"
                subtitle="Hover any vendor bar to inspect Confirmed Base, Est. Adjustments, and Schedule Overrun components."
              />

              {chartRows.length === 0 ? (
                <div className="mt-4 rounded-xl border-2 border-dashed border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-6 text-center text-xs font-medium text-[var(--ag-ink-muted)]">
                  Run Bid Intelligence or Complete Analysis to visualize vendor cost breakdown.
                </div>
              ) : (
                <div className="mt-4 space-y-3">
                  <div className="flex flex-wrap items-center gap-4 text-[11px] font-bold text-[var(--ag-ink-muted)]">
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded border border-[var(--ag-border)] bg-[#16A34A]" />{" "}
                      Confirmed Base
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded border border-[var(--ag-border)] bg-[#FFCC00]" />{" "}
                      Est. Commercial Adj.
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="h-3 w-3 rounded border border-[var(--ag-border)] bg-[#DC2626]" />{" "}
                      Target Overrun Exposure
                    </span>
                  </div>

                  {chartRows.map((row) => {
                    const baseW = (row.base / maxChartVal) * 100;
                    const adjW = (row.adj / maxChartVal) * 100;
                    const delW = (row.delay / maxChartVal) * 100;
                    const isHovered = hoveredVendorId === row.vendorId;
                    return (
                      <div
                        key={row.vendorId}
                        onMouseEnter={() => setHoveredVendorId(row.vendorId)}
                        onMouseLeave={() => setHoveredVendorId(null)}
                        className="relative rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-3 transition-transform"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-display font-bold text-[var(--ag-ink)]">
                              {row.vendorName}
                            </span>
                            <span className="font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                              {row.vendorId}
                            </span>
                            <Tooltip content={`Backend status: ${row.badgeLabel}`}>
                              <StatusBadge
                                tone={row.badgeTone}
                                label={
                                  decisionReport
                                    ? formatVendorDecision(row.badgeLabel).label
                                    : formatExposureCompleteness(row.badgeLabel).label
                                }
                              />
                            </Tooltip>
                          </div>
                          <div className="font-mono text-xs font-bold text-[var(--ag-ink)] tabular-nums">
                            {row.hasUnknownCost
                              ? `${moneyShort(row.totalShown, row.currency)} + Conditional / Incomplete`
                              : moneyShort(row.totalShown, row.currency)}
                          </div>
                        </div>

                        <div className="mt-2 flex h-4 w-full overflow-hidden rounded-full border-2 border-[var(--ag-border)] bg-[var(--ag-surface)]">
                          {baseW > 0 && (
                            <div
                              className="h-full border-r border-[var(--ag-border)] bg-[#16A34A] transition-all duration-300"
                              style={{ width: `${baseW}%` }}
                            />
                          )}
                          {adjW > 0 && (
                            <div
                              className="h-full border-r border-[var(--ag-border)] bg-[#FFCC00] transition-all duration-300"
                              style={{ width: `${adjW}%` }}
                            />
                          )}
                          {delW > 0 && (
                            <div
                              className="h-full bg-[#DC2626] transition-all duration-300"
                              style={{ width: `${delW}%` }}
                            />
                          )}
                        </div>

                        {isHovered && (
                          <div className="ag-badge-pop mt-2 flex flex-wrap gap-3 rounded-lg border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-2.5 py-1.5 font-mono text-[11px] font-semibold">
                            <span>Base: {moneyShort(row.base, row.currency)}</span>
                            <span>Adj: +{moneyShort(row.adj, row.currency)}</span>
                            <span>Delay: +{moneyShort(row.delay, row.currency)}</span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </div>

          {/* Schedule Completion Comparison + Human Review Alerts */}
          <div className="grid gap-5 lg:grid-cols-12">
            <Card className="lg:col-span-6">
              <CardHeader
                eyebrow="Schedule Comparison"
                title="Vendor Completion vs. Contractual Target"
                subtitle="Compares NetworkX CPM revised completion day against project target."
                actions={
                  <Button
                    variant="secondary"
                    size="xs"
                    onClick={() => onNavigate("schedule")}
                  >
                    Open CPM Graph
                  </Button>
                }
              />

              {scheduleRows.length === 0 ? (
                <div className="mt-4 rounded-xl border-2 border-dashed border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-5 text-center text-xs font-medium text-[var(--ag-ink-muted)]">
                  Run Schedule Risk Analysis to compare delivery finish days across vendors.
                </div>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {scheduleRows.map((sr) => {
                    const pct =
                      sr.revisedFinishDay !== null && sr.revisedFinishDay !== undefined
                        ? Math.min(100, (sr.revisedFinishDay / maxScheduleDay) * 100)
                        : 0;
                    const targetPct =
                      sr.targetDay !== null && sr.targetDay !== undefined
                        ? Math.min(100, (sr.targetDay / maxScheduleDay) * 100)
                        : null;
                    const isSchedHover = hoveredScheduleVendorId === sr.vendorId;
                    return (
                      <div
                        key={sr.vendorId}
                        onMouseEnter={() => setHoveredScheduleVendorId(sr.vendorId)}
                        onMouseLeave={() => setHoveredScheduleVendorId(null)}
                        className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-[var(--ag-ink)]">
                            {sr.vendorName}
                          </span>
                          <div className="flex items-center gap-2 font-mono text-[11px] font-bold">
                            <span>
                              {sr.revisedFinishDay !== null && sr.revisedFinishDay !== undefined
                                ? `Day ${sr.revisedFinishDay}`
                                : "Incomplete Lead Time"}
                            </span>
                            <StatusBadge
                              tone={toneForSeverity(sr.riskLevel)}
                              label={
                                sr.overrunDays > 0
                                  ? `+${sr.overrunDays}d Overrun`
                                  : "On Target"
                              }
                            />
                          </div>
                        </div>
                        <div className="relative mt-2 h-3.5 w-full overflow-hidden rounded-full border-2 border-[var(--ag-border)] bg-[var(--ag-surface)]">
                          {targetPct !== null && (
                            <div
                              className="absolute top-0 bottom-0 z-10 border-l-2 border-dashed border-[#2563A6]"
                              style={{ left: `${targetPct}%` }}
                              title={`Contractual Target Day ${sr.targetDay}`}
                            />
                          )}
                          {pct > 0 && (
                            <div
                              className={`h-full transition-all duration-300 ${
                                sr.overrunDays > 0 ? "bg-[#F97316]" : "bg-[#2563A6]"
                              }`}
                              style={{ width: `${pct}%` }}
                            />
                          )}
                        </div>
                        {isSchedHover && (
                          <div className="ag-badge-pop mt-2 flex flex-wrap gap-3 rounded-lg border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-2.5 py-1 font-mono text-[11px] font-semibold">
                            <span>
                              Site Arrival:{" "}
                              {sr.arrivalDay !== null && sr.arrivalDay !== undefined
                                ? `Day ${sr.arrivalDay}`
                                : "Unknown"}
                            </span>
                            <span>
                              Project Finish:{" "}
                              {sr.revisedFinishDay !== null && sr.revisedFinishDay !== undefined
                                ? `Day ${sr.revisedFinishDay}`
                                : "Unverified"}
                            </span>
                            {sr.targetDay !== null && sr.targetDay !== undefined && (
                              <span>Contract Target: Day {sr.targetDay}</span>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>

            <Card className="lg:col-span-6">
              <CardHeader
                eyebrow="Governance Alerts"
                title={`Human Review & Policy Locks (${openAlerts})`}
                subtitle="Unpriced clauses, unit ambiguities, and non-overridable mandatory failures."
                actions={
                  <Button
                    variant="secondary"
                    size="xs"
                    onClick={() => onNavigate("review")}
                  >
                    Open Review Inbox
                  </Button>
                }
              />

              {reviewAlertsPreview.length === 0 ? (
                <div className="mt-4 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-emerald-bg)] p-4 text-xs font-semibold text-[var(--ag-emerald-text)]">
                  {decisionReport
                    ? "No open human review blockers remaining in this package."
                    : "Run Complete Procurement Analysis to surface human review blockers."}
                </div>
              ) : (
                <div className="mt-4 space-y-2.5">
                  {reviewAlertsPreview.slice(0, 4).map((q) => (
                    <div
                      key={q.queue_item_id}
                      className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-3 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-[var(--ag-ink)]">
                          {q.vendor_name} • {q.title}
                        </span>
                        <Tooltip content={`Backend status: ${q.review_status}`}>
                          <StatusBadge
                            tone={toneForEpistemic(q.review_status)}
                            label={formatReviewStatus(q.review_status).label}
                          />
                        </Tooltip>
                      </div>
                      <p className="mt-1 text-[11px] font-medium text-[var(--ag-ink-muted)]">
                        {q.reason}
                      </p>
                      {q.citations.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {q.citations.slice(0, 2).map((cit) => (
                            <button
                              key={cit.citation_id}
                              type="button"
                              onClick={() =>
                                onInspectEvidence({
                                  citation: cit,
                                  extractedValue: q.original_extracted_value,
                                  requirementContext: q.title,
                                })
                              }
                              className="ag-btn cursor-pointer rounded-md bg-[var(--ag-surface)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--ag-ink)]"
                            >
                              {cit.document_name} p.{cit.page_number}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          </div>

          {/* Expandable Package Integrity Diagnostics */}
          {decisionReport && (
            <details className="ag-card p-4 text-xs">
              <summary className="font-display cursor-pointer font-bold text-[var(--ag-ink)] hover:underline">
                Advanced Package Integrity, Modeling Assumptions &amp; Agent Checksums
              </summary>
              <div className="mt-3 grid gap-4 border-t-2 border-[var(--ag-border)] pt-3 md:grid-cols-2">
                <div>
                  <div className="font-mono text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                    Package Fingerprint &amp; Confidence Notice
                  </div>
                  <p className="mt-1 font-mono text-[11px] font-semibold text-[var(--ag-ink-muted)]">
                    Fingerprint: {decisionReport.package_fingerprint} • Integrity:{" "}
                    {decisionReport.package_integrity_status} • Recommendation:{" "}
                    {decisionReport.recommendation_status}
                    {workflowReport ? ` • Workflow: ${workflowReport.status}` : ""}
                  </p>
                  <p className="mt-1 text-[11px] text-[var(--ag-ink-muted)]">
                    {decisionReport.confidence_epistemic_disclaimer}
                  </p>
                </div>
                <div>
                  <div className="font-mono text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                    Modeling Assumptions ({decisionReport.assumptions.length})
                  </div>
                  <ul className="mt-1 list-disc space-y-1 pl-4 text-[11px] text-[var(--ag-ink-muted)]">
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
