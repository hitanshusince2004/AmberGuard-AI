import { useMemo, useState } from "react";
import type {
  EvidenceCitation,
  RequirementClassification,
  TechnicalComplianceReport,
  TechnicalRequirementCheck,
} from "../types/procurement";

interface TechnicalComplianceMatrixProps {
  report: TechnicalComplianceReport;
  onSelectCitation: (citation: EvidenceCitation) => void;
}

type FilterMode = "ALL" | "COMPLIANT" | "NON_COMPLIANT" | "MISSING" | "UNCERTAIN";

function ClassificationBadge({
  classification,
}: {
  classification: RequirementClassification;
}) {
  const styles: Record<RequirementClassification, string> = {
    COMPLIANT: "bg-emerald-500/20 text-emerald-300 ring-emerald-500/35",
    NON_COMPLIANT: "bg-rose-500/20 text-rose-300 ring-rose-500/40",
    MISSING: "bg-slate-700/70 text-slate-300 ring-slate-600",
    CONFLICTING: "bg-rose-600/25 text-rose-200 ring-rose-500/50",
    UNCERTAIN: "bg-amber-500/20 text-amber-300 ring-amber-500/40",
    UNKNOWN: "bg-slate-700/70 text-slate-300 ring-slate-600",
  };
  return (
    <span
      className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${styles[classification]}`}
    >
      {classification}
    </span>
  );
}

function matchesFilter(check: TechnicalRequirementCheck, filter: FilterMode): boolean {
  if (filter === "ALL") return true;
  if (filter === "UNCERTAIN") {
    return (
      check.classification === "UNCERTAIN" ||
      check.classification === "CONFLICTING" ||
      check.classification === "UNKNOWN"
    );
  }
  return check.classification === filter;
}

export function TechnicalComplianceMatrix({
  report,
  onSelectCitation,
}: TechnicalComplianceMatrixProps) {
  const [filter, setFilter] = useState<FilterMode>("ALL");

  const filteredRequirements = useMemo(() => {
    if (filter === "ALL") return report.requirements;
    return report.requirements.filter((req) =>
      report.vendors.some((v) => {
        const chk = v.checks.find((c) => c.requirement_id === req.requirement_id);
        return chk ? matchesFilter(chk, filter) : false;
      })
    );
  }, [report, filter]);

  return (
    <section className="space-y-6">
      {/* Vendor Gate Cards */}
      <div className="grid gap-4 md:grid-cols-3">
        {report.vendors.map((v) => {
          const unverified =
            v.mandatory_missing + v.mandatory_conflicting + v.mandatory_uncertain;
          return (
            <div
              key={v.vendor_id}
              className={`rounded-xl border p-5 ${
                v.eligibility_status === "ELIGIBLE"
                  ? "border-emerald-500/35 bg-slate-900/70"
                  : v.eligibility_status === "DISQUALIFIED_MANDATORY_FAILURE"
                  ? "border-rose-500/40 bg-slate-900/70"
                  : "border-amber-500/40 bg-slate-900/70"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-white">{v.vendor_name}</div>
                  <div className="text-xs text-slate-400">
                    {v.vendor_id} • {v.submittal_filename}
                  </div>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                    v.eligibility_status === "ELIGIBLE"
                      ? "bg-emerald-500/20 text-emerald-300"
                      : v.eligibility_status === "DISQUALIFIED_MANDATORY_FAILURE"
                      ? "bg-rose-500/20 text-rose-300"
                      : "bg-amber-500/20 text-amber-300"
                  }`}
                >
                  {v.eligibility_status === "ELIGIBLE"
                    ? "ELIGIBLE"
                    : v.eligibility_status === "DISQUALIFIED_MANDATORY_FAILURE"
                    ? "DISQUALIFIED"
                    : "BLOCKED (UNVERIFIED)"}
                </span>
              </div>

              <div className="mt-4 grid grid-cols-4 gap-2 text-center text-xs">
                <div className="rounded-lg bg-slate-950/70 p-2">
                  <div className="text-emerald-300 font-bold">{v.mandatory_passed}</div>
                  <div className="text-[10px] text-slate-400">Passed</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-2">
                  <div className="text-rose-300 font-bold">{v.mandatory_failed}</div>
                  <div className="text-[10px] text-slate-400">Failed</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-2">
                  <div className="text-slate-300 font-bold">{v.mandatory_missing}</div>
                  <div className="text-[10px] text-slate-400">Missing</div>
                </div>
                <div className="rounded-lg bg-slate-950/70 p-2">
                  <div className="text-amber-300 font-bold">
                    {v.mandatory_conflicting + v.mandatory_uncertain}
                  </div>
                  <div className="text-[10px] text-slate-400">Uncertain</div>
                </div>
              </div>

              <div className="mt-3 flex items-center justify-between text-xs text-slate-400">
                <span>
                  Auto-Recommend:{" "}
                  <strong
                    className={
                      v.auto_recommendation_blocked ? "text-rose-300" : "text-emerald-300"
                    }
                  >
                    {v.auto_recommendation_blocked ? "BLOCKED" : "ALLOWED"}
                  </strong>
                </span>
                <span>Confidence: {Math.round(v.confidence.score * 100)}%</span>
              </div>

              {unverified > 0 && v.mandatory_failed === 0 && (
                <p className="mt-2 text-[11px] text-amber-200">
                  Blocked: {unverified} mandatory spec(s) unverified/missing.
                </p>
              )}
            </div>
          );
        })}
      </div>

      {/* Side-by-Side Specification Comparison Matrix */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-white">
              Side-by-Side Specification Comparison Matrix
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Deterministic engineering unit normalization &amp; RFQ compliance comparison.
              Default state is UNKNOWN; missing specifications never auto-pass.
            </p>
          </div>

          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ["ALL", "All"],
                ["COMPLIANT", "Passed"],
                ["NON_COMPLIANT", "Failed"],
                ["MISSING", "Missing"],
                ["UNCERTAIN", "Uncertain / Conflicting"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setFilter(key)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  filter === key
                    ? "bg-amber-500 text-slate-950"
                    : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[960px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 uppercase">
                <th className="w-64 py-3 pr-4">RFQ Specification</th>
                {report.vendors.map((v) => (
                  <th key={v.vendor_id} className="px-3 py-3">
                    <div className="text-white">{v.vendor_name}</div>
                    <div className="text-[10px] font-normal text-slate-400">
                      {v.vendor_id}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {filteredRequirements.map((req) => (
                <tr key={req.requirement_id} className="align-top hover:bg-slate-800/25">
                  <td className="py-3.5 pr-4">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono font-semibold text-amber-300">
                        {req.requirement_id}
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          req.is_mandatory
                            ? "bg-rose-500/20 text-rose-200"
                            : "bg-slate-800 text-slate-300"
                        }`}
                      >
                        {req.is_mandatory ? "MANDATORY" : "PREFERRED"}
                      </span>
                    </div>
                    <div className="mt-1 font-medium text-white">{req.title}</div>
                    <div className="mt-0.5 text-slate-300">{req.specification_text}</div>
                    {req.normalized_expected?.normalized_label && (
                      <div className="mt-1 font-mono text-[10px] text-slate-400">
                        Normalized: {req.normalized_expected.normalized_label}
                      </div>
                    )}
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {req.source_citations.map((cit) => (
                        <button
                          key={cit.citation_id}
                          type="button"
                          onClick={() => onSelectCitation(cit)}
                          className="rounded border border-slate-700 bg-slate-950 px-1.5 py-0.5 text-[10px] text-amber-300 hover:border-amber-500/50"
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
                        <td key={v.vendor_id} className="px-3 py-3.5 text-slate-500">
                          UNKNOWN
                        </td>
                      );
                    }
                    return (
                      <td key={v.vendor_id} className="px-3 py-3.5">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <ClassificationBadge classification={chk.classification} />
                          {chk.compliance_state === "UNKNOWN" && (
                            <span className="text-[10px] font-mono text-slate-400">
                              (state: UNKNOWN)
                            </span>
                          )}
                          {chk.compliance_state === "PARTIAL" && (
                            <span className="text-[10px] font-mono text-amber-300">
                              (PARTIAL)
                            </span>
                          )}
                        </div>

                        <div className="mt-1.5 font-medium text-slate-200">
                          {chk.proposed_raw || (
                            <span className="italic text-slate-500">
                              Not provided in submittal
                            </span>
                          )}
                        </div>
                        {chk.normalized_proposed?.normalized_label && (
                          <div className="mt-0.5 font-mono text-[10px] text-sky-300">
                            Normalized: {chk.normalized_proposed.normalized_label}
                          </div>
                        )}
                        <p className="mt-1 text-[11px] leading-snug text-slate-400">
                          {chk.explanation}
                        </p>

                        {chk.vendor_citations.length > 0 && (
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {chk.vendor_citations.slice(0, 2).map((cit) => (
                              <button
                                key={cit.citation_id}
                                type="button"
                                onClick={() => onSelectCitation(cit)}
                                className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-300 hover:bg-amber-500/20"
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
        </div>
      </div>
    </section>
  );
}
