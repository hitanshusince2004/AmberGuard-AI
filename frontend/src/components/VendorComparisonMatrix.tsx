import { Fragment, useState } from "react";
import type {
  BidVendorEvaluation,
  EvidenceCitation,
  InformationStatus,
} from "../types/procurement";

interface VendorComparisonMatrixProps {
  vendors: BidVendorEvaluation[];
  lowestHeadlineVendorId?: string | null;
  lowestNormalizedVendorId?: string | null;
  onSelectCitation: (citation: EvidenceCitation) => void;
}

function StatusBadge({ status }: { status: InformationStatus }) {
  const styles: Record<InformationStatus, string> = {
    CONFIRMED: "bg-emerald-500/20 text-emerald-300 ring-emerald-500/30",
    ESTIMATED: "bg-amber-500/20 text-amber-300 ring-amber-500/30",
    MISSING: "bg-slate-700/60 text-slate-300 ring-slate-600",
    CONFLICTING: "bg-rose-500/20 text-rose-300 ring-rose-500/40",
  };
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ${styles[status]}`}
    >
      {status}
    </span>
  );
}

function moneyStr(val: number | null | undefined, currency: string): string {
  if (val === null || val === undefined) return "MISSING";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function VendorComparisonMatrix({
  vendors,
  lowestHeadlineVendorId,
  lowestNormalizedVendorId,
  onSelectCitation,
}: VendorComparisonMatrixProps) {
  const [expandedVendorId, setExpandedVendorId] = useState<string | null>(
    vendors[0]?.vendor_id ?? null
  );

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-white">
            Vendor Comparison Matrix
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            Click any vendor row to inspect BOQ line matching, inclusions/exclusions, and
            clickable source citations.
          </p>
        </div>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[920px] border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-800 text-xs tracking-wide text-slate-400 uppercase">
              <th className="py-3 pr-4">Vendor</th>
              <th className="px-3 py-3">Quoted Headline</th>
              <th className="px-3 py-3">Confirmed Base</th>
              <th className="px-3 py-3">Est. Adjustments</th>
              <th className="px-3 py-3">Normalized Total</th>
              <th className="px-3 py-3">Unknown Costs</th>
              <th className="px-3 py-3">Commercial Terms</th>
              <th className="px-3 py-3">Confidence</th>
              <th className="py-3 pl-3 text-right">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {vendors.map((v) => {
              const isExpanded = expandedVendorId === v.vendor_id;
              return (
                <Fragment key={v.vendor_id}>
                  <tr className="hover:bg-slate-800/30">
                    <td className="py-3.5 pr-4 align-top">
                      <div className="font-semibold text-white">{v.vendor_name}</div>
                      <div className="mt-0.5 text-xs text-slate-400">
                        {v.vendor_id} • {v.quotation_filename}
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {v.vendor_id === lowestHeadlineVendorId && (
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                            Lowest Headline
                          </span>
                        )}
                        {v.vendor_id === lowestNormalizedVendorId && (
                          <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                            Lowest Normalized
                          </span>
                        )}
                        {v.flag_for_human_review && (
                          <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-medium text-amber-300">
                            Human Review
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="px-3 py-3.5 align-top font-mono text-xs text-slate-200">
                      {moneyStr(v.quoted_headline_total, v.currency)}
                      {v.arithmetic_consistent === false && (
                        <div className="mt-1 text-[11px] text-rose-300">
                          Arithmetic mismatch (
                          {v.arithmetic_delta && v.arithmetic_delta > 0 ? "+" : ""}
                          {v.arithmetic_delta?.toLocaleString()})
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-3.5 align-top font-mono text-xs text-emerald-300">
                      {moneyStr(v.confirmed_base_cost, v.currency)}
                    </td>

                    <td className="px-3 py-3.5 align-top font-mono text-xs text-amber-300">
                      +{moneyStr(v.estimated_adjustments_total, v.currency)}
                      {v.optional_adders_total > 0 && (
                        <div className="mt-0.5 text-[11px] text-sky-300">
                          Opt: +{moneyStr(v.optional_adders_total, v.currency)}
                        </div>
                      )}
                    </td>

                    <td className="px-3 py-3.5 align-top font-mono text-xs font-semibold text-white">
                      <div>{moneyStr(v.normalized_total_known_and_estimated, v.currency)}</div>
                      <div className="mt-1">
                        <StatusBadge status={v.cost_completeness_status} />
                      </div>
                    </td>

                    <td className="px-3 py-3.5 align-top">
                      <span
                        className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          v.unknown_cost_item_count > 0
                            ? "bg-rose-500/20 text-rose-300"
                            : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        {v.unknown_cost_item_count} item(s)
                      </span>
                    </td>

                    <td className="px-3 py-3.5 align-top text-xs text-slate-300">
                      <div>
                        <span className="text-slate-500">Incoterms:</span>{" "}
                        {v.incoterms || "MISSING"}
                      </div>
                      <div className="mt-0.5">
                        <span className="text-slate-500">Warranty:</span>{" "}
                        {v.warranty_months !== null && v.warranty_months !== undefined
                          ? `${v.warranty_months} mo`
                          : v.warranty_status}
                      </div>
                      <div className="mt-0.5">
                        <span className="text-slate-500">Lead Time:</span>{" "}
                        {v.delivery_lead_time_weeks !== null &&
                        v.delivery_lead_time_weeks !== undefined
                          ? `${v.delivery_lead_time_weeks} wks`
                          : "MISSING"}{" "}
                        <span className="text-slate-500">({v.delivery_status})</span>
                      </div>
                    </td>

                    <td className="px-3 py-3.5 align-top">
                      <div className="text-xs font-semibold text-white">
                        {Math.round(v.confidence.score * 100)}%
                      </div>
                      <div className="mt-1 h-1.5 w-20 overflow-hidden rounded-full bg-slate-800">
                        <div
                          className={`h-full ${
                            v.confidence.score >= 0.8
                              ? "bg-emerald-400"
                              : v.confidence.score >= 0.6
                              ? "bg-amber-400"
                              : "bg-rose-400"
                          }`}
                          style={{ width: `${Math.round(v.confidence.score * 100)}%` }}
                        />
                      </div>
                      <div className="mt-1 text-[10px] text-slate-400">
                        C:{v.confidence.confirmed_fields} E:{v.confidence.estimated_fields} M:
                        {v.confidence.missing_fields} X:{v.confidence.conflicting_fields}
                      </div>
                    </td>

                    <td className="py-3.5 pl-3 text-right align-top">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedVendorId(isExpanded ? null : v.vendor_id)
                        }
                        className="rounded-md border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-xs font-medium text-amber-300 hover:bg-slate-800"
                      >
                        {isExpanded ? "Hide BOQ" : "Inspect BOQ"}
                      </button>
                    </td>
                  </tr>

                  {isExpanded && (
                    <tr>
                      <td colSpan={9} className="bg-slate-950/80 p-4">
                        <div className="space-y-4">
                          <div>
                            <h4 className="text-xs font-semibold tracking-wider text-amber-400 uppercase">
                              BOQ &amp; Line-Item Breakdown ({v.vendor_name})
                            </h4>
                            {v.boq_comparison.length > 0 ? (
                              <div className="mt-2 overflow-x-auto">
                                <table className="w-full border-collapse text-left text-xs">
                                  <thead>
                                    <tr className="border-b border-slate-800 text-slate-400">
                                      <th className="py-2 pr-3">RFQ Line</th>
                                      <th className="px-2 py-2">RFQ Requirement</th>
                                      <th className="px-2 py-2">Vendor Line</th>
                                      <th className="px-2 py-2">Qty</th>
                                      <th className="px-2 py-2">Extended</th>
                                      <th className="px-2 py-2">Status</th>
                                      <th className="py-2 pl-2">Evidence</th>
                                    </tr>
                                  </thead>
                                  <tbody className="divide-y divide-slate-900">
                                    {v.boq_comparison.map((row) => (
                                      <tr key={row.rfq_line_number}>
                                        <td className="py-2 pr-3 font-mono text-slate-300">
                                          {row.rfq_line_number}
                                        </td>
                                        <td className="px-2 py-2 text-slate-200">
                                          {row.rfq_description}
                                        </td>
                                        <td className="px-2 py-2 text-slate-300">
                                          {row.vendor_description || (
                                            <span className="text-rose-300">Omitted</span>
                                          )}
                                          {row.notes && (
                                            <div className="text-[11px] text-amber-300">
                                              {row.notes}
                                            </div>
                                          )}
                                        </td>
                                        <td className="px-2 py-2 text-slate-300">
                                          {row.vendor_quantity ?? "—"} / {row.rfq_quantity ?? "—"}
                                        </td>
                                        <td className="px-2 py-2 font-mono text-slate-200">
                                          {moneyStr(row.vendor_extended_price, v.currency)}
                                        </td>
                                        <td className="px-2 py-2">
                                          <StatusBadge status={row.status} />
                                        </td>
                                        <td className="py-2 pl-2">
                                          {row.citations.map((cit) => (
                                            <button
                                              key={cit.citation_id}
                                              type="button"
                                              onClick={() => onSelectCitation(cit)}
                                              className="mr-1 mb-1 rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300 hover:bg-amber-500/20"
                                            >
                                              p.{cit.page_number}
                                            </button>
                                          ))}
                                        </td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              </div>
                            ) : (
                              <div className="mt-2 space-y-1 text-xs text-slate-300">
                                {v.line_items.map((li) => (
                                  <div
                                    key={li.line_number}
                                    className="flex items-center justify-between rounded border border-slate-800 px-3 py-1.5"
                                  >
                                    <span>
                                      Line {li.line_number}: {li.description}
                                    </span>
                                    <span className="font-mono">
                                      {moneyStr(li.extended_price, v.currency)}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>

                          <div className="grid gap-4 md:grid-cols-2">
                            <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
                              <div className="text-xs font-semibold text-emerald-300">
                                Confirmed Inclusions ({v.inclusions.length})
                              </div>
                              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                                {v.inclusions.length ? (
                                  v.inclusions.map((inc, idx) => <li key={idx}>{inc}</li>)
                                ) : (
                                  <li className="text-slate-500">None extracted</li>
                                )}
                              </ul>
                            </div>

                            <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3">
                              <div className="text-xs font-semibold text-amber-300">
                                Detected Exclusions &amp; Clarifications ({v.exclusions.length})
                              </div>
                              <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                                {v.exclusions.length ? (
                                  v.exclusions.map((exc, idx) => <li key={idx}>{exc}</li>)
                                ) : (
                                  <li className="text-slate-500">No exclusions detected</li>
                                )}
                              </ul>
                            </div>
                          </div>

                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-xs text-slate-400">
                              Verified Source Citations:
                            </span>
                            {v.citations.slice(0, 8).map((cit) => (
                              <button
                                key={cit.citation_id}
                                type="button"
                                onClick={() => onSelectCitation(cit)}
                                className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] text-amber-300 hover:bg-amber-500/20"
                              >
                                p.{cit.page_number}: {cit.quoted_text.slice(0, 32)}
                                {cit.quoted_text.length > 32 ? "..." : ""}
                              </button>
                            ))}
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
      </div>
    </section>
  );
}
