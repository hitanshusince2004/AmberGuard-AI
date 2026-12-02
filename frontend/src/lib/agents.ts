import type { AppRouteKey } from "./router";
import type {
  AgentResult,
  BidIntelligenceReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
} from "../types/procurement";

type AgentBackendStatus = AgentResult["status"] | "failed" | "not_run";

export type MascotId = "bolt" | "atlas" | "chrono";

export type MascotVisualState = "idle" | "running" | "completed" | "warning" | "failed";

export interface AgentProfile {
  id: MascotId;
  name: string;
  role: string;
  routeKey: AppRouteKey;
  accentHex: string;
  tintVar: string;
  helmetCode: string;
  personality: string;
  tagline: string;
  capabilities: string[];
}

export const AGENT_PROFILES: Record<MascotId, AgentProfile> = {
  bolt: {
    id: "bolt",
    name: "Bolt",
    role: "Bid Intelligence",
    routeKey: "bid",
    accentHex: "#FFCC00",
    tintVar: "var(--ag-yellow-tint)",
    helmetCode: "BID-01",
    personality: "Curious & Analytical",
    tagline:
      "Audits vendor BOQ lines, uncovers buried commercial exclusions, and normalizes true landed costs.",
    capabilities: [
      "Extracts PDF & Excel commercial schedules against the RFQ BOQ",
      "Separates Confirmed Base, Estimated Adjustments, and UNKNOWN items",
      "Flags arithmetic mismatches, currency conflicts, and duplicate lines",
      "Never substitutes $0 for missing supplier line pricing",
    ],
  },
  atlas: {
    id: "atlas",
    name: "Atlas",
    role: "Technical Compliance",
    routeKey: "technical",
    accentHex: "#2563A6",
    tintVar: "var(--ag-blue-tint)",
    helmetCode: "TEC-02",
    personality: "Precise & Dependable",
    tagline:
      "Normalizes switchgear engineering units and enforces non-overridable mandatory specification gates.",
    capabilities: [
      "Converts V/kV, A/kA, NEMA/IEC IP, and delivery weeks deterministically",
      "Classifies COMPLIANT, NON_COMPLIANT, MISSING, CONFLICTING, and UNCERTAIN",
      "Locks auto-recommendation when mandatory safety ratings fail",
      "Links RFQ obligations and submittal claims to verified source bboxes",
    ],
  },
  chrono: {
    id: "chrono",
    name: "Chrono",
    role: "Schedule Risk",
    routeKey: "schedule",
    accentHex: "#F97316",
    tintVar: "var(--ag-orange-tint)",
    helmetCode: "SCH-03",
    personality: "Proactive & Organized",
    tagline:
      "Builds NetworkX critical-path dependency graphs to simulate lead-time slips and float absorption.",
    capabilities: [
      "Validates XLSX, CSV, and JSON schedules for DAG integrity and cycles",
      "Computes ES, EF, LS, LF, and total float across all project milestones",
      "Distinguishes float-absorbed slips from contractual target overruns",
      "Calculates overrun financial exposure only from explicit delay rates",
    ],
  },
};

export const AGENT_LIST: AgentProfile[] = [
  AGENT_PROFILES.bolt,
  AGENT_PROFILES.atlas,
  AGENT_PROFILES.chrono,
];

function statusToVisualState(
  isRunning: boolean,
  backendStatus: AgentBackendStatus | undefined | null,
  hasAlerts: boolean,
  graphInvalid = false
): MascotVisualState {
  if (isRunning) return "running";
  if (!backendStatus || backendStatus === "not_run") return "idle";
  if (graphInvalid || backendStatus === "failed" || backendStatus === "blocked") {
    return "failed";
  }
  if (backendStatus === "insufficient_evidence" || hasAlerts) {
    return "warning";
  }
  if (backendStatus === "completed") return "completed";
  return "idle";
}

export function resolveBoltState(
  report: BidIntelligenceReport | null,
  isRunning: boolean
): MascotVisualState {
  return statusToVisualState(
    isRunning,
    report?.agent_result.status,
    Boolean(report && report.human_review_alerts.length > 0)
  );
}

export function resolveAtlasState(
  report: TechnicalComplianceReport | null,
  isRunning: boolean
): MascotVisualState {
  const hasBlocked = Boolean(report && report.blocked_vendor_ids.length > 0);
  const hasAlerts = Boolean(report && report.human_review_alerts.length > 0);
  return statusToVisualState(
    isRunning,
    hasBlocked ? "blocked" : report?.agent_result.status,
    hasAlerts
  );
}

export function resolveChronoState(
  report: ScheduleRiskReport | null,
  isRunning: boolean
): MascotVisualState {
  const graphInvalid = Boolean(report && !report.graph_valid);
  const hasAlerts = Boolean(report && report.human_review_alerts.length > 0);
  return statusToVisualState(
    isRunning,
    report?.agent_result.status,
    hasAlerts,
    graphInvalid
  );
}

export const STATE_LABELS: Record<MascotVisualState, { label: string; hint: string }> = {
  idle: { label: "Standby", hint: "Ready for execution" },
  running: { label: "Active Scan", hint: "Processing real documents" },
  completed: { label: "Verified", hint: "Completed with citations" },
  warning: { label: "Review Needed", hint: "Alerts or missing evidence" },
  failed: { label: "Blocked / Alert", hint: "Mandatory gate or graph error" },
};
