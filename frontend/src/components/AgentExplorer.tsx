import { useState } from "react";
import {
  AGENT_LIST,
  AGENT_PROFILES,
  type MascotId,
  resolveAtlasState,
  resolveBoltState,
  resolveChronoState,
  STATE_LABELS,
} from "../lib/agents";
import type { AppRouteKey } from "../lib/router";
import type {
  BidIntelligenceReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
} from "../types/procurement";
import { MascotIllustration, visualStateBadgeTone } from "./mascots/AgentMascots";
import { Button } from "./ui/Button";
import { CheckIcon, PlayIcon } from "./ui/Icons";
import { ConfidenceMeter, StatusBadge } from "./ui/StatusBadge";

interface AgentExplorerProps {
  bidReport: BidIntelligenceReport | null;
  techReport: TechnicalComplianceReport | null;
  scheduleReport: ScheduleRiskReport | null;
  runningWorkflow?: boolean;
  analyzingBid?: boolean;
  analyzingTech?: boolean;
  analyzingSchedule?: boolean;
  hasDocs?: boolean;
  hasRfqs?: boolean;
  hasQuotations?: boolean;
  hasSubmittals?: boolean;
  hasSchedules?: boolean;
  onNavigate: (route: AppRouteKey) => void;
  onRunBidAnalysis?: () => Promise<void>;
  onRunTechnicalAnalysis?: () => Promise<void>;
  onRunScheduleAnalysis?: () => Promise<void>;
}

function moneyCompact(val: number | null | undefined, currency = "USD"): string {
  if (val === null || val === undefined) return "UNKNOWN";
  return `${currency} ${val.toLocaleString(undefined, {
    maximumFractionDigits: 0,
  })}`;
}

export function AgentExplorer({
  bidReport,
  techReport,
  scheduleReport,
  runningWorkflow = false,
  analyzingBid = false,
  analyzingTech = false,
  analyzingSchedule = false,
  hasDocs = false,
  hasRfqs = false,
  hasQuotations = false,
  hasSubmittals = false,
  hasSchedules = false,
  onNavigate,
  onRunBidAnalysis,
  onRunTechnicalAnalysis,
  onRunScheduleAnalysis,
}: AgentExplorerProps) {
  const [selectedId, setSelectedId] = useState<MascotId>("bolt");

  const visualStates = {
    bolt: resolveBoltState(bidReport, analyzingBid || runningWorkflow),
    atlas: resolveAtlasState(techReport, analyzingTech || runningWorkflow),
    chrono: resolveChronoState(scheduleReport, analyzingSchedule || runningWorkflow),
  };

  const activeProfile = AGENT_PROFILES[selectedId];
  const activeVisualState = visualStates[selectedId];
  const stateInfo = STATE_LABELS[activeVisualState];

  const lowestNormBid =
    bidReport?.vendors.find(
      (v) => v.vendor_id === bidReport.lowest_normalized_vendor_id
    ) ?? null;

  const activeDetails = (() => {
    if (selectedId === "bolt") {
      return {
        runId: bidReport?.run_id ?? null,
        summary:
          bidReport?.agent_result.summary ??
          "Ready to extract BOQ line pricing, separate confirmed vs. estimated/unknown items, and spot hidden commercial exclusions.",
        confidenceScore: bidReport?.overall_confidence.score ?? null,
        isBusy: analyzingBid || runningWorkflow,
        canRun: hasDocs && hasQuotations && Boolean(onRunBidAnalysis),
        onRun: onRunBidAnalysis,
        metrics: [
          {
            label: "Vendors Audited",
            value: bidReport ? String(bidReport.vendors.length) : "Standby",
          },
          {
            label: "Lowest Normalized",
            value: lowestNormBid
              ? moneyCompact(
                  lowestNormBid.normalized_total_known_and_estimated,
                  lowestNormBid.currency
                )
              : "Awaiting Run",
          },
          {
            label: "Commercial Alerts",
            value: bidReport ? String(bidReport.human_review_alerts.length) : "—",
          },
        ],
      };
    }

    if (selectedId === "atlas") {
      return {
        runId: techReport?.run_id ?? null,
        summary:
          techReport?.agent_result.summary ??
          "Ready to normalize electrical & physical units and enforce non-overridable mandatory RFQ compliance gates.",
        confidenceScore: techReport?.overall_confidence.score ?? null,
        isBusy: analyzingTech || runningWorkflow,
        canRun: hasDocs && hasRfqs && hasSubmittals && Boolean(onRunTechnicalAnalysis),
        onRun: onRunTechnicalAnalysis,
        metrics: [
          {
            label: "RFQ Checks",
            value: techReport ? String(techReport.requirements.length) : "Standby",
          },
          {
            label: "Eligible Vendors",
            value: techReport
              ? `${techReport.eligible_vendor_ids.length} / ${techReport.vendors.length}`
              : "Awaiting Run",
          },
          {
            label: "Mandatory Blocks",
            value: techReport ? String(techReport.blocked_vendor_ids.length) : "—",
          },
        ],
      };
    }

    return {
      runId: scheduleReport?.run_id ?? null,
      summary:
        scheduleReport?.agent_result.summary ??
        "Ready to build the NetworkX dependency DAG, compute total float, and simulate delivery delays vs. target milestones.",
      confidenceScore: scheduleReport?.overall_confidence.score ?? null,
      isBusy: analyzingSchedule || runningWorkflow,
      canRun: hasDocs && hasSchedules && Boolean(onRunScheduleAnalysis),
      onRun: onRunScheduleAnalysis,
      metrics: [
        {
          label: "Baseline Finish",
          value: scheduleReport?.graph_valid
            ? `Day ${scheduleReport.baseline_project_duration_days}`
            : scheduleReport
            ? "Invalid Graph"
            : "Standby",
        },
        {
          label: "Target Milestone",
          value:
            scheduleReport?.target_completion_day !== null &&
            scheduleReport?.target_completion_day !== undefined
              ? `Day ${scheduleReport.target_completion_day}`
              : "Unset",
        },
        {
          label: "Critical Tasks",
          value: scheduleReport?.graph_valid
            ? `${scheduleReport.baseline_critical_path_ids.length} / ${scheduleReport.baseline_tasks.length}`
            : "—",
        },
      ],
    };
  })();

  return (
    <section
      aria-label="Interactive Agent Explorer"
      className="ag-card overflow-hidden p-0"
    >
      {/* Top Character Selector Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-5 py-3">
        <div>
          <span className="inline-block rounded-md border border-[var(--ag-border)] bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase text-[#202020]">
            Interactive Agent Explorer
          </span>
          <span className="ml-2.5 text-xs font-semibold text-[var(--ag-ink-muted)]">
            Select a specialist mascot to inspect capabilities, live state, and actions
          </span>
        </div>

        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Choose AI specialist agent">
          {AGENT_LIST.map((profile) => {
            const isSelected = selectedId === profile.id;
            const st = visualStates[profile.id];
            return (
              <button
                key={profile.id}
                role="tab"
                type="button"
                aria-selected={isSelected}
                onClick={() => setSelectedId(profile.id)}
                className={`ag-btn inline-flex cursor-pointer items-center gap-2 rounded-xl px-3 py-1.5 text-xs font-bold ${
                  isSelected
                    ? "text-[#202020]"
                    : "bg-[var(--ag-surface)] text-[var(--ag-ink)] hover:bg-[var(--ag-surface-hover)]"
                }`}
                style={
                  isSelected
                    ? {
                        backgroundColor: profile.accentHex,
                        color: profile.id === "atlas" ? "#FFFFFF" : "#202020",
                      }
                    : undefined
                }
              >
                <span
                  className="inline-block h-2.5 w-2.5 rounded-full border border-[#202020]"
                  style={{ backgroundColor: profile.accentHex }}
                />
                <span>{profile.name}</span>
                <span className="hidden opacity-80 sm:inline">• {profile.role}</span>
                {st === "running" && (
                  <span className="h-2 w-2 animate-ping rounded-full bg-[#202020]" />
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Agent Stage */}
      <div
        key={selectedId}
        className="ag-badge-pop grid gap-5 p-5 lg:grid-cols-12"
      >
        {/* Left: Character Spotlight Card */}
        <div
          className="flex flex-col items-center justify-between gap-3 rounded-2xl border-2 border-[var(--ag-border)] p-5 text-center shadow-[var(--ag-shadow-sm)] lg:col-span-4"
          style={{ backgroundColor: activeProfile.tintVar }}
        >
          <div className="flex w-full items-center justify-between">
            <span className="rounded-md border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-2 py-0.5 font-mono text-[10px] font-bold text-[var(--ag-ink)]">
              {activeProfile.helmetCode}
            </span>
            <StatusBadge
              dot
              tone={visualStateBadgeTone(activeVisualState)}
              label={stateInfo.label}
            />
          </div>

          <div className="my-1 flex items-center justify-center rounded-2xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-4 shadow-[var(--ag-shadow-md)]">
            <MascotIllustration
              agent={selectedId}
              state={activeVisualState}
              size="xl"
            />
          </div>

          <div className="w-full">
            <h3 className="font-display text-lg font-bold text-[#202020] dark:text-[var(--ag-ink)]">
              {activeProfile.name} — {activeProfile.role}
            </h3>
            <p className="mt-0.5 font-mono text-[11px] font-bold text-[#4b4943] dark:text-[var(--ag-ink-muted)]">
              {activeProfile.personality} • {stateInfo.hint}
            </p>
          </div>
        </div>

        {/* Right: Capabilities, Real Execution State & Actions */}
        <div className="flex flex-col justify-between gap-4 lg:col-span-8">
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-semibold leading-snug text-[var(--ag-ink)]">
                {activeProfile.tagline}
              </p>
              {activeDetails.confidenceScore !== null && (
                <ConfidenceMeter score={activeDetails.confidenceScore} compact />
              )}
            </div>

            {/* Live Backend Agent Summary */}
            <div className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-3.5 py-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                  Live Backend Status
                </span>
                <span className="font-mono text-[11px] font-bold text-[var(--ag-ink)]">
                  {activeDetails.runId ?? "Not yet executed"}
                </span>
              </div>
              <p className="mt-1 font-medium text-[var(--ag-ink)]">
                {activeDetails.summary}
              </p>
            </div>

            {/* Live Metrics Bento Strip */}
            <div className="grid grid-cols-3 gap-2.5">
              {activeDetails.metrics.map((m) => (
                <div
                  key={m.label}
                  className="rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-3 py-2"
                >
                  <div className="text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                    {m.label}
                  </div>
                  <div className="font-display mt-0.5 truncate text-sm font-bold text-[var(--ag-ink)] tabular-nums">
                    {m.value}
                  </div>
                </div>
              ))}
            </div>

            {/* Capabilities */}
            <div className="grid gap-1.5 sm:grid-cols-2">
              {activeProfile.capabilities.map((cap) => (
                <div
                  key={cap}
                  className="flex items-start gap-2 rounded-lg border border-[var(--ag-border-soft)] bg-[var(--ag-surface)] px-2.5 py-1.5 text-[11px] font-medium text-[var(--ag-ink-muted)]"
                >
                  <CheckIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--ag-emerald-text)]" />
                  <span>{cap}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Direct Specialist Actions */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-t-2 border-[var(--ag-border)] pt-3">
            <div className="flex flex-wrap items-center gap-2">
              {activeDetails.onRun && (
                <Button
                  variant={selectedId === "atlas" ? "blue" : "primary"}
                  size="sm"
                  loading={activeDetails.isBusy}
                  disabled={!activeDetails.canRun}
                  icon={<PlayIcon className="h-3.5 w-3.5" />}
                  onClick={() => activeDetails.onRun?.()}
                >
                  {activeDetails.isBusy
                    ? `Running ${activeProfile.name}...`
                    : `Run ${activeProfile.name} Analysis`}
                </Button>
              )}
              <Button
                variant="secondary"
                size="sm"
                onClick={() => onNavigate(activeProfile.routeKey)}
              >
                Open {activeProfile.role} -&gt;
              </Button>
            </div>

            {!hasDocs && (
              <span className="font-mono text-[11px] font-semibold text-[var(--ag-ink-subtle)]">
                Upload package documents or load sample data to execute
              </span>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
