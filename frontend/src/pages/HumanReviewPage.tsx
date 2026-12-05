import { type FormEvent, useEffect, useMemo, useState } from "react";
import { formatReviewStatus } from "../lib/statusLabels";
import type {
  DocumentRecord,
  HumanReviewAction,
  HumanReviewDecisionRecord,
  HumanReviewQueueItem,
  HumanReviewSubmissionRequest,
  RiskSeverity,
} from "../types/procurement";
import type { EvidenceInspectionTarget } from "../components/EvidenceDrawer";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { AlertBanner, EmptyState, ErrorBanner } from "../components/ui/FeedbackStates";
import {
  DataTableWrapper,
  SelectInput,
  Tabs,
  TextareaInput,
  TextInput,
} from "../components/ui/FormControls";
import { ReviewIcon } from "../components/ui/Icons";
import { Tooltip } from "../components/ui/Overlays";
import {
  StatusBadge,
  toneForEpistemic,
  toneForSeverity,
} from "../components/ui/StatusBadge";

interface HumanReviewPageProps {
  queue: HumanReviewQueueItem[];
  reviews: HumanReviewDecisionRecord[];
  documents: DocumentRecord[];
  submitting: boolean;
  reviewError: string | null;
  reviewNotice: string | null;
  onSubmitReview: (submission: HumanReviewSubmissionRequest) => Promise<void>;
  onInspectEvidence: (target: EvidenceInspectionTarget) => void;
  publicDemoRestricted?: boolean;
}

type StatusFilter =
  | "ALL"
  | "OPEN"
  | "RESOLVED_VERIFIED"
  | "BLOCKED_MANDATORY"
  | "REJECTED_BY_REVIEWER";

export function HumanReviewPage({
  queue,
  reviews,
  documents,
  submitting,
  reviewError,
  reviewNotice,
  onSubmitReview,
  onInspectEvidence,
  publicDemoRestricted = false,
}: HumanReviewPageProps) {
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("ALL");
  const [severityFilter, setSeverityFilter] = useState<"ALL" | RiskSeverity>("ALL");
  const [vendorFilter, setVendorFilter] = useState<string>("ALL");

  const fallbackDocId = documents[0]?.document_id ?? "";
  const getDefaults = (item: HumanReviewQueueItem | null) => {
    const firstCit = item?.citations[0];
    return {
      decisionAction: (item?.mandatory_non_overridable
        ? "CONFIRM_REJECT"
        : "VERIFY_CORRECTION") as HumanReviewAction,
      supportingDocId: firstCit?.document_id ?? fallbackDocId,
      supportingPage: firstCit ? String(firstCit.page_number) : "1",
      supportingQuote: firstCit?.quoted_text ?? "",
    };
  };

  const initialItem = queue[0] ?? null;
  const initialDefaults = getDefaults(initialItem);

  const [selectedQueueId, setSelectedQueueId] = useState<string | null>(
    initialItem?.queue_item_id ?? null
  );
  const [reviewerName, setReviewerName] = useState("Principal Procurement Engineer");
  const [reviewerRole, setReviewerRole] = useState("Authorized Reviewer");
  const [decisionAction, setDecisionAction] = useState<HumanReviewAction>(
    initialDefaults.decisionAction
  );
  const [correctedValue, setCorrectedValue] = useState("");
  const [correctedNumeric, setCorrectedNumeric] = useState("");
  const [supportingDocId, setSupportingDocId] = useState(
    initialDefaults.supportingDocId
  );
  const [supportingPage, setSupportingPage] = useState(
    initialDefaults.supportingPage
  );
  const [supportingQuote, setSupportingQuote] = useState(
    initialDefaults.supportingQuote
  );
  const [reason, setReason] = useState("");

  const vendorsInQueue = useMemo(() => {
    const map = new Map<string, string>();
    queue.forEach((q) => map.set(q.vendor_id, q.vendor_name));
    return Array.from(map.entries());
  }, [queue]);

  const filteredQueue = useMemo(() => {
    return queue.filter((q) => {
      if (statusFilter !== "ALL" && q.review_status !== statusFilter) return false;
      if (severityFilter !== "ALL" && q.severity !== severityFilter) return false;
      if (vendorFilter !== "ALL" && q.vendor_id !== vendorFilter) return false;
      return true;
    });
  }, [queue, statusFilter, severityFilter, vendorFilter]);

  const activeItem =
    (selectedQueueId
      ? filteredQueue.find((q) => q.queue_item_id === selectedQueueId)
      : null) ??
    filteredQueue[0] ??
    null;

  function syncFormForItem(item: HumanReviewQueueItem | null) {
    const defaults = getDefaults(item);
    setCorrectedValue("");
    setCorrectedNumeric("");
    setReason("");
    setDecisionAction(defaults.decisionAction);
    setSupportingDocId(defaults.supportingDocId);
    setSupportingPage(defaults.supportingPage);
    setSupportingQuote(defaults.supportingQuote);
  }

  const activeQueueId = activeItem?.queue_item_id ?? null;

  useEffect(() => {
    setSelectedQueueId(activeQueueId);
    syncFormForItem(activeItem);
  }, [activeQueueId]);

  function handleSelectItem(item: HumanReviewQueueItem) {
    setSelectedQueueId(item.queue_item_id);
    syncFormForItem(item);
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!activeItem) return;

    const numericParsed =
      correctedNumeric.trim() !== "" && Number.isFinite(Number(correctedNumeric))
        ? Number(correctedNumeric)
        : null;

    await onSubmitReview({
      vendor_id: activeItem.vendor_id,
      target_type: activeItem.target_type,
      target_key: activeItem.target_key,
      decision_action:
        activeItem.mandatory_non_overridable && decisionAction === "VERIFY_CORRECTION"
          ? "CONFIRM_REJECT"
          : decisionAction,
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

  const openCount = queue.filter((q) => q.review_status === "OPEN").length;
  const resolvedCount = queue.filter((q) => q.review_status === "RESOLVED_VERIFIED").length;
  const lockedCount = queue.filter((q) => q.review_status === "BLOCKED_MANDATORY").length;

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Open Clarifications"
          value={openCount}
          tone={openCount > 0 ? "amber" : "emerald"}
          hint="Pending reviewer resolution"
        />
        <StatTile
          label="Verified Resolutions"
          value={resolvedCount}
          tone="emerald"
          hint="Evidence-backed & recalculated"
        />
        <StatTile
          label="Mandatory Locks"
          value={lockedCount}
          tone={lockedCount > 0 ? "rose" : "default"}
          hint="Non-overridable technical gates"
        />
        <StatTile
          label="Audit Decisions Logged"
          value={reviews.length}
          hint="Immutable reviewer ledger"
        />
      </div>

      {/* Filters & Split-Pane Review Inbox */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader
            eyebrow="Review Inbox"
            title={`Procurement Review Queue (${filteredQueue.length} of ${queue.length})`}
            subtitle="Filter by severity, vendor, or review status. Original extracted values remain preserved."
          />

          <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
            <Tabs
              value={statusFilter}
              onChange={setStatusFilter}
              options={[
                { key: "ALL", label: "All", count: queue.length },
                { key: "OPEN", label: "Open", count: openCount },
                { key: "RESOLVED_VERIFIED", label: "Resolved", count: resolvedCount },
                { key: "BLOCKED_MANDATORY", label: "Locked", count: lockedCount },
              ]}
            />

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter by severity"
                value={severityFilter}
                onChange={(e) =>
                  setSeverityFilter(e.target.value as "ALL" | RiskSeverity)
                }
                className="ag-input h-8 px-2.5 text-xs font-bold"
              >
                <option value="ALL">All Severities</option>
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>

              <select
                aria-label="Filter by vendor"
                value={vendorFilter}
                onChange={(e) => setVendorFilter(e.target.value)}
                className="ag-input h-8 px-2.5 text-xs font-bold"
              >
                <option value="ALL">All Vendors</option>
                {vendorsInQueue.map(([vid, vname]) => (
                  <option key={vid} value={vid}>
                    {vname} ({vid})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {filteredQueue.length === 0 ? (
            <div className="mt-4">
              <EmptyState
                icon={<ReviewIcon className="h-5 w-5" />}
                title="No matching review items"
                description={
                  queue.length === 0
                    ? "Run Complete Procurement Analysis to populate uncertain, missing, or conflicting review alerts."
                    : "Clear or adjust filters above to inspect other items in the inbox."
                }
              />
            </div>
          ) : (
            <div className="mt-4 space-y-2.5">
              {filteredQueue.map((item) => {
                const isSelected = activeItem?.queue_item_id === item.queue_item_id;
                return (
                  <div
                    key={item.queue_item_id}
                    className={`rounded-2xl border-2 border-[var(--ag-border)] p-3.5 text-xs transition-all ${
                      isSelected
                        ? "bg-[var(--ag-yellow-tint)] shadow-[var(--ag-shadow-sm)]"
                        : "bg-[var(--ag-surface-muted)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge tone="slate" label={item.source_agent} />
                        <span className="font-display font-bold text-[var(--ag-ink)]">
                          {item.vendor_name}
                        </span>
                        <span className="font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                          {item.vendor_id}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <StatusBadge
                          tone={toneForSeverity(item.severity)}
                          label={item.severity}
                        />
                        <Tooltip content={`Backend review status: ${item.review_status}`}>
                          <StatusBadge
                            dot
                            tone={toneForEpistemic(item.review_status)}
                            label={formatReviewStatus(item.review_status).label}
                          />
                        </Tooltip>
                      </div>
                    </div>

                    <div className="mt-1.5 font-bold text-[var(--ag-ink)]">{item.title}</div>
                    <p className="mt-1 text-[var(--ag-ink-muted)]">{item.reason}</p>
                    <div className="mt-1.5 text-[11px] font-semibold text-[var(--ag-ink-muted)]">
                      Original Extracted Value:{" "}
                      <span className="font-mono font-bold text-[var(--ag-ink)]">
                        {item.original_extracted_value || "MISSING"}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap gap-1">
                        {item.citations.map((cit) => (
                          <button
                            key={cit.citation_id}
                            type="button"
                            onClick={() =>
                              onInspectEvidence({
                                citation: cit,
                                extractedValue: item.original_extracted_value,
                                requirementContext: item.title,
                              })
                            }
                            className="ag-btn cursor-pointer rounded-md bg-[var(--ag-surface)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--ag-ink)]"
                          >
                            {cit.document_name} p.{cit.page_number}
                          </button>
                        ))}
                      </div>

                      <Button
                        variant={isSelected ? "primary" : "secondary"}
                        size="xs"
                        onClick={() => handleSelectItem(item)}
                      >
                        {item.mandatory_non_overridable
                          ? "Inspect Mandatory Lock"
                          : "Review Item"}
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        {/* Verification & Correction Form */}
        <Card className="lg:col-span-5">
          <CardHeader
            eyebrow="Evidence Verification"
            title="Reviewer Clarification & Recalculation"
            subtitle="Requires documented engineering reasoning and verified citation quotes. Mandatory failures cannot be arbitrarily approved."
          />

          {!activeItem ? (
            <div className="mt-4 rounded-2xl border-2 border-dashed border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-6 text-center text-xs font-medium text-[var(--ag-ink-muted)]">
              Select any item in the inbox to submit a verified correction, confirm a hold, or
              record formal vendor rejection.
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-4 space-y-3 text-xs">
              <div className="ag-card-subtle p-3">
                <div className="font-display font-bold text-[var(--ag-ink)]">
                  {activeItem.vendor_name} • {activeItem.target_type}
                </div>
                <div className="mt-0.5 font-mono text-[11px] font-semibold text-[var(--ag-ink-muted)]">
                  Key: {activeItem.target_key} • Orig:{" "}
                  {activeItem.original_extracted_value || "MISSING"}
                </div>
              </div>

              {activeItem.mandatory_non_overridable && (
                <AlertBanner
                  tone="rose"
                  title="Mandatory Requirement Locked"
                  description="This requirement failed (NON_COMPLIANT). Arbitrary override is disabled by policy; upload a compliant submittal v2 or confirm formal rejection."
                />
              )}

              <div className="grid gap-2.5 sm:grid-cols-2">
                <TextInput
                  label="Reviewer Name"
                  required
                  value={reviewerName}
                  onChange={(e) => setReviewerName(e.target.value)}
                />
                <TextInput
                  label="Reviewer Role"
                  required
                  value={reviewerRole}
                  onChange={(e) => setReviewerRole(e.target.value)}
                />
              </div>

              <SelectInput
                label="Review Decision Action"
                value={
                  activeItem.mandatory_non_overridable &&
                  decisionAction === "VERIFY_CORRECTION"
                    ? "CONFIRM_REJECT"
                    : decisionAction
                }
                onChange={(e) => setDecisionAction(e.target.value as HumanReviewAction)}
              >
                <option
                  value="VERIFY_CORRECTION"
                  disabled={activeItem.mandatory_non_overridable}
                >
                  VERIFY_CORRECTION (Requires Verified Source Evidence)
                </option>
                <option value="CONFIRM_HOLD">CONFIRM_HOLD (Await Vendor Addendum)</option>
                <option value="CONFIRM_REJECT">CONFIRM_REJECT (Formal Rejection)</option>
              </SelectInput>

              {!activeItem.mandatory_non_overridable && (
                <>
                  <div className="grid gap-2.5 sm:grid-cols-2">
                    <TextInput
                      label="Corrected Spec Value (Text)"
                      value={correctedValue}
                      onChange={(e) => setCorrectedValue(e.target.value)}
                      placeholder="e.g. Copper (Cu) or 50 kA"
                    />
                    <TextInput
                      label="Numeric Cost (USD) or Lead Days"
                      type="number"
                      min={0}
                      step="any"
                      value={correctedNumeric}
                      onChange={(e) => setCorrectedNumeric(e.target.value)}
                      placeholder="e.g. 32000 or 120"
                      className="font-mono"
                    />
                  </div>

                  <div className="grid gap-2.5 sm:grid-cols-3">
                    <div className="sm:col-span-2">
                      <SelectInput
                        label="Supporting Project Document"
                        value={supportingDocId}
                        onChange={(e) => setSupportingDocId(e.target.value)}
                      >
                        <option value="">External RFI Clarification (No File)</option>
                        {documents.map((d) => (
                          <option key={d.document_id} value={d.document_id}>
                            {d.sanitized_filename} (v{d.document_version ?? 1})
                          </option>
                        ))}
                      </SelectInput>
                    </div>
                    <TextInput
                      label="Page #"
                      type="number"
                      min={1}
                      value={supportingPage}
                      onChange={(e) => setSupportingPage(e.target.value)}
                      className="font-mono"
                    />
                  </div>

                  <TextInput
                    label="Exact Supporting Quote (verified deterministically)"
                    value={supportingQuote}
                    onChange={(e) => setSupportingQuote(e.target.value)}
                    placeholder="Verbatim quote from addendum / quotation / submittal"
                  />
                </>
              )}

              <TextareaInput
                label="Documented Justification (min 5 characters)"
                rows={2}
                required
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Document technical evidence or commercial clarification rationale..."
              />

              {publicDemoRestricted && (
                <AlertBanner
                  tone="amber"
                  title="Review Mutations Locked in Public Demo"
                  description="Anonymous review writes require an authorized X-AmberGuard-Admin-Token. Mandatory gate locks remain inspectable."
                />
              )}

              <Button
                type="submit"
                variant="primary"
                size="md"
                loading={submitting}
                disabled={publicDemoRestricted || reason.trim().length < 5}
                className="w-full"
              >
                {publicDemoRestricted
                  ? "Review Modifications Restricted (Public Demo)"
                  : submitting
                  ? "Verifying & Recalculating..."
                  : "Submit Review & Recalculate Pipeline"}
              </Button>
            </form>
          )}

          {reviewError && (
            <div className="mt-3">
              <ErrorBanner message={reviewError} />
            </div>
          )}

          {reviewNotice && (
            <div className="mt-3 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-emerald-bg)] px-3 py-2 text-xs font-semibold text-[var(--ag-emerald-text)]">
              {reviewNotice}
            </div>
          )}
        </Card>
      </div>

      {/* Review History Audit Table */}
      <Card>
        <CardHeader
          eyebrow="Preserved Ledger"
          title={`Human Review & Policy Enforcement History (${reviews.length})`}
          subtitle="Tracks original extracted facts alongside verified reviewer submissions and recalculated workflow runs."
        />

        {reviews.length === 0 ? (
          <div className="ag-card-subtle mt-4 p-4 text-xs font-medium text-[var(--ag-ink-muted)]">
            No human review decisions recorded yet for this project.
          </div>
        ) : (
          <DataTableWrapper className="mt-4">
            <table className="w-full min-w-[840px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                  <th className="px-3 py-2">Reviewer / Time</th>
                  <th className="px-3 py-2">Vendor &amp; Target</th>
                  <th className="px-3 py-2">Original Preserved</th>
                  <th className="px-3 py-2">Submitted Value</th>
                  <th className="px-3 py-2">Status &amp; Policy</th>
                  <th className="px-3 py-2">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--ag-border-soft)]">
                {reviews.map((rev) => (
                  <tr key={rev.review_id}>
                    <td className="px-3 py-2.5 align-top">
                      <div className="font-bold text-[var(--ag-ink)]">{rev.reviewer_name}</div>
                      <div className="font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                        {new Date(rev.created_at).toLocaleString()}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 align-top font-mono text-[11px]">
                      <div className="font-bold text-[#2563A6]">{rev.vendor_id}</div>
                      <div className="text-[var(--ag-ink-muted)]">
                        {rev.target_type} ({rev.target_key})
                      </div>
                    </td>
                    <td className="px-3 py-2.5 align-top font-mono text-[11px] text-[var(--ag-ink-muted)]">
                      {JSON.stringify(rev.original_value_json)}
                    </td>
                    <td className="px-3 py-2.5 align-top font-mono text-[11px] font-semibold text-[var(--ag-ink)]">
                      {JSON.stringify(rev.corrected_value_json)}
                    </td>
                    <td className="px-3 py-2.5 align-top">
                      <Tooltip content={`Backend status: ${rev.status}`}>
                        <StatusBadge
                          tone={toneForEpistemic(rev.status)}
                          label={formatReviewStatus(rev.status).label}
                        />
                      </Tooltip>
                      <div className="mt-0.5 font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                        {rev.status}
                      </div>
                      {rev.recalculated_workflow_id && (
                        <div className="mt-1 font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                          WF: {rev.recalculated_workflow_id}
                        </div>
                      )}
                      {rev.policy_block_reason && (
                        <div className="mt-1 text-[10px] font-bold text-[var(--ag-rose-text)]">
                          {rev.policy_block_reason}
                        </div>
                      )}
                    </td>
                    <td className="px-3 py-2.5 align-top text-[var(--ag-ink-muted)]">{rev.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </DataTableWrapper>
        )}
      </Card>
    </div>
  );
}
