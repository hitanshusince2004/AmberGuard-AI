export type AppRouteKey =
  | "landing"
  | "overview"
  | "documents"
  | "bid"
  | "technical"
  | "schedule"
  | "decision"
  | "review"
  | "audit"
  | "mcp";

export interface RouteMeta {
  key: AppRouteKey;
  path: string;
  label: string;
  section: "Workspace" | "Specialist Agents" | "Governance";
  title: string;
  subtitle: string;
}

export const LANDING_ROUTE_META: RouteMeta = {
  key: "landing",
  path: "/",
  label: "Home",
  section: "Workspace",
  title: "AmberGuard AI — Industrial Procurement Crew",
  subtitle: "Meet your smartest construction crew.",
};

export const APP_ROUTES: RouteMeta[] = [
  {
    key: "overview",
    path: "/overview",
    label: "Overview",
    section: "Workspace",
    title: "Executive Procurement Overview",
    subtitle:
      "Package readiness, multi-agent status, normalized cost comparison, and decision summary.",
  },
  {
    key: "documents",
    path: "/documents",
    label: "Documents",
    section: "Workspace",
    title: "Document Management",
    subtitle:
      "Upload, version-track, search, and inspect extracted RFQs, vendor bids, submittals, and schedules.",
  },
  {
    key: "bid",
    path: "/bid-intelligence",
    label: "Bid Intelligence",
    section: "Specialist Agents",
    title: "Bid Intelligence",
    subtitle:
      "BOQ normalization, confirmed vs. estimated vs. unknown cost separation, and commercial risk detection.",
  },
  {
    key: "technical",
    path: "/technical-compliance",
    label: "Technical Compliance",
    section: "Specialist Agents",
    title: "Technical Compliance",
    subtitle:
      "Deterministic engineering unit normalization, mandatory requirement gates, and RFQ comparison.",
  },
  {
    key: "schedule",
    path: "/schedule-risk",
    label: "Schedule Risk",
    section: "Specialist Agents",
    title: "Schedule Risk Intelligence",
    subtitle:
      "NetworkX critical-path graph analysis, float absorption, downstream slips, and what-if simulation.",
  },
  {
    key: "decision",
    path: "/decision-intelligence",
    label: "Decision Intelligence",
    section: "Specialist Agents",
    title: "Decision Intelligence",
    subtitle:
      "Unified multi-agent ranking, non-overridable mandatory gates, and total procurement exposure.",
  },
  {
    key: "review",
    path: "/human-review",
    label: "Human Review",
    section: "Governance",
    title: "Human Review Inbox",
    subtitle:
      "Evidence-backed clarifications, preserved originals, and locked mandatory policy enforcement.",
  },
  {
    key: "audit",
    path: "/audit-trail",
    label: "Audit Trail",
    section: "Governance",
    title: "Agent & Reviewer Audit Trail",
    subtitle:
      "Immutable chronological pipeline timings, run IDs, document versions, and reviewer actions.",
  },
  {
    key: "mcp",
    path: "/mcp-integration",
    label: "MCP Integration",
    section: "Governance",
    title: "FastMCP Tool Interoperability",
    subtitle:
      "Registered external agent tools, JSON parameter schemas, and verified execution telemetry.",
  },
];

const PATH_TO_KEY = new Map<string, AppRouteKey>(
  APP_ROUTES.map((r) => [r.path.toLowerCase(), r.key])
);

export function resolveRouteFromLocation(): AppRouteKey {
  const cleanPath = window.location.pathname.replace(/\/+$/, "").toLowerCase();
  if (cleanPath === "/landing") return "landing";
  if (cleanPath && PATH_TO_KEY.has(cleanPath)) {
    return PATH_TO_KEY.get(cleanPath)!;
  }
  const cleanHash = window.location.hash.replace(/^#/, "").replace(/\/+$/, "").toLowerCase();
  if (cleanHash === "/landing" || cleanHash === "landing") return "landing";
  if (cleanHash && PATH_TO_KEY.has(cleanHash)) {
    return PATH_TO_KEY.get(cleanHash)!;
  }
  if (!cleanPath && !cleanHash) {
    return "landing";
  }
  return "overview";
}

export function getRouteMeta(key: AppRouteKey): RouteMeta {
  if (key === "landing") return LANDING_ROUTE_META;
  return APP_ROUTES.find((r) => r.key === key) ?? APP_ROUTES[0];
}
