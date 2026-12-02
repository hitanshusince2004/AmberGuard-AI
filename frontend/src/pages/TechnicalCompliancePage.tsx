import { useMemo, useState } from "react";
import { resolveAtlasState } from "../lib/agents";
import type {
  TechnicalComplianceReport,
  TechnicalRequirementCheck,
} from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { AgentHeaderStrip } from "../components/mascots/AgentMascots";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper, Tabs } from "../components/ui/FormControls";
import { ComplianceIcon, PlayIcon } from "../components/ui/Icons";
import {
  ConfidenceMeter,
  StatusBadge,
  toneForEpistemic,
} from "../components/ui/StatusBadge";

interface TechnicalCompliancePageProps {
  report: TechnicalComplianceReport | null;
  rfqCount: number;
  submittalCount: number;
  analyzing: boolean;
  onRunTechnicalAnalysis: () => Promise<void>;
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
}

type SpecFilter =
  | "ALL"
  | "COMPLIANT"
  | "NON_COMPLIANT"
  | "MISSING"
  | "UNCERTAIN"
  | "CONFLICTING";

function matchesFilter(check: TechnicalRequirementCheck, filter: SpecFilter): boolean {
  if (filter === "ALL") return true;
  if (filter === "UNCERTAIN") {
    return check.classification === "UNCERTAIN" || check.classification === "UNKNOWN";
  }
  return check.classification === filter;
}

export function TechnicalCompliancePage({
  report,
  rfqCount,
  submittalCount,
  analyzing,
  onRunTechnicalAnalysis,
  onInspectEvidence,
}: TechnicalCompliancePageProps) {
  const [filter, setFilter] = useState<SpecFilter>("ALL");

  const filteredRequirements = useMemo(() => {
    if (!report) return [];
    if (filter === "ALL") return report.requirements;
    return report.requirements.filter((req) =>
      report.vendors.some((v) => {
        const chk = v.checks.find((c) => c.requirement_id === req.requirement_id);
        return chk ? matchesFilter(chk, filter) : false;
      })
    );
  }, [report, filter]);

  const atlasState = resolveAtlasState(report, analyzing);

  if (!report) {
    return (
      <div className="space-y-5">
        <AgentHeaderStrip
          agent="atlas"
          state={atlasState}
          detail="Engineering auditor ready to normalize units and verify mandatory switchgear requirements."
          actions={
            <Button
              variant="blue"
              size="sm"
              loading={analyzing}
              disabled={rfqCount === 0 || submittalCount === 0}
              icon={<PlayIcon className="h-3.5 w-3.5" />}
              onClick={onRunTechnicalAnalysis}
            >
              Run Technical Compliance
            </Button>
          }
        />

        <EmptyState
          icon={<ComplianceIcon className="h-5 w-5" />}
          title="Technical Compliance has not been audited"
          description={
            rfqCount === 0 || submittalCount === 0
              ? "Upload an RFQ baseline and at least one vendor technical submittal (.pdf / .xlsx) to verify mandatory specifications."
              : `Detected ${rfqCount} RFQ baseline and ${submittalCount} technical submittal(s). Run Technical Compliance to normalize units and evaluate mandatory gates.`
          }
          action={
            <Button
              variant="blue"
              size="sm"
              loading={analyzing}
              disabled={rfqCount === 0 || submittalCount === 0}
              icon={<PlayIcon className="h-3.5 w-3.5" />}
              onClick={onRunTechnicalAnalysis}
            >
              Run Technical Compliance
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <AgentHeaderStrip
        agent="atlas"
        state={atlasState}
        runId={report.run_id}
        detail={
          report.rfq_filename
            ? `Evaluating ${report.vendors.length} submittal(s) against RFQ baseline: ${report.rfq_filename}`
            : `Evaluated ${report.vendors.length} technical submittal(s).`
        }
        actions={
          <Button
            variant="blue"
            size="sm"
            loading={analyzing}
            disabled={rfqCount === 0 || submittalCount === 0}
            icon={<PlayIcon className="h-3.5 w-3.5" />}
            onClick={onRunTechnicalAnalysis}
          >
            Re-Run Technical Compliance
          </Button>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="RFQ Specifications"
          value={report.requirements.length}
          hint={`${report.requirements.filter((r) => r.is_mandatory).length} mandatory gates`}
        />
        <StatTile
          label="Technically Eligible"
          value={`${report.eligible_vendor_ids.length} / ${report.vendors.length}`}
          tone={report.eligible_vendor_ids.length > 0 ? "emerald" : "rose"}
          hint="All mandatory requirements verified"
        />
        <StatTile
          label="Blocked / Disqualified"
          value={report.blocked_vendor_ids.length}
          tone={report.blocked_vendor_ids.length > 0 ? "rose" : "emerald"}
          hint="Mandatory gates cannot be price-overridden"
        />
        <StatTile
          label="Compliance Alerts"
          value={report.human_review_alerts.length}
          tone={report.human_review_alerts.length > 0 ? "amber" : "emerald"}
          hint="Missing, conflicting, or failed items"
        />
      </div>

      {/* Vendor Eligibility Cards */}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {report.vendors.map((v) => {
          const total = Math.max(1, v.checks.length);
          const cCount = v.checks.filter((c) => c.classification === "COMPLIANT").length;
          const fCount = v.checks.filter((c) => c.classification === "NON_COMPLIANT").length;
          const mCount = v.checks.filter((c) => c.classification === "MISSING").length;
          const uCount = Math.max(0, v.checks.length - cCount - fCount - mCount);

          return (
            <Card key={v.vendor_id}>
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="font-display truncate font-bold text-[var(--ag-ink)]">
                    {v.vendor_name}
                  </div>
                  <div className="truncate font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                    {v.vendor_id} • {v.submittal_filename}
                  </div>
                </div>
                <StatusBadge
                  dot
                  tone={toneForEpistemic(v.eligibility_status)}
                  label={
                    v.eligibility_status === "ELIGIBLE"
                      ? "ELIGIBLE"
                      : v.eligibility_status === "DISQUALIFIED_MANDATORY_FAILURE"
                      ? "DISQUALIFIED"
                      : "BLOCKED"
                  }
                />
              </div>

              <div className="mt-3">
                <div className="mb-1 flex justify-between text-[10px] font-bold text-[var(--ag-ink-muted)]">
                  <span>Requirement Coverage ({v.checks.length} total)</span>
                  <span className="font-mono">
                    {cCount} Pass / {fCount} Fail / {mCount + uCount} Unverified
                  </span>
                </div>
                <div className="flex h-3.5 w-full overflow-hidden rounded-full border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)]">
                  {cCount > 0 && (
                    <div className="bg-[#16A34A]" style={{ width: `${(cCount / total) * 100}%` }} />
                  )}
                  {fCount > 0 && (
                    <div className="bg-[#DC2626]" style={{ width: `${(fCount / total) * 100}%` }} />
                  )}
                  {mCount > 0 && (
                    <div className="bg-[#6F6C64]" style={{ width: `${(mCount / total) * 100}%` }} />
                  )}
                  {uCount > 0 && (
                    <div className="bg-[#FFCC00]" style={{ width: `${(uCount / total) * 100}%` }} />
                  )}
                </div>
              </div>

              <div className="mt-3 grid grid-cols-4 gap-1.5 text-center text-[11px]">
                <div className="ag-card-subtle p-2">
                  <div className="font-mono font-bold text-[var(--ag-emerald-text)]">
                    {v.mandatory_passed}
                  </div>
                  <div className="text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                    Mand Pass
                  </div>
                </div>
                <div className="ag-card-subtle p-2">
                  <div className="font-mono font-bold text-[var(--ag-rose-text)]">
                    {v.mandatory_failed}
                  </div>
                  <div className="text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                    Mand Fail
                  </div>
                </div>
                <div className="ag-card-subtle p-2">
                  <div className="font-mono font-bold text-[var(--ag-ink)]">
                    {v.mandatory_missing}
                  </div>
                  <div className="text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                    Missing
                  </div>
                </div>
                <div className="ag-card-subtle p-2">
                  <div className="font-mono font-bold text-[var(--ag-amber-text)]">
                    {v.mandatory_conflicting + v.mandatory_uncertain}
                  </div>
                  <div className="text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                    Uncertain
                  </div>
                </div>
              </div>

              <div className="mt-3 flex items-center justify-between border-t-2 border-[var(--ag-border)] pt-2.5 text-xs">
                <ConfidenceMeter score={v.confidence.score} />
                <span
                  className={`font-mono text-[11px] font-bold ${
                    v.auto_recommendation_blocked
                      ? "text-[var(--ag-rose-text)]"
                      : "text-[var(--ag-emerald-text)]"
                  }`}
                >
                  {v.auto_recommendation_blocked
                    ? "Gate Locked (Non-Overridable)"
                    : "Gate Open"}
                </span>
              </div>
            </Card>
          );
        })}
      </div>

      {/* Side-by-Side Technical Matrix */}
      <Card>
        <CardHeader
          eyebrow="Engineering Audit Matrix"
          title="Side-by-Side Technical Specification Comparison"
          subtitle="Default compliance state is strictly UNKNOWN; missing or conflicting specifications never auto-pass."
          actions={
            <Tabs
              value={filter}
              onChange={setFilter}
              ariaLabel="Filter technical requirements"
              options={[
                { key: "ALL", label: "All", count: report.requirements.length },
                { key: "COMPLIANT", label: "Compliant" },
                { key: "NON_COMPLIANT", label: "Failed" },
                { key: "MISSING", label: "Missing" },
                { key: "CONFLICTING", label: "Conflicting" },
                { key: "UNCERTAIN", label: "Uncertain" },
              ]}
            />
          }
        />

        <DataTableWrapper className="mt-4">
          <table className="w-full min-w-[960px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                <th className="w-72 px-3 py-2.5">RFQ Requirement</th>
                {report.vendors.map((v) => (
                  <th key={v.vendor_id} className="px-3 py-2.5">
                    <div className="font-display text-[var(--ag-ink)]">{v.vendor_name}</div>
                    <div className="font-mono text-[10px] font-normal text-[var(--ag-ink-subtle)]">
                      {v.vendor_id}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--ag-border-soft)]">
              {filteredRequirements.map((req) => (
                <tr key={req.requirement_id} className="align-top hover:bg-[var(--ag-surface-muted)]/50">
                  <td className="px-3 py-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono font-bold text-[#2563A6]">
                        {req.requirement_id}
                      </span>
                      <StatusBadge
                        tone={req.is_mandatory ? "rose" : "slate"}
                        label={req.is_mandatory ? "MANDATORY" : "OPTIONAL"}
                      />
                    </div>
                    <div className="mt-1 font-bold text-[var(--ag-ink)]">{req.title}</div>
                    <div className="mt-0.5 text-[var(--ag-ink-muted)]">
                      {req.specification_text}
                    </div>
                    {req.normalized_expected?.normalized_label && (
                      <div className="mt-1 font-mono text-[10px] font-semibold text-[#2563A6]">
                        Canonical: {req.normalized_expected.normalized_label}
                      </div>
                    )}
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {req.source_citations.map((cit) => (
                        <button
                          key={cit.citation_id}
                          type="button"
                          onClick={() =>
                            onInspectEvidence({
                              citation: cit,
                              extractedValue: req.specification_text,
                              requirementContext: `${req.requirement_id} (${req.title})`,
                            })
                          }
                          className="ag-btn cursor-pointer rounded-md bg-[var(--ag-surface)] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[var(--ag-ink)]"
                        >
                          RFQ p.{cit.page_number}
                        </button>
                      ))}
                    </div>
                  </td>

                  {report.vendors.map((v) => {
                    const chk = v.checks.find(
                      (c) => c.requirement_id === req.requirement_id
                    );
                    if (!chk) {
                      return (
                        <td
                          key={v.vendor_id}
                          className="px-3 py-3 font-mono font-semibold text-[var(--ag-ink-subtle)]"
                        >
                          UNKNOWN
                        </td>
                      );
                    }
                    return (
                      <td key={v.vendor_id} className="px-3 py-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <StatusBadge
                            tone={toneForEpistemic(chk.classification)}
                            label={chk.classification}
                          />
                          {chk.compliance_state === "UNKNOWN" && (
                            <span className="font-mono text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                              state: UNKNOWN
                            </span>
                          )}
                        </div>

                        <div className="mt-1.5 font-bold text-[var(--ag-ink)]">
                          {chk.proposed_raw || (
                            <span className="italic font-medium text-[var(--ag-ink-subtle)]">
                              Not provided in submittal
                            </span>
                          )}
                        </div>
                        {chk.normalized_proposed?.normalized_label && (
                          <div className="mt-0.5 font-mono text-[10px] font-bold text-[#2563A6]">
                            Normalized: {chk.normalized_proposed.normalized_label}
                          </div>
                        )}
                        <p className="mt-1 text-[11px] leading-snug text-[var(--ag-ink-muted)]">
                          {chk.explanation}
                        </p>

                        {chk.vendor_citations.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {chk.vendor_citations.slice(0, 2).map((cit) => (
                              <button
                                key={cit.citation_id}
                                type="button"
                                onClick={() =>
                                  onInspectEvidence({
                                    citation: cit,
                                    extractedValue: chk.proposed_raw || "MISSING",
                                    requirementContext: `${req.requirement_id}: ${req.title}`,
                                    confidenceScore: chk.confidence.score,
                                  })
                                }
                                className="ag-btn cursor-pointer rounded-md bg-[#FFCC00] px-1.5 py-0.5 font-mono text-[10px] font-bold text-[#202020]"
                              >
                                Submittal p.{cit.page_number}
                              </button>
                            ))}
                          </div>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </DataTableWrapper>
      </Card>
    </div>
  );
}
