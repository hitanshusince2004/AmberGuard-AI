import type {
  AuditLogEntry,
  McpCatalogResponse,
  WorkflowExecutionReport,
} from "../types/procurement";

interface AuditAndMcpPanelProps {
  workflowReport: WorkflowExecutionReport | null;
  auditLogs: AuditLogEntry[];
  mcpCatalog: McpCatalogResponse | null;
}

export function AuditAndMcpPanel({
  workflowReport,
  auditLogs,
  mcpCatalog,
}: AuditAndMcpPanelProps) {
  const mcpConfigSnippet = mcpCatalog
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

  return (
    <section className="space-y-6">
      {/* Live Multi-Agent Pipeline Execution Trace */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-white">
              Multi-Agent Pipeline Trace &amp; Step Statuses
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              End-to-end orchestration from Document Extraction through Bid, Technical,
              Schedule, Decision Engine, and Human Review Queue.
            </p>
          </div>
          {workflowReport && (
            <span className="rounded-full bg-slate-800 px-3 py-1 font-mono text-xs text-amber-300">
              Workflow {workflowReport.workflow_id} • {workflowReport.status}
            </span>
          )}
        </div>

        {!workflowReport ? (
          <div className="mt-4 rounded-lg border border-dashed border-slate-700 p-4 text-xs text-slate-400">
            Click <strong>Run Complete Procurement Analysis</strong> to generate a full
            persisted multi-agent execution trace.
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {workflowReport.steps.map((step, idx) => (
              <div
                key={step.step_name}
                className="rounded-lg border border-slate-800 bg-slate-950/75 p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-amber-300">
                    {idx + 1}. {step.step_name}
                  </span>
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                      step.status === "completed"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : step.status === "failed"
                        ? "bg-rose-600/25 text-rose-200"
                        : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {step.status} ({step.duration_ms}ms)
                  </span>
                </div>
                <p className="mt-1.5 text-slate-300">{step.summary}</p>
                {step.run_id && (
                  <div className="mt-1 font-mono text-[10px] text-slate-500">
                    Run: {step.run_id}
                  </div>
                )}
                {step.error_detail && (
                  <div className="mt-1 text-[10px] text-rose-300">{step.error_detail}</div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Audit Trail */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <h3 className="text-base font-semibold text-white">
          Immutable Agent &amp; Reviewer Audit Trail ({auditLogs.length})
        </h3>
        {auditLogs.length === 0 ? (
          <div className="mt-3 text-xs text-slate-400">No audit entries recorded yet.</div>
        ) : (
          <div className="mt-3 max-h-72 overflow-y-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 uppercase">
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="px-2 py-2">Actor</th>
                  <th className="px-2 py-2">Action</th>
                  <th className="px-2 py-2">Status</th>
                  <th className="py-2 pl-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {auditLogs.map((log) => (
                  <tr key={log.log_id}>
                    <td className="py-2 pr-3 font-mono text-[11px] text-slate-400">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-2 py-2 text-slate-200">
                      <span className="font-semibold">{log.actor}</span>{" "}
                      <span className="font-mono text-[10px] text-slate-500">
                        ({log.actor_type})
                      </span>
                    </td>
                    <td className="px-2 py-2 font-mono text-[11px] text-amber-300">
                      {log.action}
                    </td>
                    <td className="px-2 py-2 font-mono text-[11px] text-slate-300">
                      {log.status}
                    </td>
                    <td className="py-2 pl-2 font-mono text-[10px] text-slate-400">
                      {JSON.stringify(log.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* FastMCP Tools & Client Connection Guide */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
              FastMCP Interoperability Server
            </p>
            <h3 className="mt-0.5 text-base font-semibold text-white">
              Registered MCP Tools &amp; External Client Configuration
            </h3>
            <p className="mt-1 text-xs text-slate-400">
              Independently callable procurement tools executing real backend Python agents
              and SQLite state. Standalone open MCP server (no proprietary Kaya production API
              assumptions).
            </p>
          </div>
          {mcpCatalog && (
            <span className="rounded-full bg-emerald-500/15 px-3 py-1 font-mono text-xs text-emerald-300 ring-1 ring-emerald-500/35">
              Server: {mcpCatalog.server_name} ({mcpCatalog.tools.length} tools)
            </span>
          )}
        </div>

        {mcpCatalog ? (
          <div className="mt-4 grid gap-6 lg:grid-cols-12">
            <div className="space-y-2.5 lg:col-span-7">
              {mcpCatalog.tools.map((tool) => (
                <div
                  key={tool.name}
                  className="rounded-lg border border-slate-800 bg-slate-950/75 p-3 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-bold text-amber-300">{tool.name}</span>
                    {tool.canonical_phase5 && (
                      <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                        Canonical Phase 5 Tool
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-slate-300">{tool.description}</p>
                </div>
              ))}
            </div>

            <div className="space-y-3 lg:col-span-5">
              <div className="rounded-lg border border-slate-800 bg-slate-950/80 p-4 text-xs">
                <div className="font-semibold text-white">Stdio Launch Command</div>
                <pre className="mt-2 overflow-x-auto rounded bg-slate-900 p-2.5 font-mono text-[11px] text-amber-300">
                  cd backend{"\n"}
                  .\.venv\Scripts\python.exe -m app.mcp.server
                </pre>

                <div className="mt-3 font-semibold text-white">
                  MCP Client JSON Config (Claude Desktop / Inspector / FastMCP)
                </div>
                <pre className="mt-2 overflow-x-auto rounded bg-slate-900 p-2.5 font-mono text-[11px] text-slate-200">
                  {mcpConfigSnippet}
                </pre>
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-4 text-xs text-slate-400">
            Loading live MCP tool registry from backend...
          </div>
        )}
      </div>
    </section>
  );
}
