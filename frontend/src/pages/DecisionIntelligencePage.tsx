import { Fragment, useState } from "react";
import type { AppRouteKey } from "../lib/router";
import {
  formatRecommendationStatus,
  formatReviewStatus,
  formatScheduleExposure,
  formatTechEligibility,
  formatVendorDecision,
} from "../lib/statusLabels";
import type { ProcurementDecisionReport } from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { AlertBanner, EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper } from "../components/ui/FormControls";
import { DecisionIcon, PlayIcon } from "../components/ui/Icons";
import { Tooltip } from "../components/ui/Overlays";
import {
  ConfidenceMeter,
  StatusBadge,
  toneForEpistemic,
} from "../components/ui/StatusBadge";

interface DecisionIntelligencePageProps {
  report: ProcurementDecisionReport | null;
  runningWorkflow: boolean;
  reEvaluating: boolean;
  dailyDelayCostInput: string;
  onDailyDelayCostChange: (val: string) => void;
  onRunCompleteAnalysis: () => Promise<void>;
  onReevaluateDecision: (dailyDelayCostUsd: number | null) => Promise<void>;
  onNavigate: (route: AppRouteKey) => void;
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
}

function moneyFmt(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "UNKNOWN";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

export function DecisionIntelligencePage({
  report,
  runningWorkflow,
  reEvaluating,
  dailyDelayCostInput,
  onDailyDelayCostChange,
  onRunCompleteAnalysis,
  onReevaluateDecision,
  onNavigate,
  onInspectEvidence,
}: DecisionIntelligencePageProps) {
  const [expandedVendorId, setExpandedVendorId] = useState<string | null>(null);

  if (!report) {
    return (
      <EmptyState
        icon={<DecisionIcon className="h-5 w-5" />}
        title="Decision Intelligence has not been generated"
        description="Execute Run Complete Procurement Analysis to synthesize Bid Intelligence, Technical Compliance, and Schedule Risk into an auditable vendor ranking and recommendation."
        action={
          <Button
            variant="primary"
            size="sm"
            loading={runningWorkflow}
            icon={<PlayIcon className="h-3.5 w-3.5" />}
            onClick={onRunCompleteAnalysis}
          >
            Run Complete Procurement Analysis
          </Button>
        }
      />
    );
  }

  const parsedCost =
    dailyDelayCostInput.trim() === ""
      ? null
      : Number.isFinite(Number(dailyDelayCostInput)) && Number(dailyDelayCostInput) >= 0
      ? Number(dailyDelayCostInput)
      : null;

  const recommendedEval = report.vendor_evaluations.find(
    (v) => v.vendor_id === report.recommended_vendor_id
  );
  const openQueueItems = report.human_review_queue.filter(
    (q) => q.review_status === "OPEN"
  );
  const mandatoryLockedCount = report.human_review_queue.filter(
    (q) => q.review_status === "BLOCKED_MANDATORY"
  ).length;
  const activeExpandedId =
    expandedVendorId ??
    report.recommended_vendor_id ??
    report.vendor_evaluations[0]?.vendor_id ??
    null;

  return (
    <div className="space-y-5">
      {(report.any_agent_stale || report.partial_failure_warnings.length > 0) && (
        <AlertBanner
          tone="rose"
          title={
            report.any_agent_stale
              ? "Stale Inputs — Automatic Award Suspended"
              : "Partial Agent Failure — Complete Evaluation Unavailable"
          }
          description={
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {report.stale_warnings.map((w, i) => (
                <li key={`sw-${i}`}>{w}</li>
              ))}
              {report.partial_failure_warnings.map((w, i) => (
                <li key={`pw-${i}`}>{w}</li>
              ))}
            </ul>
          }
          actions={
            <Button
              variant="primary"
              size="xs"
              loading={runningWorkflow}
              onClick={onRunCompleteAnalysis}
            >
              Re-Run All Agents
            </Button>
          }
        />
      )}

      {/* Recommended Candidate Hero Card */}
      <Card
        style={{
          borderTopWidth: "6px",
          borderTopColor: recommendedEval ? "#16A34A" : "#D97706",
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-md border border-[var(--ag-border)] bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold uppercase text-[#202020]">
                Flagship Decision Engine Output
              </span>
              <Tooltip content={`Backend code: ${report.recommendation_status}`}>
                <StatusBadge
                  dot
                  tone={recommendedEval ? "emerald" : "rose"}
                  label={formatRecommendationStatus(report.recommendation_status).label}
                />
              </Tooltip>
              <StatusBadge
                tone={
                  recommendedEval &&
                  (openQueueItems.length > 0 ||
                    recommendedEval.cost_breakdown.has_unquantified_risks)
                    ? "amber"
                    : "slate"
                }
                label={
                  recommendedEval &&
                  (openQueueItems.length > 0 ||
                    recommendedEval.cost_breakdown.has_unquantified_risks)
                    ? "Conditional Award Candidate — Unresolved Review Blockers Remain"
                    : "Award Candidate Only — Requires Human Buyer Approval"
                }
              />
            </div>

            <h2 className="font-display mt-2 text-xl font-bold text-[var(--ag-ink)]">
              {recommendedEval
                ? `${
                    openQueueItems.length > 0 ||
                    recommendedEval.cost_breakdown.has_unquantified_risks
                      ? "Conditional Award Candidate"
                      : "Award Candidate"
                  }: ${recommendedEval.vendor_name} (${recommendedEval.vendor_id})`
                : "No Vendor Recommended for Award"}
            </h2>
            <p className="mt-1.5 text-xs font-medium leading-relaxed text-[var(--ag-ink-muted)]">
              {report.recommendation_summary}
            </p>
          </div>

          <div className="flex flex-col items-end gap-2">
            <span className="rounded-md border border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-2 py-0.5 font-mono text-[11px] font-bold text-[var(--ag-ink)]">
              Run {report.run_id} • Pkg {report.package_fingerprint.slice(0, 10)}
            </span>
            <ConfidenceMeter
              score={report.overall_confidence.score}
              label={report.confidence_epistemic_disclaimer}
            />
          </div>
        </div>

        {recommendedEval ? (
          (() => {
            const cbRec = recommendedEval.cost_breakdown;
            const recHasUnknownComm = cbRec.unknown_commercial_cost_count > 0;
            const recIncompleteExposure =
              cbRec.has_unquantified_risks ||
              cbRec.exposure_completeness_status === "PARTIAL_UNKNOWN_COSTS" ||
              cbRec.exposure_completeness_status === "MISSING";
            const exposureTileTone = recIncompleteExposure
              ? "amber"
              : cbRec.exposure_completeness_status === "ESTIMATED"
              ? "amber"
              : "emerald";
            return (
              <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <StatTile
                  label="Eligibility Gate"
                  value={`ELIGIBLE (${recommendedEval.mandatory_passed} Passed)`}
                  tone="emerald"
                  hint="0 failed / 0 unverified mandatory"
                />
                <StatTile
                  label={
                    recHasUnknownComm
                      ? "Partial Landed Cost"
                      : "Normalized Landed Cost"
                  }
                  value={moneyFmt(
                    cbRec.normalized_landed_cost,
                    recommendedEval.currency
                  )}
                  tone={recHasUnknownComm ? "amber" : "default"}
                  hint={
                    recHasUnknownComm
                      ? `Incomplete: ${cbRec.unknown_commercial_cost_count} unknown item(s) omitted`
                      : `Confirmed ${moneyFmt(cbRec.confirmed_base_cost)}`
                  }
                />
                <StatTile
                  label="Schedule Overrun Exposure"
                  value={moneyFmt(
                    cbRec.schedule_exposure_vs_target_usd,
                    recommendedEval.currency
                  )}
                  tone={
                    cbRec.schedule_exposure_status === "UNKNOWN_DAILY_DELAY_COST" ||
                    cbRec.schedule_exposure_status === "UNKNOWN_DELIVERY_COMMITMENT"
                      ? "rose"
                      : (cbRec.target_overrun_days ?? 0) > 0
                      ? "amber"
                      : "emerald"
                  }
                  hint={`Target overrun: ${
                    cbRec.target_overrun_days ?? 0
                  }d • Baseline slip: ${cbRec.baseline_delay_days ?? 0}d`}
                />
                <StatTile
                  label={
                    recIncompleteExposure
                      ? "Partial / Conditional Exposure"
                      : "Total Estimated Exposure"
                  }
                  value={moneyFmt(
                    cbRec.total_estimated_procurement_exposure_usd,
                    recommendedEval.currency
                  )}
                  tone={exposureTileTone}
                  hint={
                    recIncompleteExposure
                      ? `INCOMPLETE (${cbRec.exposure_completeness_status.replace(/_/g, " ")})`
                      : `Completeness: ${cbRec.exposure_completeness_status}`
                  }
                />
                <StatTile
                  label="Human Purchasing Decision"
                  value="Awaiting Buyer Sign-Off"
                  tone="amber"
                  hint={`${openQueueItems.length} open review(s)`}
                  onClick={() => onNavigate("review")}
                />
              </div>
            );
          })()
        ) : (
          <div className="ag-card-subtle mt-4 flex flex-wrap items-center justify-between gap-3 p-3.5 text-xs">
            <div className="text-[var(--ag-ink-muted)]">
              <strong className="text-[var(--ag-ink)]">Why no vendor was selected:</strong> Mandatory
              technical failures, unverified mandatory specs, missing delivery commitments,
              unknown daily delay costs on a lower-priced overrun bidder, or stale agent
              runs prevent automated award.
            </div>
            <Button variant="secondary" size="xs" onClick={() => onNavigate("review")}>
              Review Blockers ({openQueueItems.length} Open / {mandatoryLockedCount} Locked)
            </Button>
          </div>
        )}

        {/* Interactive Delay Cost Scenario Comparison */}
        <div className="mt-5 flex flex-wrap items-end justify-between gap-3 border-t-2 border-[var(--ag-border)] pt-4 text-xs">
          <div className="max-w-2xl text-[11px] font-medium text-[var(--ag-ink-muted)]">
            <strong className="text-[var(--ag-ink)]">Epistemic &amp; Decision Boundary:</strong>{" "}
            {report.confidence_epistemic_disclaimer} Recommendations never replace final
            human procurement sign-off.
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[11px] font-bold text-[var(--ag-ink)]">
              Scenario Delay Cost ($/day):
            </span>
            <input
              type="number"
              min={0}
              step={1000}
              value={dailyDelayCostInput}
              onChange={(e) => onDailyDelayCostChange(e.target.value)}
              placeholder="Blank = UNKNOWN"
              className="ag-input h-8 w-36 px-2.5 font-mono text-xs font-bold"
            />
            <Button
              variant="primary"
              size="xs"
              loading={reEvaluating}
              onClick={() => onReevaluateDecision(parsedCost)}
            >
              Evaluate Scenario Rate
            </Button>
          </div>
        </div>
      </Card>

      {/* Complete Vendor Ranking Matrix */}
      <Card>
        <CardHeader
          eyebrow="Transparent Ranking"
          title="Vendor Eligibility & Total Estimated Exposure Matrix"
          subtitle="Click Details on any row to inspect cost arithmetic, anti-double-counting guards, rejection rationales, and source citations."
        />

        <DataTableWrapper className="mt-4">
          <table className="w-full min-w-[1060px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                <th className="px-3 py-2.5">Rank / Vendor</th>
                <th className="px-3 py-2.5">Landed Cost Breakdown</th>
                <th className="px-3 py-2.5">Mandatory Gate</th>
                <th className="px-3 py-2.5">Schedule Forecast</th>
                <th className="px-3 py-2.5">Target Delay Exposure</th>
                <th className="px-3 py-2.5">Total Est. Exposure</th>
                <th className="px-3 py-2.5">Status / Evidence</th>
                <th className="px-3 py-2.5 text-right">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--ag-border-soft)]">
              {report.vendor_evaluations.map((ev) => {
                const cb = ev.cost_breakdown;
                const isExpanded = activeExpandedId === ev.vendor_id;
                return (
                  <Fragment key={ev.vendor_id}>
                    <tr className="hover:bg-[var(--ag-surface-muted)]/60">
                      <td className="px-3 py-3 align-top">
                        <div className="flex items-center gap-2">
                          <span className="rounded-md border-2 border-[var(--ag-border)] bg-[#FFCC00] px-1.5 py-0.5 font-mono text-[11px] font-bold text-[#202020]">
                            #{ev.rank ?? "—"}
                          </span>
                          <div>
                            <div className="font-display font-bold text-[var(--ag-ink)]">
                              {ev.vendor_name}
                            </div>
                            <div className="font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                              {ev.vendor_id}
                            </div>
                          </div>
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top font-mono tabular-nums">
                        <div className="font-bold text-[var(--ag-ink)]">
                          {moneyFmt(cb.normalized_landed_cost, ev.currency)}
                        </div>
                        <div className="text-[11px] text-[var(--ag-ink-muted)]">
                          Base {moneyFmt(cb.confirmed_base_cost)} + Adj +
                          {cb.estimated_commercial_adjustments.toLocaleString()}
                        </div>
                        {cb.unknown_commercial_cost_count > 0 && (
                          <div className="text-[11px] font-bold text-[var(--ag-rose-text)]">
                            +{cb.unknown_commercial_cost_count} UNKNOWN cost(s)
                          </div>
                        )}
                      </td>

                      <td className="px-3 py-3 align-top">
                        <div className="font-mono text-[11px] font-bold">
                          <span className="text-[var(--ag-emerald-text)]">
                            P:{ev.mandatory_passed}
                          </span>{" "}
                          <span className="text-[var(--ag-rose-text)]">
                            F:{ev.mandatory_failed}
                          </span>{" "}
                          <span className="text-[var(--ag-amber-text)]">
                            U:{ev.mandatory_unverified}
                          </span>
                        </div>
                        <div className="mt-0.5 text-[10px] font-semibold text-[var(--ag-ink-muted)]">
                          {formatTechEligibility(ev.technical_eligibility_status).label}
                        </div>
                        {ev.price_override_blocked && (
                          <StatusBadge
                            tone="rose"
                            label="Low-Price Override Blocked"
                            className="mt-1"
                          />
                        )}
                      </td>

                      <td className="px-3 py-3 align-top font-mono tabular-nums">
                        <div className="font-bold text-[var(--ag-ink)]">
                          {ev.revised_project_duration_days !== null &&
                          ev.revised_project_duration_days !== undefined
                            ? `Finish Day ${ev.revised_project_duration_days}`
                            : ev.schedule_simulation_status}
                        </div>
                        <div className="text-[11px] text-[var(--ag-ink-muted)]">
                          Arrival:{" "}
                          {ev.predicted_site_arrival_days !== null &&
                          ev.predicted_site_arrival_days !== undefined
                            ? `Day ${ev.predicted_site_arrival_days}`
                            : "MISSING"}
                        </div>
                        <div className="text-[10px] text-[var(--ag-ink-subtle)]">
                          Slip +{cb.baseline_delay_days ?? 0}d • Overrun +
                          {cb.target_overrun_days ?? 0}d
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top font-mono tabular-nums">
                        {cb.schedule_exposure_status === "CONFIRMED_ZERO_OVERRUN" ? (
                          <span className="font-bold text-[var(--ag-emerald-text)]">
                            $0 (On target)
                          </span>
                        ) : cb.schedule_exposure_status === "ESTIMATED_FROM_USER_RATE" ? (
                          <>
                            <div className="font-bold text-[var(--ag-amber-text)]">
                              {moneyFmt(cb.schedule_exposure_vs_target_usd, ev.currency)}
                            </div>
                            <div className="text-[10px] text-[var(--ag-ink-muted)]">
                              {cb.target_overrun_days}d x{" "}
                              {moneyFmt(cb.daily_delay_cost_usd)}/d
                            </div>
                          </>
                        ) : (
                          <Tooltip content={`Backend code: ${cb.schedule_exposure_status}`}>
                            <span className="font-sans text-[11px] font-bold text-[var(--ag-rose-text)]">
                              {formatScheduleExposure(cb.schedule_exposure_status).label}
                            </span>
                          </Tooltip>
                        )}
                      </td>

                      <td className="px-3 py-3 align-top font-mono tabular-nums">
                        <div
                          className={`font-bold ${
                            cb.total_estimated_procurement_exposure_usd !== null &&
                            cb.total_estimated_procurement_exposure_usd !== undefined
                              ? "text-[var(--ag-amber-text)]"
                              : "text-[var(--ag-rose-text)]"
                          }`}
                        >
                          {cb.total_estimated_procurement_exposure_usd !== null &&
                          cb.total_estimated_procurement_exposure_usd !== undefined
                            ? moneyFmt(
                                cb.total_estimated_procurement_exposure_usd,
                                ev.currency
                              )
                            : "UNKNOWN"}
                        </div>
                        <div
                          className={`text-[10px] font-bold ${
                            cb.exposure_completeness_status === "PARTIAL_UNKNOWN_COSTS" ||
                            cb.exposure_completeness_status === "MISSING" ||
                            cb.has_unquantified_risks
                              ? "text-[var(--ag-amber-text)]"
                              : "text-[var(--ag-ink-subtle)]"
                          }`}
                        >
                          {cb.exposure_completeness_status === "PARTIAL_UNKNOWN_COSTS"
                            ? "INCOMPLETE (Unknown costs omitted)"
                            : cb.exposure_completeness_status === "MISSING"
                            ? "INCOMPLETE / MISSING INPUTS"
                            : cb.exposure_completeness_status}
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top">
                        <Tooltip content={`Backend decision status: ${ev.decision_status}`}>
                          <StatusBadge
                            dot
                            tone={toneForEpistemic(ev.decision_status)}
                            label={formatVendorDecision(ev.decision_status).label}
                          />
                        </Tooltip>
                        <div className="mt-1.5">
                          <ConfidenceMeter score={ev.confidence.score} compact />
                        </div>
                      </td>

                      <td className="px-3 py-3 text-right align-top">
                        <Button
                          variant={isExpanded ? "primary" : "secondary"}
                          size="xs"
                          onClick={() =>
                            setExpandedVendorId(isExpanded ? null : ev.vendor_id)
                          }
                        >
                          {isExpanded ? "Hide" : "Details"}
                        </Button>
                      </td>
                    </tr>

                    {isExpanded && (
                      <tr>
                        <td colSpan={8} className="bg-[var(--ag-surface-muted)] p-4">
                          <div className="grid gap-4 md:grid-cols-2">
                            <div className="ag-card p-3.5">
                              <div className="font-mono text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                                Decision &amp; Rejection Rationale
                              </div>
                              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-[var(--ag-ink-muted)]">
                                {ev.decision_reasons.map((r, i) => (
                                  <li key={`dr-${i}`}>{r}</li>
                                ))}
                                {ev.rejection_reasons.map((r, i) => (
                                  <li
                                    key={`rr-${i}`}
                                    className="font-semibold text-[var(--ag-rose-text)]"
                                  >
                                    {r}
                                  </li>
                                ))}
                              </ul>
                              <div className="mt-3 flex flex-wrap gap-1.5">
                                {ev.citations.map((cit) => (
                                  <button
                                    key={cit.citation_id}
                                    type="button"
                                    onClick={() =>
                                      onInspectEvidence({
                                        citation: cit,
                                        extractedValue: moneyFmt(
                                          cb.normalized_landed_cost,
                                          ev.currency
                                        ),
                                        requirementContext: `Decision Rank #${ev.rank}: ${ev.vendor_name}`,
                                        confidenceScore: ev.confidence.score,
                                      })
                                    }
                                    className="ag-btn cursor-pointer rounded-md bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold text-[#202020]"
                                  >
                                    {cit.document_name} p.{cit.page_number}
                                  </button>
                                ))}
                              </div>
                            </div>

                            <div className="ag-card p-3.5">
                              <div className="font-mono text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                                Deterministic Cost Breakdown &amp; Guards
                              </div>
                              <div className="mt-1.5 font-mono text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                                Backend Statuses: decision={ev.decision_status} • tech=
                                {ev.technical_eligibility_status} • exposure=
                                {cb.exposure_completeness_status}
                              </div>
                              <ul className="mt-2 list-disc space-y-1 pl-4 font-mono text-[11px] text-[var(--ag-ink-muted)]">
                                {ev.calculation_breakdown.map((line, i) => (
                                  <li key={`cb-${i}`}>{line}</li>
                                ))}
                                {cb.double_counting_guards.map((g, i) => (
                                  <li key={`dc-${i}`} className="font-semibold text-[var(--ag-ink)]">
                                    Guard: {g}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
            </tbody>
          </table>
        </DataTableWrapper>
      </Card>

      {/* Assumptions & Open Blockers */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader
            eyebrow="Assumptions"
            title={`Deterministic Modeling Assumptions (${report.assumptions.length})`}
          />
          <ul className="mt-3 list-disc space-y-1.5 pl-4 text-xs text-[var(--ag-ink-muted)]">
            {report.assumptions.map((a, idx) => (
              <li key={idx}>{a}</li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader
            eyebrow="Governance Blockers"
            title={`Unresolved Review Blockers (${openQueueItems.length} Open / ${mandatoryLockedCount} Locked)`}
            actions={
              <Button variant="secondary" size="xs" onClick={() => onNavigate("review")}>
                Open Review Inbox
              </Button>
            }
          />
          <div className="mt-3 space-y-2">
            {report.human_review_queue.length === 0 ? (
              <div className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-emerald-bg)] p-3 text-xs font-semibold text-[var(--ag-emerald-text)]">
                No unresolved assumptions or blockers.
              </div>
            ) : (
              report.human_review_queue.slice(0, 4).map((q) => (
                <div
                  key={q.queue_item_id}
                  className="ag-card-subtle px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-[var(--ag-ink)]">
                      {q.vendor_name}: {q.title}
                    </span>
                    <Tooltip content={`Backend status: ${q.review_status}`}>
                      <StatusBadge
                        tone={toneForEpistemic(q.review_status)}
                        label={formatReviewStatus(q.review_status).label}
                      />
                    </Tooltip>
                  </div>
                  <p className="mt-0.5 text-[11px] text-[var(--ag-ink-muted)]">{q.reason}</p>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
