import type { UnifiedProcurementVendorSummary } from "../types/procurement";

interface UnifiedProcurementPanelProps {
  rows: UnifiedProcurementVendorSummary[];
  bidRunId?: string | null;
  techRunId?: string | null;
  scheduleRunId?: string | null;
}

function moneyFmt(val: number | null | undefined, currency: string): string {
  if (val === null || val === undefined) return "Not linked";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

function unifiedBadge(status: UnifiedProcurementVendorSummary["unified_status"]): {
  label: string;
  cls: string;
} {
  switch (status) {
    case "ELIGIBLE_ON_SCHEDULE":
      return {
        label: "ELIGIBLE • ON SCHEDULE",
        cls: "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/40",
      };
    case "ELIGIBLE_TECH_WITH_SCHEDULE_DELAY":
      return {
        label: "ELIGIBLE TECH • SCHEDULE DELAY",
        cls: "bg-amber-500/20 text-amber-300 ring-1 ring-amber-500/40",
      };
    case "DISQUALIFIED_MANDATORY_TECH_FAILURE":
      return {
        label: "DISQUALIFIED • MANDATORY TECH FAILURE",
        cls: "bg-rose-600/25 text-rose-200 ring-1 ring-rose-500/50",
      };
    default:
      return {
        label: "BLOCKED • UNVERIFIED SPECS / DELIVERY",
        cls: "bg-amber-500/20 text-amber-200 ring-1 ring-amber-500/40",
      };
  }
}

export function UnifiedProcurementPanel({
  rows,
  bidRunId,
  techRunId,
  scheduleRunId,
}: UnifiedProcurementPanelProps) {
  if (rows.length === 0) return null;

  return (
    <section className="rounded-xl border border-amber-500/35 bg-slate-900/70 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
            Unified 3-Agent Synthesis (Bid Intelligence + Technical Compliance + Schedule Risk)
          </p>
          <h2 className="mt-0.5 text-base font-semibold text-white">
            Unified Cross-Agent Procurement Evaluation Matrix
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Integrates normalized cost, mandatory technical gates, and NetworkX critical-path
            schedule impact via shared project &amp; vendor IDs. Lower price or faster
            delivery never overrides a mandatory technical failure.
          </p>
        </div>

        <div className="text-right font-mono text-[11px] text-slate-400">
          {bidRunId && <div>Bid Run: {bidRunId}</div>}
          {techRunId && <div>Tech Run: {techRunId}</div>}
          {scheduleRunId && <div>Schedule Run: {scheduleRunId}</div>}
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[1040px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400 uppercase">
              <th className="py-2.5 pr-3">Vendor</th>
              <th className="px-3 py-2.5">Commercial Cost</th>
              <th className="px-3 py-2.5">Technical Gate</th>
              <th className="px-3 py-2.5">Schedule Impact</th>
              <th className="px-3 py-2.5">Est. Delay Exposure</th>
              <th className="px-3 py-2.5">Unified Status</th>
              <th className="py-2.5 pl-3">Cross-Agent Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {rows.map((r) => {
              const badge = unifiedBadge(r.unified_status);
              return (
                <tr key={r.vendor_id} className="hover:bg-slate-800/25">
                  <td className="py-3 pr-3 align-top">
                    <div className="font-semibold text-white">{r.vendor_name}</div>
                    <div className="font-mono text-[11px] text-slate-400">{r.vendor_id}</div>
                  </td>

                  <td className="px-3 py-3 align-top font-mono">
                    <div className="text-white">
                      {moneyFmt(r.normalized_total_known_and_estimated, r.currency)}
                    </div>
                    {r.quoted_headline_total !== null &&
                      r.quoted_headline_total !== undefined && (
                        <div className="text-[11px] text-slate-400">
                          Headline: {moneyFmt(r.quoted_headline_total, r.currency)}
                        </div>
                      )}
                    {r.unknown_cost_item_count > 0 && (
                      <div className="text-[11px] text-rose-300">
                        +{r.unknown_cost_item_count} UNKNOWN cost(s)
                      </div>
                    )}
                  </td>

                  <td className="px-3 py-3 align-top">
                    <div className="text-[11px]">
                      <span className="text-emerald-300">P:{r.mandatory_passed}</span>{" "}
                      <span className="text-rose-300">F:{r.mandatory_failed}</span>{" "}
                      <span className="text-amber-300">U:{r.mandatory_unverified}</span>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-300">
                      {r.technical_eligibility_status}
                    </div>
                    {r.price_override_blocked && (
                      <span className="mt-1 inline-block rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-rose-200">
                        LOW-PRICE OVERRIDE BLOCKED
                      </span>
                    )}
                  </td>

                  <td className="px-3 py-3 align-top font-mono">
                    <div className="text-white">
                      {r.revised_project_duration_days !== null &&
                      r.revised_project_duration_days !== undefined
                        ? `Rev Completion: ${r.revised_project_duration_days}d`
                        : "Unscheduled"}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      Arrival:{" "}
                      {r.predicted_site_arrival_days !== null &&
                      r.predicted_site_arrival_days !== undefined
                        ? `Day ${r.predicted_site_arrival_days}`
                        : "MISSING"}{" "}
                      | Margin:{" "}
                      {r.schedule_margin_days !== null &&
                      r.schedule_margin_days !== undefined
                        ? `${r.schedule_margin_days}d`
                        : "—"}
                    </div>
                    {r.project_delay_vs_target_days !== null &&
                      r.project_delay_vs_target_days !== undefined &&
                      r.project_delay_vs_target_days > 0 && (
                        <div className="text-[11px] text-rose-300">
                          +{r.project_delay_vs_target_days}d vs Target
                        </div>
                      )}
                  </td>

                  <td className="px-3 py-3 align-top font-mono">
                    <span className="text-amber-300">
                      {r.estimated_financial_exposure_vs_target_usd !== null &&
                      r.estimated_financial_exposure_vs_target_usd !== undefined
                        ? `$${r.estimated_financial_exposure_vs_target_usd.toLocaleString()}`
                        : "Not provided"}
                    </span>
                  </td>

                  <td className="px-3 py-3 align-top">
                    <span
                      className={`inline-flex rounded-full px-2.5 py-0.5 text-[10px] font-semibold ${badge.cls}`}
                    >
                      {badge.label}
                    </span>
                  </td>

                  <td className="py-3 pl-3 align-top text-[11px] text-slate-300">
                    {r.summary_note}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
