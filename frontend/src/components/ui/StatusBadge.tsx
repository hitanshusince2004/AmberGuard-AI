import { Tooltip } from "./Overlays";

export type BadgeTone = "emerald" | "amber" | "rose" | "sky" | "slate";

const BADGE_STYLE_VARS: Record<BadgeTone, string> = {
  emerald:
    "bg-[var(--ag-emerald-bg)] text-[var(--ag-emerald-text)] border-[var(--ag-border)]",
  amber:
    "bg-[var(--ag-yellow-tint)] text-[var(--ag-amber-text)] border-[var(--ag-border)]",
  rose:
    "bg-[var(--ag-rose-bg)] text-[var(--ag-rose-text)] border-[var(--ag-border)]",
  sky:
    "bg-[var(--ag-sky-bg)] text-[var(--ag-sky-text)] border-[var(--ag-border)]",
  slate:
    "bg-[var(--ag-slate-bg)] text-[var(--ag-slate-text)] border-[var(--ag-border)]",
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  emerald: "bg-[var(--ag-emerald-bar)]",
  amber: "bg-[#FFCC00]",
  rose: "bg-[var(--ag-rose-bar)]",
  sky: "bg-[var(--ag-sky-bar)]",
  slate: "bg-[var(--ag-ink-subtle)]",
};

interface StatusBadgeProps {
  label: string;
  tone?: BadgeTone;
  dot?: boolean;
  className?: string;
}

export function StatusBadge({
  label,
  tone = "slate",
  dot = false,
  className = "",
}: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border-2 px-2.5 py-0.5 text-[11px] font-bold whitespace-nowrap ${BADGE_STYLE_VARS[tone]} ${className}`}
    >
      {dot && (
        <span
          className={`h-2 w-2 rounded-full border border-[var(--ag-border)] ${DOT_CLASSES[tone]}`}
        />
      )}
      <span>{label}</span>
    </span>
  );
}

export function toneForSeverity(sev: string | null | undefined): BadgeTone {
  switch (sev) {
    case "CRITICAL":
    case "HIGH":
      return "rose";
    case "MEDIUM":
      return "amber";
    case "LOW":
      return "emerald";
    default:
      return "slate";
  }
}

export function toneForEpistemic(status: string | null | undefined): BadgeTone {
  switch (status) {
    case "CONFIRMED":
    case "COMPLIANT":
    case "ELIGIBLE":
    case "RECOMMENDED":
    case "RESOLVED_VERIFIED":
    case "APPLIED":
      return "emerald";
    case "ESTIMATED":
    case "UNCERTAIN":
    case "PARTIAL":
    case "PARTIAL_UNKNOWN_COSTS":
    case "CONDITIONAL_REVIEW":
    case "HOLD_MISSING_INFO":
    case "OPEN":
      return "amber";
    case "NON_COMPLIANT":
    case "CONFLICTING":
    case "DISQUALIFIED":
    case "DISQUALIFIED_MANDATORY_FAILURE":
    case "DISQUALIFIED_MANDATORY_TECH_FAILURE":
    case "BLOCKED_MANDATORY":
    case "REJECTED_POLICY_BLOCK":
    case "REJECTED_BY_REVIEWER":
      return "rose";
    case "ELIGIBLE_ALTERNATIVE":
      return "sky";
    default:
      return "slate";
  }
}

interface ConfidenceMeterProps {
  score: number;
  label?: string;
  compact?: boolean;
}

export function ConfidenceMeter({
  score,
  label = "Evidence completeness score grounded in extracted facts and source citations (not measured prediction accuracy).",
  compact = false,
}: ConfidenceMeterProps) {
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  const fill =
    pct >= 80
      ? "bg-[var(--ag-emerald-bar)]"
      : pct >= 60
      ? "bg-[#FFCC00]"
      : "bg-[var(--ag-rose-bar)]";

  return (
    <Tooltip content={label}>
      <div className="inline-flex flex-col gap-1">
        <div className="flex items-center gap-2 text-xs tabular-nums">
          <span className="font-mono font-bold text-[var(--ag-ink)]">{pct}%</span>
          {!compact && (
            <span className="text-[10px] font-semibold uppercase text-[var(--ag-ink-subtle)]">
              evidence
            </span>
          )}
        </div>
        <div className="h-2.5 w-24 overflow-hidden rounded-full border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)]">
          <div className={`h-full ${fill}`} style={{ width: `${pct}%` }} />
        </div>
      </div>
    </Tooltip>
  );
}
