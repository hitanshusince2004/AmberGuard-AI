import type { BidVendorEvaluation } from "../types/procurement";

interface NormalizedCostChartProps {
  vendors: BidVendorEvaluation[];
  lowestNormalizedVendorId?: string | null;
}

function formatMoney(amount: number | null | undefined, currency: string): string {
  if (amount === null || amount === undefined) return "MISSING";
  return `${currency} ${amount.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  })}`;
}

export function NormalizedCostChart({
  vendors,
  lowestNormalizedVendorId,
}: NormalizedCostChartProps) {
  const maxVal = Math.max(
    1,
    ...vendors.map((v) =>
      Math.max(
        v.normalized_total_known_and_estimated ?? 0,
        v.quoted_headline_total ?? 0,
        (v.normalized_total_known_and_estimated ?? 0) + v.optional_adders_total
      )
    )
  );

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-white">
            Normalized Cost Comparison Chart
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Deterministic comparison separating confirmed base cost, quantified estimated
            adjustments, optional adders, and unquantified UNKNOWN cost risks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" /> Confirmed Base
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" /> Estimated Adjustments
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-sky-500/70" /> Optional Adders
          </span>
        </div>
      </div>

      <div className="mt-5 space-y-4">
        {vendors.map((v) => {
          const base = v.confirmed_base_cost ?? 0;
          const est = v.estimated_adjustments_total;
          const opt = v.optional_adders_total;
          const basePct = Math.min(100, (base / maxVal) * 100);
          const estPct = Math.min(100 - basePct, (est / maxVal) * 100);
          const optPct = Math.min(100 - basePct - estPct, (opt / maxVal) * 100);
          const isLowestNorm = lowestNormalizedVendorId === v.vendor_id;

          return (
            <div
              key={v.vendor_id}
              className="rounded-lg border border-slate-800 bg-slate-950/70 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-semibold text-white">{v.vendor_name}</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                    {v.vendor_id}
                  </span>
                  {isLowestNorm && (
                    <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-medium text-emerald-300">
                      Lowest Normalized Known+Est
                    </span>
                  )}
                  {v.unknown_cost_item_count > 0 && (
                    <span className="rounded-full bg-rose-500/20 px-2.5 py-0.5 text-xs font-medium text-rose-300">
                      +{v.unknown_cost_item_count} UNKNOWN Cost Exposure(s)
                    </span>
                  )}
                </div>

                <div className="text-right text-sm">
                  <span className="text-slate-400">Normalized: </span>
                  <span className="font-semibold text-amber-300">
                    {formatMoney(v.normalized_total_known_and_estimated, v.currency)}
                  </span>
                  {v.quoted_headline_total !== null &&
                    v.quoted_headline_total !== undefined &&
                    v.quoted_headline_total !== v.normalized_total_known_and_estimated && (
                      <span className="ml-2 text-xs text-slate-400">
                        (Headline: {formatMoney(v.quoted_headline_total, v.currency)})
                      </span>
                    )}
                </div>
              </div>

              <div className="mt-3 flex h-5 w-full overflow-hidden rounded-md bg-slate-800/80">
                {basePct > 0 && (
                  <div
                    className="h-full bg-emerald-500 transition-all"
                    style={{ width: `${basePct}%` }}
                    title={`Confirmed Base: ${formatMoney(base, v.currency)}`}
                  />
                )}
                {estPct > 0 && (
                  <div
                    className="h-full bg-amber-500 transition-all"
                    style={{ width: `${estPct}%` }}
                    title={`Estimated Adjustments: ${formatMoney(est, v.currency)}`}
                  />
                )}
                {optPct > 0 && (
                  <div
                    className="h-full bg-sky-500/70 transition-all"
                    style={{ width: `${optPct}%` }}
                    title={`Optional Adders: ${formatMoney(opt, v.currency)}`}
                  />
                )}
              </div>

              <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-400">
                <span>Confirmed: {formatMoney(v.confirmed_base_cost, v.currency)}</span>
                <span>Estimated Adj: +{formatMoney(est, v.currency)}</span>
                {opt > 0 && <span>Optional Adders: +{formatMoney(opt, v.currency)}</span>}
                <span>Confidence: {Math.round(v.confidence.score * 100)}%</span>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
