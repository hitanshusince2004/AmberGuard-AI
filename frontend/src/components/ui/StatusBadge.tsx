import { Tooltip } from "./Overlays";

export type BadgeTone = "emerald" | "amber" | "rose" | "sky" | "slate";

const BADGE_CLASSES: Record<BadgeTone, string> = {
  emerald: "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30",
  amber: "bg-amber-500/15 text-amber-300 ring-1 ring-amber-500/35",
  rose: "bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/35",
  sky: "bg-sky-500/15 text-sky-300 ring-1 ring-sky-500/30",
  slate: "bg-slate-800/90 text-slate-300 ring-1 ring-slate-700/80",
};

const DOT_CLASSES: Record<BadgeTone, string> = {
  emerald: "bg-emerald-400",
  amber: "bg-amber-400",
  rose: "bg-rose-400",
  sky: "bg-sky-400",
  slate: "bg-slate-400",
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
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium whitespace-nowrap ${BADGE_CLASSES[tone]} ${className}`}
    >
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${DOT_CLASSES[tone]}`} />}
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
    pct >= 80 ? "bg-emerald-400" : pct >= 60 ? "bg-amber-400" : "bg-rose-400";

  return (
    <Tooltip content={label}>
      <div className="inline-flex flex-col gap-1">
        <div className="flex items-center gap-2 text-xs tabular-nums">
          <span className="font-mono font-medium text-slate-200">{pct}%</span>
          {!compact && <span className="text-[10px] text-slate-500">evidence</span>}
        </div>
        <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-800">
          <div className={`h-full rounded-full ${fill}`} style={{ width: `${pct}%` }} />
        </div>
      </div>
    </Tooltip>
  );
}
