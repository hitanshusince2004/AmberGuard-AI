import { Fragment, useMemo, useState } from "react";
import type {
  AuditLogEntry,
  DocumentRecord,
  WorkflowExecutionReport,
} from "../types/procurement";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper, Tabs } from "../components/ui/FormControls";
import { AuditIcon } from "../components/ui/Icons";
import { StatusBadge } from "../components/ui/StatusBadge";

interface AuditTrailPageProps {
  workflowReport: WorkflowExecutionReport | null;
  auditLogs: AuditLogEntry[];
  documents: DocumentRecord[];
}

export function AuditTrailPage({
  workflowReport,
  auditLogs,
  documents,
}: AuditTrailPageProps) {
  const [actorFilter, setActorFilter] = useState<
    "ALL" | "agent" | "orchestrator" | "human_reviewer" | "mcp_client"
  >("ALL");
  const [expandedLogId, setExpandedLogId] = useState<string | null>(null);

  const filteredLogs = useMemo(() => {
    if (actorFilter === "ALL") return auditLogs;
    return auditLogs.filter((l) => l.actor_type === actorFilter);
  }, [auditLogs, actorFilter]);

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="Latest Workflow Run"
          value={workflowReport?.workflow_id ?? "None"}
          hint={workflowReport ? workflowReport.status : "Run workflow to track"}
        />
        <StatTile
          label="Pipeline Steps Executed"
          value={workflowReport?.steps.length ?? 0}
          hint="End-to-end 6-stage pipeline"
        />
        <StatTile
          label="Document Revisions"
          value={documents.length}
          hint={`${documents.filter((d) => d.is_active_version === false).length} superseded`}
        />
        <StatTile
          label="Immutable Audit Events"
          value={auditLogs.length}
          hint="Agents, reviewers & MCP telemetry"
        />
      </div>

      {/* Agent Execution Timeline */}
      <Card>
        <CardHeader
          eyebrow="Pipeline Execution Trace"
          title="Multi-Agent Step Timeline & Run IDs"
          subtitle="Execution status, duration (ms), persisted run IDs, and captured partial errors."
        />

        {!workflowReport ? (
          <div className="mt-4">
            <EmptyState
              icon={<AuditIcon className="h-5 w-5" />}
              title="No workflow execution timeline recorded"
              description="Click Run Complete Analysis to capture step-by-step execution durations, run IDs, and package fingerprint snapshots."
            />
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {workflowReport.steps.map((step, idx) => (
              <div
                key={step.step_name}
                className="ag-card-subtle p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-bold text-[#2563A6]">
                    {idx + 1}. {step.step_name}
                  </span>
                  <StatusBadge
                    dot
                    tone={
                      step.status === "completed"
                        ? "emerald"
                        : step.status === "failed"
                        ? "rose"
                        : "amber"
                    }
                    label={`${step.status} • ${step.duration_ms}ms`}
                  />
                </div>
                <p className="mt-1.5 leading-relaxed text-[var(--ag-ink-muted)]">
                  {step.summary}
                </p>
                <div className="mt-2 flex flex-wrap items-center justify-between gap-1 font-mono text-[10px] font-semibold text-[var(--ag-ink-subtle)]">
                  <span>{step.run_id || "No run ID"}</span>
                  <span>{new Date(step.completed_at).toLocaleTimeString()}</span>
                </div>
                {step.error_detail && (
                  <div className="mt-1.5 rounded-lg border border-[var(--ag-border)] bg-[var(--ag-rose-bg)] px-2 py-1 text-[10px] font-bold text-[var(--ag-rose-text)]">
                    {step.error_detail}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Document Version Lineage */}
      <Card>
        <CardHeader
          eyebrow="Document Lineage"
          title={`Document Version Tracking (${documents.length})`}
          subtitle="Tracks active vs. superseded document uploads linked to analysis staleness checks."
        />

        {documents.length === 0 ? (
          <div className="mt-3 text-xs text-[var(--ag-ink-muted)]">
            No document versions recorded yet.
          </div>
        ) : (
          <DataTableWrapper className="mt-4">
            <table className="w-full min-w-[720px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                  <th className="px-3 py-2">Filename &amp; Doc ID</th>
                  <th className="px-3 py-2">Version</th>
                  <th className="px-3 py-2">Supersedes</th>
                  <th className="px-3 py-2">Vendor Link</th>
                  <th className="px-3 py-2">SHA-256 Digest</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--ag-border-soft)]">
                {documents.map((doc) => (
                  <tr key={doc.document_id}>
                    <td className="px-3 py-2">
                      <div className="font-bold text-[var(--ag-ink)]">
                        {doc.sanitized_filename}
                      </div>
                      <div className="font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                        {doc.document_id}
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge
                        dot
                        tone={doc.is_active_version !== false ? "emerald" : "slate"}
                        label={`v${doc.document_version ?? 1} ${
                          doc.is_active_version !== false ? "Active" : "Superseded"
                        }`}
                      />
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-[var(--ag-ink-muted)]">
                      {doc.supersedes_document_id || "—"}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] font-bold text-[#2563A6]">
                      {doc.vendor_id || "Project Baseline"}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-[var(--ag-ink-subtle)]">
                      {doc.sha256.slice(0, 18)}...
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </DataTableWrapper>
        )}
      </Card>

      {/* Immutable Audit Trail */}
      <Card>
        <CardHeader
          eyebrow="Chronological Ledger"
          title={`Audit Log Events (${filteredLogs.length})`}
          subtitle="Expand any row to inspect structured execution metadata and provenance JSON."
          actions={
            <Tabs
              value={actorFilter}
              onChange={setActorFilter}
              options={[
                { key: "ALL", label: "All", count: auditLogs.length },
                { key: "agent", label: "Agents" },
                { key: "human_reviewer", label: "Reviewers" },
                { key: "mcp_client", label: "MCP Client" },
              ]}
            />
          }
        />

        {filteredLogs.length === 0 ? (
          <div className="ag-card-subtle mt-4 p-4 text-xs font-medium text-[var(--ag-ink-muted)]">
            No audit log entries match the selected actor filter.
          </div>
        ) : (
          <DataTableWrapper className="mt-4">
            <table className="w-full min-w-[820px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">Actor</th>
                  <th className="px-3 py-2">Action</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2 text-right">Structured Payload</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--ag-border-soft)]">
                {filteredLogs.map((log) => {
                  const isExpanded = expandedLogId === log.log_id;
                  return (
                    <Fragment key={log.log_id}>
                      <tr className="hover:bg-[var(--ag-surface-muted)]/60">
                        <td className="px-3 py-2 font-mono text-[11px] text-[var(--ag-ink-muted)]">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="px-3 py-2">
                          <div className="font-bold text-[var(--ag-ink)]">{log.actor}</div>
                          <div className="font-mono text-[10px] text-[var(--ag-ink-subtle)]">
                            {log.actor_type}
                            {log.workflow_id ? ` • ${log.workflow_id}` : ""}
                          </div>
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] font-bold text-[#2563A6]">
                          {log.action}
                        </td>
                        <td className="px-3 py-2">
                          <StatusBadge
                            tone={
                              log.status === "blocked" || log.status === "failed"
                                ? "rose"
                                : log.status === "completed" ||
                                  log.status === "APPLIED"
                                ? "emerald"
                                : "slate"
                            }
                            label={log.status}
                          />
                        </td>
                        <td className="px-3 py-2 text-right">
                          <Button
                            variant="ghost"
                            size="xs"
                            onClick={() =>
                              setExpandedLogId(isExpanded ? null : log.log_id)
                            }
                          >
                            {isExpanded ? "Hide JSON" : "View JSON"}
                          </Button>
                        </td>
                      </tr>
                      {isExpanded && (
                        <tr className="bg-[var(--ag-surface-muted)]">
                          <td colSpan={5} className="px-4 py-3">
                            <pre className="overflow-x-auto rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-3 font-mono text-[11px] text-[var(--ag-ink)]">
                              {JSON.stringify(log.details, null, 2)}
                            </pre>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </DataTableWrapper>
        )}
      </Card>
    </div>
  );
}
