import { FormEvent, useState } from "react";
import type {
  DocumentRecord,
  EvidenceCitation,
  HumanReviewAction,
  HumanReviewDecisionRecord,
  HumanReviewQueueItem,
  HumanReviewSubmissionRequest,
  RiskSeverity,
} from "../types/procurement";

interface HumanReviewPanelProps {
  queue: HumanReviewQueueItem[];
  reviews: HumanReviewDecisionRecord[];
  documents: DocumentRecord[];
  submitting: boolean;
  reviewError: string | null;
  reviewNotice: string | null;
  onSubmitReview: (submission: HumanReviewSubmissionRequest) => Promise<void>;
  onSelectCitation: (citation: EvidenceCitation) => void;
}

function severityBadge(sev: RiskSeverity): string {
  switch (sev) {
    case "CRITICAL":
      return "bg-rose-600/25 text-rose-200 ring-rose-500/50";
    case "HIGH":
      return "bg-rose-500/20 text-rose-300 ring-rose-500/40";
    case "MEDIUM":
      return "bg-amber-500/20 text-amber-300 ring-amber-500/40";
    default:
      return "bg-slate-700/60 text-slate-300 ring-slate-600";
  }
}

export function HumanReviewPanel({
  queue,
  reviews,
  documents,
  submitting,
  reviewError,
  reviewNotice,
  onSubmitReview,
  onSelectCitation,
}: HumanReviewPanelProps) {
  const [selectedItem, setSelectedItem] = useState<HumanReviewQueueItem | null>(
    queue[0] ?? null
  );
  const [reviewerName, setReviewerName] = useState("Lead Procurement Engineer");
  const [reviewerRole, setReviewerRole] = useState("Principal Reviewer");
  const [decisionAction, setDecisionAction] =
    useState<HumanReviewAction>("VERIFY_CORRECTION");
  const [correctedValue, setCorrectedValue] = useState("");
  const [correctedNumeric, setCorrectedNumeric] = useState("");
  const [supportingDocId, setSupportingDocId] = useState("");
  const [supportingPage, setSupportingPage] = useState("1");
  const [supportingQuote, setSupportingQuote] = useState("");
  const [reason, setReason] = useState("");

  const activeSelectedItem =
    (selectedItem &&
      queue.find((q) => q.queue_item_id === selectedItem.queue_item_id)) ??
    queue[0] ??
    null;

  function selectQueueItem(item: HumanReviewQueueItem) {
    setSelectedItem(item);
    setCorrectedValue("");
    setCorrectedNumeric("");
    setReason("");
    setDecisionAction(item.mandatory_non_overridable ? "CONFIRM_REJECT" : "VERIFY_CORRECTION");
    const firstCit = item.citations[0];
    if (firstCit) {
      setSupportingDocId(firstCit.document_id);
      setSupportingPage(String(firstCit.page_number));
      setSupportingQuote(firstCit.quoted_text);
    } else {
      setSupportingDocId(documents[0]?.document_id ?? "");
      setSupportingPage("1");
      setSupportingQuote("");
    }
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!activeSelectedItem) return;

    const numericParsed =
      correctedNumeric.trim() !== "" && Number.isFinite(Number(correctedNumeric))
        ? Number(correctedNumeric)
        : null;

    await onSubmitReview({
      vendor_id: activeSelectedItem.vendor_id,
      target_type: activeSelectedItem.target_type,
      target_key: activeSelectedItem.target_key,
      decision_action: decisionAction,
      reviewer_name: reviewerName.trim(),
      reviewer_role: reviewerRole.trim(),
      corrected_value: correctedValue.trim() || null,
      corrected_numeric_value: numericParsed,
      currency: "USD",
      reason: reason.trim(),
      supporting_document_id: supportingDocId || null,
      supporting_page_number: Number(supportingPage) || 1,
      supporting_quote: supportingQuote.trim() || null,
      recalculate: true,
    });
  }

  return (
    <section className="space-y-6">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Queue List */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-white">
                Human Review &amp; Trustworthiness Queue ({queue.length})
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                Uncertain, missing, or conflicting facts require verified evidence before
                affecting totals. Failed mandatory requirements are locked against arbitrary
                approval.
              </p>
            </div>
          </div>

          {queue.length === 0 ? (
            <div className="mt-4 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-200">
              No pending human review alerts across Bid, Technical, Schedule, or Decision
              agents.
            </div>
          ) : (
            <div className="mt-4 max-h-[540px] space-y-3 overflow-y-auto pr-1">
              {queue.map((item) => {
                const isSelected = activeSelectedItem?.queue_item_id === item.queue_item_id;
                return (
                  <div
                    key={item.queue_item_id}
                    className={`rounded-lg border p-3.5 text-xs transition ${
                      isSelected
                        ? "border-amber-400 bg-slate-950"
                        : "border-slate-800 bg-slate-950/65 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-amber-300">
                          {item.source_agent}
                        </span>
                        <span className="font-semibold text-white">
                          {item.vendor_name} ({item.vendor_id})
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${severityBadge(
                            item.severity
                          )}`}
                        >
                          {item.severity}
                        </span>
                        <span
                          className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                            item.review_status === "RESOLVED_VERIFIED"
                              ? "bg-emerald-500/20 text-emerald-300"
                              : item.review_status === "BLOCKED_MANDATORY"
                              ? "bg-rose-600/25 text-rose-200"
                              : item.review_status === "REJECTED_BY_REVIEWER"
                              ? "bg-rose-500/20 text-rose-300"
                              : "bg-slate-800 text-amber-300"
                          }`}
                        >
                          {item.review_status}
                        </span>
                      </div>
                    </div>

                    <div className="mt-1.5 font-semibold text-slate-100">{item.title}</div>
                    <p className="mt-1 text-slate-300">{item.reason}</p>
                    <div className="mt-1 text-[11px] text-slate-400">
                      Original Value:{" "}
                      <span className="font-mono text-slate-200">
                        {item.original_extracted_value || "N/A"}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap gap-1.5">
                        {item.citations.map((cit) => (
                          <button
                            key={cit.citation_id}
                            type="button"
                            onClick={() => onSelectCitation(cit)}
                            className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300 hover:bg-amber-500/20"
                          >
                            {cit.document_name} p.{cit.page_number}
                          </button>
                        ))}
                      </div>

                      <button
                        type="button"
                        onClick={() => selectQueueItem(item)}
                        className="rounded-md bg-slate-800 px-2.5 py-1 text-[11px] font-semibold text-amber-300 ring-1 ring-amber-500/35 hover:bg-slate-700"
                      >
                        {item.mandatory_non_overridable ? "Inspect Lock" : "Review / Clarify"}
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Evidence-Backed Reviewer Form */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6 lg:col-span-5">
          <h3 className="text-base font-semibold text-white">
            Reviewer Verification &amp; Recalculation
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Preserves original extracted values in an immutable audit log and recalculates
            affected specialist agents &amp; Decision Engine automatically.
          </p>

          {!activeSelectedItem ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-700 p-6 text-center text-xs text-slate-400">
              Select an item from the Human Review Queue to record a verified clarification or
              rejection.
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-4 space-y-3 text-xs">
              <div className="rounded-lg border border-slate-800 bg-slate-950/75 p-3">
                <div className="font-semibold text-amber-300">
                  Target: {activeSelectedItem.vendor_name} • {activeSelectedItem.target_type}
                </div>
                <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                  Key: {activeSelectedItem.target_key} | Orig:{" "}
                  {activeSelectedItem.original_extracted_value || "MISSING"}
                </div>
                {activeSelectedItem.mandatory_non_overridable && (
                  <div className="mt-2 rounded bg-rose-500/15 px-2 py-1 text-[11px] font-semibold text-rose-200">
                    Policy Guard: Mandatory requirement failed. Arbitrary override is blocked;
                    only submitting a new compliant document revision can clear this gate.
                  </div>
                )}
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                <div>
                  <label className="block text-[11px] text-slate-300">Reviewer Name</label>
                  <input
                    type="text"
                    required
                    value={reviewerName}
                    onChange={(e) => setReviewerName(e.target.value)}
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-300">Reviewer Role</label>
                  <input
                    type="text"
                    required
                    value={reviewerRole}
                    onChange={(e) => setReviewerRole(e.target.value)}
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] text-slate-300">Review Action</label>
                <select
                  value={decisionAction}
                  onChange={(e) =>
                    setDecisionAction(e.target.value as HumanReviewAction)
                  }
                  className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                >
                    <option value="VERIFY_CORRECTION">
                      VERIFY_CORRECTION (Evidence-Backed)
                    </option>
                    <option value="CONFIRM_HOLD">CONFIRM_HOLD (Pending Vendor RFI)</option>
                    <option value="CONFIRM_REJECT">CONFIRM_REJECT (Disqualify Vendor)</option>
                    <option value="APPROVE_OVERRIDE">
                      APPROVE_OVERRIDE (Test Policy Block)
                    </option>
                  </select>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-2">
                <div>
                  <label className="block text-[11px] text-slate-300">
                    Corrected Text Value (for Tech Specs)
                  </label>
                  <input
                    type="text"
                    value={correctedValue}
                    onChange={(e) => setCorrectedValue(e.target.value)}
                    placeholder="e.g. 50 kA / Type 2B"
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-300">
                    Numeric USD or Calendar Days
                  </label>
                  <input
                    type="number"
                    min={0}
                    step="any"
                    value={correctedNumeric}
                    onChange={(e) => setCorrectedNumeric(e.target.value)}
                    placeholder="e.g. 32000 USD or 140 days"
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-white focus:border-amber-400 focus:outline-none"
                  />
                </div>
              </div>

              <div className="grid gap-2.5 sm:grid-cols-3">
                <div className="sm:col-span-2">
                  <label className="block text-[11px] text-slate-300">
                    Supporting Document (for Citation Verification)
                  </label>
                  <select
                    value={supportingDocId}
                    onChange={(e) => setSupportingDocId(e.target.value)}
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                  >
                    <option value="">None (external RFI clarification)</option>
                    {documents.map((d) => (
                      <option key={d.document_id} value={d.document_id}>
                        {d.sanitized_filename} (v{d.document_version ?? 1})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-300">Page #</label>
                  <input
                    type="number"
                    min={1}
                    value={supportingPage}
                    onChange={(e) => setSupportingPage(e.target.value)}
                    className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-white focus:border-amber-400 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] text-slate-300">
                  Exact Supporting Quote (verified against uploaded document)
                </label>
                <input
                  type="text"
                  value={supportingQuote}
                  onChange={(e) => setSupportingQuote(e.target.value)}
                  placeholder="Verbatim snippet from uploaded addendum / quotation / submittal"
                  className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-[11px] text-slate-300">
                  Documented Engineering Reason
                </label>
                <textarea
                  rows={2}
                  required
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Explain source of correction or justification (min 5 characters)..."
                  className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-white focus:border-amber-400 focus:outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={submitting || reason.trim().length < 5}
                className="w-full rounded-lg bg-amber-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-amber-400 disabled:opacity-50"
              >
                {submitting
                  ? "Verifying Evidence & Recalculating..."
                  : "Record Review & Recalculate Workflow"}
              </button>
            </form>
          )}

          {reviewError && (
            <div className="mt-3 rounded-lg border border-rose-500/45 bg-rose-500/15 p-3 text-xs text-rose-200">
              {reviewError}
            </div>
          )}
          {reviewNotice && (
            <div className="mt-3 rounded-lg border border-emerald-500/35 bg-emerald-500/10 p-3 text-xs text-emerald-200">
              {reviewNotice}
            </div>
          )}
        </div>
      </div>

      {/* Review Decision Audit History */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 className="text-base font-semibold text-white">
          Human Review Audit History ({reviews.length})
        </h3>
        {reviews.length === 0 ? (
          <div className="mt-3 text-xs text-slate-400">
            No human review submissions recorded yet for this project.
          </div>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[820px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 uppercase">
                  <th className="py-2 pr-3">Reviewer / Timestamp</th>
                  <th className="px-2 py-2">Vendor &amp; Target</th>
                  <th className="px-2 py-2">Original Preserved</th>
                  <th className="px-2 py-2">Submitted Correction</th>
                  <th className="px-2 py-2">Status &amp; Policy</th>
                  <th className="py-2 pl-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {reviews.map((rev) => (
                  <tr key={rev.review_id}>
                    <td className="py-2.5 pr-3 align-top">
                      <div className="font-semibold text-white">{rev.reviewer_name}</div>
                      <div className="font-mono text-[10px] text-slate-400">
                        {new Date(rev.created_at).toLocaleString()}
                      </div>
                    </td>
                    <td className="px-2 py-2.5 align-top font-mono text-[11px]">
                      <div className="text-amber-300">{rev.vendor_id}</div>
                      <div className="text-slate-400">
                        {rev.target_type} ({rev.target_key})
                      </div>
                    </td>
                    <td className="px-2 py-2.5 align-top font-mono text-[11px] text-slate-300">
                      {JSON.stringify(rev.original_value_json)}
                    </td>
                    <td className="px-2 py-2.5 align-top font-mono text-[11px] text-slate-200">
                      {JSON.stringify(rev.corrected_value_json)}
                    </td>
                    <td className="px-2 py-2.5 align-top">
                      <span
                        className={`inline-block rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                          rev.status === "APPLIED"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : rev.status === "REJECTED_POLICY_BLOCK"
                            ? "bg-rose-600/25 text-rose-200"
                            : "bg-amber-500/20 text-amber-300"
                        }`}
                      >
                        {rev.status}
                      </span>
                      {rev.policy_block_reason && (
                        <div className="mt-1 text-[10px] text-rose-300">
                          {rev.policy_block_reason}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 pl-2 align-top text-slate-300">{rev.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
