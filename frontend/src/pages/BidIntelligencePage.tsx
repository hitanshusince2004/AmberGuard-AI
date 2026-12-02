import { Fragment, useMemo, useState } from "react";
import type {
  BidIntelligenceReport,
  DocumentRecord,
} from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper, Tabs } from "../components/ui/FormControls";
import { BidIcon, PlayIcon } from "../components/ui/Icons";
import {
  ConfidenceMeter,
  StatusBadge,
  toneForEpistemic,
  toneForSeverity,
} from "../components/ui/StatusBadge";

interface BidIntelligencePageProps {
  report: BidIntelligenceReport | null;
  quotationCount: number;
  documents: DocumentRecord[];
  analyzing: boolean;
  onRunBidAnalysis: () => Promise<void>;
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
}

function moneyFmt(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "MISSING";
  return `${currency} ${val.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function BidIntelligencePage({
  report,
  quotationCount,
  analyzing,
  onRunBidAnalysis,
  onInspectEvidence,
}: BidIntelligencePageProps) {
  const [expandedVendorId, setExpandedVendorId] = useState<string | null>(
    report?.vendors[0]?.vendor_id ?? null
  );
  const [detailTab, setDetailTab] = useState<"boq" | "terms">("boq");

  const hiddenCosts = useMemo(
    () =>
      report?.vendors.flatMap((v) =>
        v.hidden_costs.map((hc) => ({ vendor: v, item: hc }))
      ) ?? [],
    [report]
  );

  const conflicts = useMemo(
    () =>
      report?.vendors.flatMap((v) =>
        v.conflicts.map((cf) => ({ vendor: v, conflict: cf }))
      ) ?? [],
    [report]
  );

  if (!report) {
    return (
      <EmptyState
        icon={<BidIcon className="h-5 w-5" />}
        title="Bid Intelligence has not been executed"
        description={
          quotationCount === 0
            ? "Upload at least one vendor quotation (.pdf, .xlsx, or .csv) in Documents before running Bid Intelligence."
            : `Detected ${quotationCount} quotation document(s). Run Bid Intelligence to extract line items, detect hidden exclusions, and calculate normalized landed costs.`
        }
        action={
          <Button
            variant="primary"
            size="sm"
            loading={analyzing}
            disabled={quotationCount === 0}
            icon={<PlayIcon className="h-3.5 w-3.5" />}
            onClick={onRunBidAnalysis}
          >
            Run Bid Analysis
          </Button>
        }
      />
    );
  }

  const maxChartVal = Math.max(
    1,
    ...report.vendors.map((v) =>
      Math.max(
        v.normalized_total_known_and_estimated ?? 0,
        v.quoted_headline_total ?? 0,
        (v.normalized_total_known_and_estimated ?? 0) + v.optional_adders_total
      )
    )
  );

  const lowestHeadlineVendor = report.vendors.find(
    (v) => v.vendor_id === report.lowest_headline_vendor_id
  );
  const lowestNormVendor = report.vendors.find(
    (v) => v.vendor_id === report.lowest_normalized_vendor_id
  );

  return (
    <div className="space-y-5">
      {/* Action & Summary Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
          <span>Run ID:</span>
          <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-200">
            {report.run_id}
          </span>
          {report.rfq_baseline && (
            <span>• Baseline: {report.rfq_baseline.rfq_filename}</span>
          )}
        </div>

        <Button
          variant="primary"
          size="sm"
          loading={analyzing}
          disabled={quotationCount === 0}
          icon={<PlayIcon className="h-3.5 w-3.5" />}
          onClick={onRunBidAnalysis}
        >
          Re-Run Bid Analysis
        </Button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Quotations Analyzed"
          value={report.vendors.length}
          hint={report.agent_result.summary}
        />
        <StatTile
          label="Lowest Headline Bid"
          value={
            lowestHeadlineVendor
              ? moneyFmt(lowestHeadlineVendor.quoted_headline_total, lowestHeadlineVendor.currency)
              : "MISSING"
          }
          hint={lowestHeadlineVendor?.vendor_name ?? "No headline found"}
        />
        <StatTile
          label="Lowest Normalized Total"
          value={
            lowestNormVendor
              ? moneyFmt(
                  lowestNormVendor.normalized_total_known_and_estimated,
                  lowestNormVendor.currency
                )
              : "MISSING"
          }
          tone="emerald"
          hint={lowestNormVendor?.vendor_name ?? "Unavailable"}
        />
        <StatTile
          label="Hidden Costs &amp; Conflicts"
          value={`${hiddenCosts.length} / ${conflicts.length}`}
          tone={hiddenCosts.length + conflicts.length > 0 ? "amber" : "emerald"}
          hint={`${report.human_review_alerts.length} review alert(s)`}
        />
      </div>

      {/* Base Price vs Normalized Cost Chart */}
      <Card>
        <CardHeader
          eyebrow="Cost Normalization"
          title="Base Price vs. Normalized Landed Cost Comparison"
          subtitle="Separates confirmed base scope, quantified commercial exclusions, optional adders, and unquantified UNKNOWN cost risks (missing prices never treated as $0)."
        />

        <div className="mt-4 space-y-3">
          <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-emerald-500" /> Confirmed Base
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-amber-500" /> Est. Adjustments
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-xs bg-sky-500/80" /> Optional Adders
            </span>
          </div>

          {report.vendors.map((v) => {
            const base = v.confirmed_base_cost ?? 0;
            const est = v.estimated_adjustments_total;
            const opt = v.optional_adders_total;
            const basePct = Math.min(100, (base / maxChartVal) * 100);
            const estPct = Math.min(100 - basePct, (est / maxChartVal) * 100);
            const optPct = Math.min(100 - basePct - estPct, (opt / maxChartVal) * 100);

            return (
              <div
                key={v.vendor_id}
                className="rounded-xl border border-slate-800/80 bg-[#090d16] p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-white">{v.vendor_name}</span>
                    <span className="font-mono text-[11px] text-slate-500">{v.vendor_id}</span>
                    {v.vendor_id === report.lowest_normalized_vendor_id && (
                      <StatusBadge tone="emerald" label="Lowest Normalized" />
                    )}
                    <StatusBadge
                      tone={toneForEpistemic(v.cost_completeness_status)}
                      label={v.cost_completeness_status}
                    />
                  </div>
                  <div className="font-mono text-xs font-semibold text-white tabular-nums">
                    {v.normalized_total_known_and_estimated !== null &&
                    v.normalized_total_known_and_estimated !== undefined
                      ? moneyFmt(v.normalized_total_known_and_estimated, v.currency)
                      : "MISSING"}
                    {v.unknown_cost_item_count > 0 && (
                      <span className="ml-2 text-rose-300">
                        (+{v.unknown_cost_item_count} UNKNOWN)
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-2.5 flex h-3 w-full overflow-hidden rounded-full bg-slate-900">
                  {basePct > 0 && (
                    <div className="bg-emerald-500" style={{ width: `${basePct}%` }} />
                  )}
                  {estPct > 0 && (
                    <div className="bg-amber-500" style={{ width: `${estPct}%` }} />
                  )}
                  {optPct > 0 && (
                    <div className="bg-sky-500/80" style={{ width: `${optPct}%` }} />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* Vendor Comparison Matrix + Expandable BOQ Comparison */}
      <Card>
        <CardHeader
          eyebrow="Commercial Comparison Matrix"
          title="Vendor Pricing, Terms &amp; BOQ Completeness"
          subtitle="Expand any vendor row to compare BOQ line items, confirmed inclusions, exclusions, and source citations."
        />

        <DataTableWrapper className="mt-4">
          <table className="w-full min-w-[960px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-[#0b101b] text-[11px] text-slate-400 uppercase">
                <th className="px-3 py-2.5">Vendor</th>
                <th className="px-3 py-2.5">Quoted Headline</th>
                <th className="px-3 py-2.5">Confirmed Base</th>
                <th className="px-3 py-2.5">Est. Adjustments</th>
                <th className="px-3 py-2.5">Normalized Total</th>
                <th className="px-3 py-2.5">Unknown</th>
                <th className="px-3 py-2.5">Terms &amp; Warranty</th>
                <th className="px-3 py-2.5">Evidence</th>
                <th className="px-3 py-2.5 text-right">BOQ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {report.vendors.map((v) => {
                const isExpanded = expandedVendorId === v.vendor_id;
                return (
                  <Fragment key={v.vendor_id}>
                    <tr className="hover:bg-slate-800/30">
                      <td className="px-3 py-3 align-top">
                        <div className="font-semibold text-white">{v.vendor_name}</div>
                        <div className="font-mono text-[11px] text-slate-400">
                          {v.vendor_id} • {v.quotation_filename}
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top font-mono text-slate-200 tabular-nums">
                        {moneyFmt(v.quoted_headline_total, v.currency)}
                        {v.arithmetic_consistent === false && (
                          <div className="mt-0.5 text-[10px] text-rose-300">
                            Arithmetic delta: {v.arithmetic_delta?.toLocaleString()}
                          </div>
                        )}
                      </td>

                      <td className="px-3 py-3 align-top font-mono text-emerald-300 tabular-nums">
                        {moneyFmt(v.confirmed_base_cost, v.currency)}
                      </td>

                      <td className="px-3 py-3 align-top font-mono text-amber-300 tabular-nums">
                        +{moneyFmt(v.estimated_adjustments_total, v.currency)}
                        {v.optional_adders_total > 0 && (
                          <div className="mt-0.5 text-[10px] text-sky-300">
                            Opt excl: +{moneyFmt(v.optional_adders_total, v.currency)}
                          </div>
                        )}
                      </td>

                      <td className="px-3 py-3 align-top font-mono font-semibold text-white tabular-nums">
                        <div>{moneyFmt(v.normalized_total_known_and_estimated, v.currency)}</div>
                        <div className="mt-1">
                          <StatusBadge
                            tone={toneForEpistemic(v.cost_completeness_status)}
                            label={v.cost_completeness_status}
                          />
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top">
                        <StatusBadge
                          tone={v.unknown_cost_item_count > 0 ? "rose" : "slate"}
                          label={`${v.unknown_cost_item_count} item(s)`}
                        />
                      </td>

                      <td className="px-3 py-3 align-top text-slate-300">
                        <div>
                          <span className="text-slate-500">Incoterms:</span>{" "}
                          {v.incoterms || "MISSING"}
                        </div>
                        <div>
                          <span className="text-slate-500">Warranty:</span>{" "}
                          {v.warranty_months !== null && v.warranty_months !== undefined
                            ? `${v.warranty_months} mo`
                            : v.warranty_status}
                        </div>
                        <div>
                          <span className="text-slate-500">Payment:</span>{" "}
                          {v.payment_terms || "MISSING"}
                        </div>
                      </td>

                      <td className="px-3 py-3 align-top">
                        <ConfidenceMeter score={v.confidence.score} />
                      </td>

                      <td className="px-3 py-3 text-right align-top">
                        <Button
                          variant="secondary"
                          size="xs"
                          onClick={() =>
                            setExpandedVendorId(isExpanded ? null : v.vendor_id)
                          }
                        >
                          {isExpanded ? "Hide" : "Inspect"}
                        </Button>
                      </td>
                    </tr>

                    {isExpanded && (
                      <tr>
                        <td colSpan={9} className="bg-[#090d16] p-4">
                          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-amber-300">
                              {v.vendor_name} — Detailed Line Comparison &amp; Scope Clauses
                            </span>
                            <Tabs
                              value={detailTab}
                              onChange={setDetailTab}
                              options={[
                                {
                                  key: "boq",
                                  label: "BOQ Matching",
                                  count: v.boq_comparison.length,
                                },
                                {
                                  key: "terms",
                                  label: "Inclusions & Exclusions",
                                  count: v.inclusions.length + v.exclusions.length,
                                },
                              ]}
                            />
                          </div>

                          {detailTab === "boq" ? (
                            v.boq_comparison.length > 0 ? (
                              <DataTableWrapper>
                                <table className="w-full border-collapse text-left text-xs">
                                  <thead>
                                    <tr className="border-b border-slate-800 bg-[#0b101b] text-slate-400">
                                      <th className="px-3 py-2">RFQ Line</th>
                                      <th className="px-3 py-2">RFQ Requirement</th>
                                      <th className="px-3 py-2">Vendor Proposal</th>
                                      <th className="px-3 py-2">Qty</th>
                                      <th className="px-3 py-2">Extended</th>
                                      <th className="px-3 py-2">Status</th>
                                      <th className="px-3 py-2">Citations</th>
                                    </tr>
                                  </thead>
                                  <tbody className="divide-y divide-slate-800/60">
                                    {v.boq_comparison.map((row) => (
                                      <tr key={row.rfq_line_number}>
                                        <td className="px-3 py-2 font-mono text-slate-300">
                                          {row.rfq_line_number}
                                        </td>
                                        <td className="px-3 py-2 text-slate-200">
                                          {row.rfq_description}
                                        </td>
                                        <td className="px-3 py-2 text-slate-300">
                                          {row.vendor_description || (
                                            <span className="text-rose-300">Omitted</span>
                                          )}
                                          {row.notes && (
                                            <div className="text-[11px] text-amber-300">
                                              {row.notes}
                                            </div>
                                          )}
                                        </td>
                                        <td className="px-3 py-2 font-mono text-slate-300 tabular-nums">
                                          {row.vendor_quantity ?? "—"} / {row.rfq_quantity ?? "—"}
                                        </td>
                                        <td className="px-3 py-2 font-mono text-slate-200 tabular-nums">
                                          {moneyFmt(row.vendor_extended_price, v.currency)}
                                        </td>
                                        <td className="px-3 py-2">
                                          <StatusBadge
                                            tone={toneForEpistemic(row.status)}
                                            label={row.status}
                                          />
                                        </td>
                                        <td className="px-3 py-2">
                                          <div className="flex flex-wrap gap-1">
                                            {row.citations.map((cit) => (
                                              <button
                                                key={cit.citation_id}
                                                type="button"
                                                onClick={() =>
                                                  onInspectEvidence({
                                                    citation: cit,
                                                    extractedValue: moneyFmt(
                                                      row.vendor_extended_price,
                                                      v.currency
                                                    ),
                                                    requirementContext: `BOQ Line ${row.rfq_line_number}: ${row.rfq_description}`,
                                                  })
                                                }
                                                className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 font-mono text-[10px] text-amber-300 hover:bg-amber-500/20"
                                              >
                                                p.{cit.page_number}
                                              </button>
                                            ))}
                                          </div>
                                        </td>
                                      </tr>
                                    ))}
                                  </tbody>
                                </table>
                              </DataTableWrapper>
                            ) : (
                              <div className="space-y-1.5 text-xs text-slate-300">
                                {v.line_items.map((li) => (
                                  <div
                                    key={li.line_number}
                                    className="flex items-center justify-between rounded-lg border border-slate-800 px-3 py-2"
                                  >
                                    <span>
                                      Line {li.line_number}: {li.description}
                                    </span>
                                    <span className="font-mono">
                                      {moneyFmt(li.extended_price, v.currency)}
                                    </span>
                                  </div>
                                ))}
                              </div>
                            )
                          ) : (
                            <div className="grid gap-4 md:grid-cols-2">
                              <div className="rounded-lg border border-slate-800 bg-[#0d1422] p-3">
                                <div className="text-xs font-semibold text-emerald-300">
                                  Confirmed Inclusions ({v.inclusions.length})
                                </div>
                                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                                  {v.inclusions.length ? (
                                    v.inclusions.map((inc, i) => <li key={i}>{inc}</li>)
                                  ) : (
                                    <li className="text-slate-500">None extracted</li>
                                  )}
                                </ul>
                              </div>
                              <div className="rounded-lg border border-slate-800 bg-[#0d1422] p-3">
                                <div className="text-xs font-semibold text-amber-300">
                                  Exclusions &amp; Clarifications ({v.exclusions.length})
                                </div>
                                <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                                  {v.exclusions.length ? (
                                    v.exclusions.map((exc, i) => <li key={i}>{exc}</li>)
                                  ) : (
                                    <li className="text-slate-500">None extracted</li>
                                  )}
                                </ul>
                              </div>
                            </div>
                          )}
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

      {/* Hidden Exclusions, Conflicts & Commercial Review Alerts */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <CardHeader
            eyebrow="Risk Detection"
            title={`Hidden Commercial Exclusions & Conflicts (${
              hiddenCosts.length + conflicts.length
            })`}
            subtitle="Pricing arithmetic discrepancies, warranty/payment-term gaps, and excluded scope items."
          />

          <div className="mt-4 space-y-2.5">
            {hiddenCosts.length === 0 && conflicts.length === 0 ? (
              <div className="rounded-lg border border-slate-800 bg-[#090d16] p-4 text-xs text-slate-400">
                No hidden commercial exclusions or term conflicts detected.
              </div>
            ) : (
              <>
                {conflicts.map(({ vendor, conflict }) => (
                  <div
                    key={`${vendor.vendor_id}-${conflict.conflict_id}`}
                    className="rounded-lg border border-rose-500/30 bg-rose-950/20 p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-rose-200">
                        {vendor.vendor_name} — {conflict.topic}
                      </span>
                      <StatusBadge
                        tone={toneForSeverity(conflict.severity)}
                        label={conflict.severity}
                      />
                    </div>
                    <p className="mt-1 text-slate-300">{conflict.summary}</p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {conflict.citations.map((cit) => (
                        <button
                          key={cit.citation_id}
                          type="button"
                          onClick={() =>
                            onInspectEvidence({
                              citation: cit,
                              requirementContext: conflict.topic,
                            })
                          }
                          className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] text-amber-300 hover:bg-amber-500/20"
                        >
                          Source p.{cit.page_number}
                        </button>
                      ))}
                    </div>
                  </div>
                ))}

                {hiddenCosts.map(({ vendor, item }) => (
                  <div
                    key={`${vendor.vendor_id}-${item.item_id}`}
                    className="rounded-lg border border-amber-500/25 bg-[#090d16] p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-white">
                        {vendor.vendor_name} — {item.title}
                      </span>
                      <StatusBadge
                        tone={toneForSeverity(item.severity)}
                        label={item.cost_classification}
                      />
                    </div>
                    <p className="mt-1 text-slate-300">{item.description}</p>
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-amber-300">
                        {item.estimated_amount !== null &&
                        item.estimated_amount !== undefined
                          ? moneyFmt(item.estimated_amount, item.currency)
                          : "UNKNOWN — Requires Vendor Pricing"}
                      </span>
                      <div className="flex flex-wrap gap-1">
                        {item.citations.map((cit) => (
                          <button
                            key={cit.citation_id}
                            type="button"
                            onClick={() =>
                              onInspectEvidence({
                                citation: cit,
                                extractedValue:
                                  item.estimated_amount !== null &&
                                  item.estimated_amount !== undefined
                                    ? moneyFmt(item.estimated_amount, item.currency)
                                    : "UNKNOWN",
                                requirementContext: item.title,
                              })
                            }
                            className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] text-amber-300 hover:bg-amber-500/20"
                          >
                            p.{cit.page_number}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                ))}
              </>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader
            eyebrow="Review Triggers"
            title={`Commercial Human Review Alerts (${report.human_review_alerts.length})`}
            subtitle="Items requiring commercial clarification before final award normalization."
          />

          <div className="mt-4 space-y-2.5">
            {report.human_review_alerts.length === 0 ? (
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-4 text-xs text-emerald-200">
                No commercial human review alerts raised.
              </div>
            ) : (
              report.human_review_alerts.map((alert) => (
                <div
                  key={alert.alert_id}
                  className="rounded-lg border border-slate-800 bg-[#090d16] p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-amber-300">
                      {alert.vendor_name} ({alert.vendor_id})
                    </span>
                    <StatusBadge
                      tone={toneForSeverity(alert.severity)}
                      label={alert.severity}
                    />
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
                          onClick={() =>
                            onInspectEvidence({
                              citation: cit,
                              requirementContext: alert.reason,
                            })
                          }
                          className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 font-mono text-[10px] text-amber-300 hover:bg-amber-500/20"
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
        </Card>
      </div>
    </div>
  );
}
