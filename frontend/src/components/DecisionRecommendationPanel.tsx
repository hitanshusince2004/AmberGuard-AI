import { useState } from "react";
import type {
  DecisionVendorEvaluation,
  EvidenceCitation,
  ProcurementDecisionReport,
} from "../types/procurement";

interface DecisionRecommendationPanelProps {
  report: ProcurementDecisionReport;
  runningWorkflow: boolean;
  reEvaluatingDecision: boolean;
  onRunCompleteWorkflow: (dailyDelayCostUsd: number | null) => Promise<void>;
  onReevaluateDecision: (dailyDelayCostUsd: number | null) => Promise<void>;
  onSelectCitation: (citation: EvidenceCitation) => void;
  onJumpToReviewTab: () => void;
}

function moneyFmt(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "UNKNOWN / MISSING";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

function statusBadge(status: DecisionVendorEvaluation["decision_status"]): {
  label: string;
  cls: string;
} {
  switch (status) {
    case "RECOMMENDED":
      return {
        label: "RECOMMENDED",
        cls: "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/50",
      };
    case "ELIGIBLE_ALTERNATIVE":
      return {
        label: "ELIGIBLE ALTERNATIVE",
        cls: "bg-sky-500/20 text-sky-300 ring-1 ring-sky-500/40",
      };
    case "CONDITIONAL_REVIEW":
      return {
        label: "CONDITIONAL • REVIEW",
        cls: "bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40",
      };
    case "DISQUALIFIED":
      return {
        label: "DISQUALIFIED",
        cls: "bg-rose-600/25 text-rose-200 ring-1 ring-rose-500/50",
      };
    default:
      return {
        label: "HOLD • MISSING INFO",
        cls: "bg-amber-500/15 text-amber-200 ring-1 ring-amber-500/40",
      };
  }
}

export function DecisionRecommendationPanel({
  report,
  runningWorkflow,
  reEvaluatingDecision,
  onRunCompleteWorkflow,
  onReevaluateDecision,
  onSelectCitation,
  onJumpToReviewTab,
}: DecisionRecommendationPanelProps) {
  const [expandedVendorId, setExpandedVendorId] = useState<string | null>(
    report.recommended_vendor_id ?? report.vendor_evaluations[0]?.vendor_id ?? null
  );
  const [costInput, setCostInput] = useState<string>(
    report.daily_delay_cost_usd !== null && report.daily_delay_cost_usd !== undefined
      ? String(report.daily_delay_cost_usd)
      : ""
  );

  const parsedCost =
    costInput.trim() === ""
      ? null
      : Number.isFinite(Number(costInput)) && Number(costInput) >= 0
      ? Number(costInput)
      : null;

  const recommendedEval = report.vendor_evaluations.find(
    (v) => v.vendor_id === report.recommended_vendor_id
  );
  const openQueueCount = report.human_review_queue.filter(
    (q) => q.review_status === "OPEN"
  ).length;

  return (
    <section className="space-y-5">
      {/* Stale or Partial Failure Banner */}
      {(report.any_agent_stale || report.partial_failure_warnings.length > 0) && (
        <div className="rounded-xl border border-rose-500/50 bg-rose-950/35 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-bold text-rose-200">
                {report.any_agent_stale
                  ? "Stale Analysis Detected — Document or Review Updates Require Re-Run"
                  : "Partial Agent Failure — Automatic Recommendation Suspended"}
              </h3>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-rose-200/90">
                {report.stale_warnings.map((w, i) => (
                  <li key={`st-${i}`}>{w}</li>
                ))}
                {report.partial_failure_warnings.map((w, i) => (
                  <li key={`pf-${i}`}>{w}</li>
                ))}
              </ul>
            </div>
            <button
              type="button"
              onClick={() => onRunCompleteWorkflow(parsedCost)}
              disabled={runningWorkflow}
              className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-amber-400 disabled:opacity-50"
            >
              {runningWorkflow ? "Re-Running Pipeline..." : "Re-Run Complete Analysis"}
            </button>
          </div>
        </div>
      )}

      {/* Top Decision Recommendation Card */}
      <div
        className={`rounded-xl border p-6 ${
          recommendedEval
            ? "border-emerald-500/40 bg-slate-900/80"
            : "border-amber-500/40 bg-slate-900/80"
        }`}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
                Unified Decision Engine Recommendation
              </span>
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
                Run {report.run_id}
              </span>
              <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-400">
                Pkg FP {report.package_fingerprint.slice(0, 10)}
              </span>
            </div>

            <h2 className="mt-1.5 text-lg font-bold text-white">
              {recommendedEval
                ? `Recommended Award Candidate: ${recommendedEval.vendor_name} (${recommendedEval.vendor_id})`
                : "No Automatic Recommendation Issued"}
            </h2>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-300">
              {report.recommendation_summary}
            </p>
          </div>

          <div className="flex flex-col items-end gap-2">
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                recommendedEval
                  ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40"
                  : "bg-rose-500/20 text-rose-200 ring-1 ring-rose-500/40"
              }`}
            >
              {report.recommendation_status.replace(/_/g, " ")}
            </span>
            <div className="text-right text-[11px] text-slate-400">
              Evidence Confidence:{" "}
              <span className="font-mono font-semibold text-amber-300">
                {Math.round(report.overall_confidence.score * 100)}%
              </span>{" "}
              • Integrity:{" "}
              <span className="font-mono text-slate-200">
                {report.package_integrity_status}
              </span>
            </div>
          </div>
        </div>

        {recommendedEval ? (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
              <div className="text-[11px] text-slate-400">Normalized Landed Cost</div>
              <div className="mt-1 font-mono text-base font-bold text-white">
                {moneyFmt(
                  recommendedEval.cost_breakdown.normalized_landed_cost,
                  recommendedEval.currency
                )}
              </div>
              <div className="text-[10px] text-slate-400">
                Base {moneyFmt(recommendedEval.cost_breakdown.confirmed_base_cost)} + Adj{" "}
                {moneyFmt(recommendedEval.cost_breakdown.estimated_commercial_adjustments)}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
              <div className="text-[11px] text-slate-400">Target Overrun Exposure</div>
              <div className="mt-1 font-mono text-base font-bold text-amber-300">
                {recommendedEval.cost_breakdown.schedule_exposure_vs_target_usd !== null &&
                recommendedEval.cost_breakdown.schedule_exposure_vs_target_usd !== undefined
                  ? moneyFmt(recommendedEval.cost_breakdown.schedule_exposure_vs_target_usd)
                  : "UNKNOWN"}
              </div>
              <div className="text-[10px] text-slate-400">
                Overrun: {recommendedEval.cost_breakdown.target_overrun_days ?? 0}d • Baseline
                Slip: {recommendedEval.cost_breakdown.baseline_delay_days ?? 0}d
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
              <div className="text-[11px] text-slate-400">Total Estimated Exposure</div>
              <div className="mt-1 font-mono text-base font-bold text-emerald-300">
                {moneyFmt(
                  recommendedEval.cost_breakdown.total_estimated_procurement_exposure_usd,
                  recommendedEval.currency
                )}
              </div>
              <div className="text-[10px] text-slate-400">
                Completeness: {recommendedEval.cost_breakdown.exposure_completeness_status}
              </div>
            </div>

            <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
              <div className="text-[11px] text-slate-400">Technical &amp; Schedule Gate</div>
              <div className="mt-1 font-mono text-sm font-bold text-emerald-300">
                {recommendedEval.mandatory_passed} Mandatory Passed • Margin{" "}
                {recommendedEval.schedule_margin_days ?? 0}d
              </div>
              <div className="text-[10px] text-slate-400">
                {openQueueCount > 0 ? (
                  <button
                    type="button"
                    onClick={onJumpToReviewTab}
                    className="text-amber-300 underline hover:text-amber-200"
                  >
                    {openQueueCount} review item(s) open in queue
                  </button>
                ) : (
                  "No unresolved mandatory blockers"
                )}
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/75 p-3 text-xs text-slate-300">
            <span>
              Mandatory technical requirements, missing delivery dates, or unquantified delay
              costs prevent automatic selection. Review open items or supply verified inputs.
            </span>
            <button
              type="button"
              onClick={onJumpToReviewTab}
              className="rounded-md border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-semibold text-amber-300 hover:bg-amber-500/20"
            >
              Open Human Review Queue ({openQueueCount} Open)
            </button>
          </div>
        )}

        {/* Daily Delay Cost Interactive Decision Re-Evaluation */}
        <div className="mt-4 flex flex-wrap items-end justify-between gap-3 border-t border-slate-800/90 pt-4 text-xs">
          <p className="max-w-2xl text-[11px] text-slate-400">
            {report.confidence_epistemic_disclaimer}
          </p>

          <div className="flex flex-wrap items-center gap-2">
            <label className="text-[11px] text-slate-400">Daily Delay Cost (USD/day):</label>
            <input
              type="number"
              min={0}
              step={1000}
              value={costInput}
              onChange={(e) => setCostInput(e.target.value)}
              placeholder="Blank = UNKNOWN"
              className="w-36 rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 font-mono text-xs text-white focus:border-amber-400 focus:outline-none"
            />
            <button
              type="button"
              onClick={() => onReevaluateDecision(parsedCost)}
              disabled={reEvaluatingDecision}
              className="rounded-md bg-slate-800 px-3 py-1 text-xs font-semibold text-amber-300 ring-1 ring-amber-500/35 hover:bg-slate-700 disabled:opacity-50"
            >
              {reEvaluatingDecision ? "Updating..." : "Recalculate Exposure & Ranking"}
            </button>
          </div>
        </div>
      </div>

      {/* Vendor Eligibility & Ranking Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 className="text-base font-semibold text-white">
          Vendor Eligibility, Normalized Cost &amp; Total Exposure Ranking
        </h3>
        <p className="mt-1 text-xs text-slate-400">
          Separates confirmed base price, estimated scope adjustments, unquantified unknown
          commercial risks, baseline schedule slip, and contractual target overrun exposure.
          Click &ldquo;Details&rdquo; on any vendor for transparent calculation steps.
        </p>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[1060px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 uppercase">
                <th className="py-2.5 pr-3">Rank / Vendor</th>
                <th className="px-3 py-2.5">Base &amp; Landed Cost</th>
                <th className="px-3 py-2.5">Technical Gate</th>
                <th className="px-3 py-2.5">Delivery &amp; Schedule</th>
                <th className="px-3 py-2.5">Delay Exposure</th>
                <th className="px-3 py-2.5">Total Est. Exposure</th>
                <th className="px-3 py-2.5">Status / Confidence</th>
                <th className="py-2.5 pl-3 text-right">Breakdown</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {report.vendor_evaluations.map((ev) => {
                const cb = ev.cost_breakdown;
                const badge = statusBadge(ev.decision_status);
                const isExpanded = expandedVendorId === ev.vendor_id;

                return (
                  <tr key={ev.vendor_id} className="hover:bg-slate-800/25">
                    <td className="py-3 pr-3 align-top">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] font-bold text-amber-300">
                          #{ev.rank ?? "—"}
                        </span>
                        <div>
                          <div className="font-semibold text-white">{ev.vendor_name}</div>
                          <div className="font-mono text-[11px] text-slate-400">
                            {ev.vendor_id}
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="px-3 py-3 align-top font-mono">
                      <div className="text-white">
                        Landed: {moneyFmt(cb.normalized_landed_cost, ev.currency)}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        Base: {moneyFmt(cb.confirmed_base_cost, ev.currency)} | Est Adj: +
                        {cb.estimated_commercial_adjustments.toLocaleString()}
                      </div>
                      {cb.unknown_commercial_cost_count > 0 && (
                        <div className="text-[11px] text-rose-300">
                          +{cb.unknown_commercial_cost_count} UNKNOWN commercial risk(s)
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-3 align-top">
                      <div className="font-mono text-[11px]">
                        <span className="text-emerald-300">P:{ev.mandatory_passed}</span>{" "}
                        <span className="text-rose-300">F:{ev.mandatory_failed}</span>{" "}
                        <span className="text-amber-300">U:{ev.mandatory_unverified}</span>
                      </div>
                      <div className="mt-0.5 font-mono text-[10px] text-slate-400">
                        {ev.technical_eligibility_status}
                      </div>
                      {ev.price_override_blocked && (
                        <span className="mt-1 inline-block rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-rose-200">
                          LOW-PRICE OVERRIDE BLOCKED
                        </span>
                      )}
                    </td>

                    <td className="px-3 py-3 align-top font-mono">
                      <div className="text-white">
                        {ev.revised_project_duration_days !== null &&
                        ev.revised_project_duration_days !== undefined
                          ? `Finish Day ${ev.revised_project_duration_days}`
                          : ev.schedule_simulation_status}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        Arrival:{" "}
                        {ev.predicted_site_arrival_days !== null &&
                        ev.predicted_site_arrival_days !== undefined
                          ? `Day ${ev.predicted_site_arrival_days}`
                          : "MISSING"}
                      </div>
                      <div className="text-[10px] text-slate-400">
                        Base Slip: +{cb.baseline_delay_days ?? 0}d | Target Overrun: +
                        {cb.target_overrun_days ?? 0}d
                      </div>
                    </td>

                    <td className="px-3 py-3 align-top font-mono">
                      {cb.schedule_exposure_status === "CONFIRMED_ZERO_OVERRUN" ? (
                        <span className="text-emerald-300">$0 (On target)</span>
                      ) : cb.schedule_exposure_status === "ESTIMATED_FROM_USER_RATE" ? (
                        <>
                          <div className="text-amber-300">
                            {moneyFmt(cb.schedule_exposure_vs_target_usd, ev.currency)}
                          </div>
                          <div className="text-[10px] text-slate-400">
                            {cb.target_overrun_days}d x{" "}
                            {moneyFmt(cb.daily_delay_cost_usd)}/d
                          </div>
                        </>
                      ) : (
                        <span className="text-rose-300">
                          {cb.schedule_exposure_status.replace(/_/g, " ")}
                        </span>
                      )}
                    </td>

                    <td className="px-3 py-3 align-top font-mono">
                      <div
                        className={`font-semibold ${
                          cb.total_estimated_procurement_exposure_usd !== null &&
                          cb.total_estimated_procurement_exposure_usd !== undefined
                            ? "text-amber-300"
                            : "text-rose-300"
                        }`}
                      >
                        {cb.total_estimated_procurement_exposure_usd !== null &&
                        cb.total_estimated_procurement_exposure_usd !== undefined
                          ? moneyFmt(
                              cb.total_estimated_procurement_exposure_usd,
                              ev.currency
                            )
                          : "INCOMPLETE / UNKNOWN"}
                      </div>
                      <div className="text-[10px] text-slate-400">
                        {cb.exposure_completeness_status}
                      </div>
                    </td>

                    <td className="px-3 py-3 align-top">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${badge.cls}`}
                      >
                        {badge.label}
                      </span>
                      <div className="mt-1 font-mono text-[10px] text-slate-400">
                        Evidence Conf: {Math.round(ev.confidence.score * 100)}%
                      </div>
                    </td>

                    <td className="py-3 pl-3 text-right align-top">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedVendorId(isExpanded ? null : ev.vendor_id)
                        }
                        className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-[11px] font-semibold text-slate-200 hover:bg-slate-700"
                      >
                        {isExpanded ? "Hide" : "Details"}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Expanded Explanation & Calculation Card */}
        {expandedVendorId &&
          (() => {
            const ev = report.vendor_evaluations.find(
              (item) => item.vendor_id === expandedVendorId
            );
            if (!ev) return null;
            return (
              <div className="mt-5 rounded-xl border border-amber-500/30 bg-slate-950/80 p-5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold text-white">
                    #{ev.rank} {ev.vendor_name} ({ev.vendor_id}) — Decision Rationale &amp;
                    Formula Breakdown
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {ev.citations.map((cit) => (
                      <button
                        key={cit.citation_id}
                        type="button"
                        onClick={() => onSelectCitation(cit)}
                        className="rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300 hover:bg-amber-500/20"
                      >
                        {cit.document_name} p.{cit.page_number}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <div>
                    <div className="text-[11px] font-semibold text-amber-400 uppercase">
                      Decision &amp; Rejection Explanations
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 text-slate-300">
                      {ev.decision_reasons.map((r, i) => (
                        <li key={`dr-${i}`}>{r}</li>
                      ))}
                      {ev.rejection_reasons.map((r, i) => (
                        <li key={`rr-${i}`} className="text-rose-300">
                          {r}
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div>
                    <div className="text-[11px] font-semibold text-amber-400 uppercase">
                      Deterministic Calculation &amp; Double-Counting Guards
                    </div>
                    <ul className="mt-1.5 list-disc space-y-1 pl-4 font-mono text-[11px] text-slate-300">
                      {ev.calculation_breakdown.map((line, i) => (
                        <li key={`cb-${i}`}>{line}</li>
                      ))}
                      {ev.cost_breakdown.double_counting_guards.map((g, i) => (
                        <li key={`dc-${i}`} className="text-slate-400">
                          Guard: {g}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            );
          })()}
      </div>
    </section>
  );
}
