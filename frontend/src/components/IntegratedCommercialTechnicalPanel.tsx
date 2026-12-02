import type { IntegratedBidTechnicalVendorRow } from "../types/procurement";

interface IntegratedCommercialTechnicalPanelProps {
  rows: IntegratedBidTechnicalVendorRow[];
  linkedBidRunId?: string | null;
  techRunId?: string | null;
}

function moneyFmt(val: number | null | undefined, currency: string): string {
  if (val === null || val === undefined) return "No Bid Linked";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function IntegratedCommercialTechnicalPanel({
  rows,
  linkedBidRunId,
  techRunId,
}: IntegratedCommercialTechnicalPanelProps) {
  if (rows.length === 0) return null;

  return (
    <section className="rounded-xl border border-amber-500/30 bg-slate-900/70 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
            Cross-Agent Synthesis (Bid Intelligence + Technical Compliance)
          </p>
          <h2 className="mt-0.5 text-base font-semibold text-white">
            Combined Commercial &amp; Technical Gate Summary
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Mandatory technical requirements cannot be overridden by lower quoted prices.
            Vendors with failed or unverified mandatory requirements are automatically blocked.
          </p>
        </div>

        <div className="text-right font-mono text-[11px] text-slate-400">
          {linkedBidRunId && <div>Bid Run: {linkedBidRunId}</div>}
          {techRunId && <div>Tech Run: {techRunId}</div>}
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[860px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400 uppercase">
              <th className="py-2.5 pr-3">Vendor</th>
              <th className="px-3 py-2.5">Headline / Normalized Cost</th>
              <th className="px-3 py-2.5">Mandatory Checks</th>
              <th className="px-3 py-2.5">Technical Gate</th>
              <th className="px-3 py-2.5">Price Override Guard</th>
              <th className="py-2.5 pl-3">Assessment Summary</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {rows.map((r) => (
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
                  <div className="text-emerald-300">Passed: {r.mandatory_passed}</div>
                  <div className="text-rose-300">Failed: {r.mandatory_failed}</div>
                  <div className="text-amber-300">Unverified: {r.mandatory_unverified}</div>
                </td>

                <td className="px-3 py-3 align-top">
                  <span
                    className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      !r.auto_recommendation_blocked
                        ? "bg-emerald-500/20 text-emerald-300"
                        : r.mandatory_failed > 0
                        ? "bg-rose-500/20 text-rose-300"
                        : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {r.auto_recommendation_blocked ? "BLOCKED" : "ELIGIBLE"}
                  </span>
                </td>

                <td className="px-3 py-3 align-top">
                  {r.price_override_blocked ? (
                    <span className="inline-flex rounded-md border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 text-[11px] font-semibold text-rose-200">
                      LOW PRICE OVERRIDE BLOCKED
                    </span>
                  ) : (
                    <span className="text-slate-500">—</span>
                  )}
                </td>

                <td className="py-3 pl-3 align-top text-slate-300">{r.summary_note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
