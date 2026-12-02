import { useState } from "react";
import type { AuditLogEntry, McpCatalogResponse } from "../types/procurement";
import { Button } from "../components/ui/Button";
import { Card, CardHeader, StatTile } from "../components/ui/Card";
import { EmptyState } from "../components/ui/FeedbackStates";
import { DataTableWrapper } from "../components/ui/FormControls";
import { CheckIcon, CopyIcon, McpIcon } from "../components/ui/Icons";
import { StatusBadge } from "../components/ui/StatusBadge";

interface McpIntegrationPageProps {
  mcpCatalog: McpCatalogResponse | null;
  auditLogs: AuditLogEntry[];
  onRefreshCatalog: () => Promise<void>;
}

const OUTPUT_SUMMARIES: Record<string, string> = {
  analyze_vendor_bids: "Validated BidIntelligenceReport JSON (normalized landed cost, BOQ comparison, hidden costs, citations)",
  audit_technical_compliance: "Validated TechnicalComplianceReport JSON (unit-normalized checks, mandatory gate status, citations)",
  analyze_schedule_risk: "Validated ScheduleRiskReport JSON (NetworkX CPM tasks, float absorption, downstream slips, exposure)",
  generate_procurement_recommendation: "Validated ProcurementDecisionReport or WorkflowExecutionReport JSON (integrity check, vendor ranking)",
  retrieve_source_evidence: "Deterministic verification result, page/sheet excerpts, matching tables, and measured PDF bounding boxes",
};

export function McpIntegrationPage({
  mcpCatalog,
  auditLogs,
  onRefreshCatalog,
}: McpIntegrationPageProps) {
  const [expandedTool, setExpandedTool] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const mcpExecutions = auditLogs.filter((l) => l.actor_type === "mcp_client");
  const canonicalTools = (mcpCatalog?.tools ?? []).filter((t) => t.canonical_phase5);

  const stdioCommand = mcpCatalog
    ? `cd ${mcpCatalog.cwd}\n${mcpCatalog.command}`
    : "cd backend\n.\\.venv\\Scripts\\python.exe -m app.mcp.server";

  const clientConfigJson = mcpCatalog
    ? JSON.stringify(
        {
          mcpServers: {
            "amberguard-ai": {
              command: mcpCatalog.command.split(" ")[0],
              args: ["-m", "app.mcp.server"],
              cwd: mcpCatalog.cwd,
            },
          },
        },
        null,
        2
      )
    : "";

  async function copyText(key: string, value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      // Ignore clipboard failures
    }
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          label="MCP Server Identity"
          value={mcpCatalog?.server_name ?? "Unavailable"}
          tone={mcpCatalog ? "emerald" : "amber"}
          hint="Standalone open FastMCP runtime"
        />
        <StatTile
          label="Registered Tools"
          value={mcpCatalog?.tools.length ?? 0}
          hint={`${canonicalTools.length} canonical Phase 5 tools`}
        />
        <StatTile
          label="Supported Transports"
          value={mcpCatalog ? mcpCatalog.transport_modes.join(", ") : "—"}
          hint="Zero proprietary Kaya API assumptions"
        />
        <StatTile
          label="Verified MCP Calls (DB)"
          value={mcpExecutions.length}
          tone={mcpExecutions.length > 0 ? "emerald" : "default"}
          hint="Live telemetry from audit_logs"
        />
      </div>

      {/* Tool Discovery & Connection Configuration */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader
            eyebrow="Live FastMCP Registry"
            title="Registered Procurement MCP Tools"
            subtitle="Discovered dynamically from the backend FastMCP server via GET /api/v1/mcp/tools."
            actions={
              <Button
                variant="secondary"
                size="xs"
                loading={refreshing}
                onClick={async () => {
                  setRefreshing(true);
                  try {
                    await onRefreshCatalog();
                  } finally {
                    setRefreshing(false);
                  }
                }}
              >
                Refresh Registry
              </Button>
            }
          />

          {!mcpCatalog ? (
            <div className="mt-4">
              <EmptyState
                icon={<McpIcon className="h-5 w-5" />}
                title="FastMCP registry not loaded"
                description="Ensure the FastAPI backend is running to inspect live registered MCP tool schemas."
              />
            </div>
          ) : (
            <div className="mt-4 space-y-2.5">
              {mcpCatalog.tools.map((tool) => {
                const isOpen = expandedTool === tool.name;
                return (
                  <div
                    key={tool.name}
                    className="ag-card-subtle p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono font-bold text-[#2563A6]">
                          {tool.name}
                        </span>
                        {tool.canonical_phase5 ? (
                          <StatusBadge tone="emerald" label="Canonical Tool" />
                        ) : (
                          <StatusBadge tone="slate" label="Utility / Alias" />
                        )}
                      </div>
                      <Button
                        variant={isOpen ? "primary" : "secondary"}
                        size="xs"
                        onClick={() => setExpandedTool(isOpen ? null : tool.name)}
                      >
                        {isOpen ? "Hide Schema" : "Inspect Schema"}
                      </Button>
                    </div>
                    <p className="mt-1.5 font-medium text-[var(--ag-ink)]">{tool.description}</p>
                    {OUTPUT_SUMMARIES[tool.name] && (
                      <p className="mt-1 text-[11px] text-[var(--ag-ink-muted)]">
                        Output: {OUTPUT_SUMMARIES[tool.name]}
                      </p>
                    )}

                    {isOpen && (
                      <div className="mt-3 border-t-2 border-[var(--ag-border)] pt-2.5">
                        <div className="mb-1 text-[10px] font-bold uppercase text-[var(--ag-ink-muted)]">
                          JSON Input Parameters Schema
                        </div>
                        <pre className="overflow-x-auto rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-3 font-mono text-[11px] text-[var(--ag-ink)]">
                          {JSON.stringify(tool.parameters, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader
            eyebrow="External Client Setup"
            title="MCP Client Configuration"
            subtitle="Connect Claude Desktop, MCP Inspector, or custom FastMCP Python clients using local stdio transport."
          />

          <div className="mt-4 space-y-4 text-xs">
            <div className="ag-card-subtle p-3.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-display font-bold text-[var(--ag-ink)]">
                  Standalone Stdio Command
                </span>
                <Button
                  variant="secondary"
                  size="xs"
                  icon={
                    copiedKey === "cmd" ? (
                      <CheckIcon className="h-3.5 w-3.5 text-[var(--ag-emerald-text)]" />
                    ) : (
                      <CopyIcon className="h-3.5 w-3.5" />
                    )
                  }
                  onClick={() => copyText("cmd", stdioCommand)}
                >
                  {copiedKey === "cmd" ? "Copied" : "Copy"}
                </Button>
              </div>
              <pre className="mt-2 overflow-x-auto rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-2.5 font-mono text-[11px] font-bold text-[var(--ag-ink)]">
                {stdioCommand}
              </pre>
            </div>

            {clientConfigJson && (
              <div className="ag-card-subtle p-3.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display font-bold text-[var(--ag-ink)]">
                    Client JSON Config
                  </span>
                  <Button
                    variant="secondary"
                    size="xs"
                    icon={
                      copiedKey === "json" ? (
                        <CheckIcon className="h-3.5 w-3.5 text-[var(--ag-emerald-text)]" />
                      ) : (
                        <CopyIcon className="h-3.5 w-3.5" />
                      )
                    }
                    onClick={() => copyText("json", clientConfigJson)}
                  >
                    {copiedKey === "json" ? "Copied" : "Copy"}
                  </Button>
                </div>
                <pre className="mt-2 overflow-x-auto rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-2.5 font-mono text-[11px] text-[var(--ag-ink)]">
                  {clientConfigJson}
                </pre>
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Verified Live MCP Execution Logs */}
      <Card>
        <CardHeader
          eyebrow="Execution Telemetry"
          title={`Verified MCP Client Invocations (${mcpExecutions.length})`}
          subtitle="Recorded exclusively when external MCP clients invoke AmberGuard tools against SQLite. Never simulated."
        />

        {mcpExecutions.length === 0 ? (
          <div className="ag-card-subtle mt-4 border-dashed p-5 text-xs font-medium text-[var(--ag-ink-muted)]">
            No MCP client tool calls have been recorded for this project yet. Connect an MCP
            client using the configuration above and invoke any tool to verify live
            execution telemetry here.
          </div>
        ) : (
          <DataTableWrapper className="mt-4">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] text-[11px] font-bold uppercase text-[var(--ag-ink)]">
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">MCP Tool Actor</th>
                  <th className="px-3 py-2">Action</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Result Metadata</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--ag-border-soft)]">
                {mcpExecutions.map((log) => (
                  <tr key={log.log_id}>
                    <td className="px-3 py-2 font-mono text-[11px] text-[var(--ag-ink-muted)]">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-3 py-2 font-mono font-bold text-[#2563A6]">
                      {log.actor}
                    </td>
                    <td className="px-3 py-2 font-mono font-semibold text-[var(--ag-ink)]">
                      {log.action}
                    </td>
                    <td className="px-3 py-2">
                      <StatusBadge tone="emerald" label={log.status} />
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-[var(--ag-ink-muted)]">
                      {JSON.stringify(log.details)}
                    </td>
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
