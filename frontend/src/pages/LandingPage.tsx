import { useState } from "react";
import {
  AGENT_LIST,
  resolveAtlasState,
  resolveBoltState,
  resolveChronoState,
  STATE_LABELS,
} from "../lib/agents";
import type { AppRouteKey } from "../lib/router";
import type {
  BidIntelligenceReport,
  HealthStatusResponse,
  ProcurementDecisionReport,
  ScheduleRiskReport,
  TechnicalComplianceReport,
} from "../types/procurement";
import { AgentExplorer } from "../components/AgentExplorer";
import { MascotIllustration, visualStateBadgeTone } from "../components/mascots/AgentMascots";
import { Button } from "../components/ui/Button";
import {
  AuditIcon,
  BidIcon,
  BrandShieldIcon,
  CheckIcon,
  ComplianceIcon,
  DecisionIcon,
  DocumentsIcon,
  McpIcon,
  MoonIcon,
  PlayIcon,
  ScheduleIcon,
  SunIcon,
} from "../components/ui/Icons";
import { StatusBadge } from "../components/ui/StatusBadge";

interface LandingPageProps {
  projectId: string;
  health: HealthStatusResponse | null;
  documentCount: number;
  bidReport: BidIntelligenceReport | null;
  techReport: TechnicalComplianceReport | null;
  scheduleReport: ScheduleRiskReport | null;
  decisionReport: ProcurementDecisionReport | null;
  theme?: "light" | "dark";
  onToggleTheme?: () => void;
  onLaunchWorkspace: (route?: AppRouteKey) => void;
}

interface WorkflowStageSpec {
  id: string;
  stepNo: string;
  title: string;
  actor: string;
  accentHex: string;
  summary: string;
  inputs: string[];
  guarantees: string[];
  targetRoute: AppRouteKey;
}

const WORKFLOW_STAGES: WorkflowStageSpec[] = [
  {
    id: "ingest",
    stepNo: "01",
    title: "Document Ingestion & Quarantine",
    actor: "PyMuPDF • pdfplumber • OpenPyXL",
    accentHex: "#202020",
    summary:
      "Parses RFQ baselines, vendor quotations, engineering submittals, and project schedules into versioned spans and bounding boxes while neutralizing embedded prompt-injection directives.",
    inputs: ["RFQ PDF", "Vendor Quotes (.pdf/.xlsx/.csv)", "Technical Submittals", "Schedule (.xlsx/.csv/.json)"],
    guarantees: [
      "SHA-256 checksum & strict extension signature validation",
      "Multi-line prompt-injection neutralization & security flags",
      "Automatic version tracking & stale-run detection on re-upload",
    ],
    targetRoute: "documents",
  },
  {
    id: "specialists",
    stepNo: "02",
    title: "Parallel Specialist Audits",
    actor: "Bolt (Bid) • Atlas (Compliance) • Chrono (Schedule)",
    accentHex: "#FFCC00",
    summary:
      "Each specialist robot runs an isolated deterministic pipeline against your current active document snapshot—never substituting defaults for unpriced or unverified specs.",
    inputs: ["BOQ Line Items & Exclusions", "Mandatory Technical Thresholds", "DAG Task Dependencies & Lead Times"],
    guarantees: [
      "Bolt separates Confirmed Base, Est. Adjustments, Optional Adders & UNKNOWN items",
      "Atlas converts V/kV, A/kA, NEMA/IP & locks failed mandatory checks",
      "Chrono runs NetworkX forward/backward CPM to isolate float vs. overrun slips",
    ],
    targetRoute: "bid",
  },
  {
    id: "decision",
    stepNo: "03",
    title: "Unified Decision Gate & Exposure Ranking",
    actor: "Decision Engine",
    accentHex: "#2563A6",
    summary:
      "Combines commercial landed cost and schedule overrun exposure under strict non-overridable technical gates so low bids with failing safety specs can never be auto-recommended.",
    inputs: ["Valid Specialist Run IDs", "User Daily Delay Cost Rate ($/day)", "Package Fingerprint Check"],
    guarantees: [
      "Blocks automatic award when mandatory technical checks fail or remain unverified",
      "Marks exposure Incomplete / Conditional whenever pricing or delay rates are missing",
      "Outputs ranked Award Candidate strictly pending human buyer sign-off",
    ],
    targetRoute: "decision",
  },
  {
    id: "governance",
    stepNo: "04",
    title: "Evidence Inspection, Review & FastMCP",
    actor: "Human Reviewer • Audit Trail • FastMCP",
    accentHex: "#16A34A",
    summary:
      "Click any extracted fact to inspect highlighted text and PDF bounding boxes, resolve ambiguous items with verified citations, and expose all 5 canonical tools via FastMCP.",
    inputs: ["Source BBox Coordinates", "Supporting Quote Clarification", "Stdio / HTTP MCP Client Calls"],
    guarantees: [
      "Deterministic verification of quoted snippets & bounding boxes",
      "Mandatory failures remain policy-locked against arbitrary overrides",
      "Full SQLite audit trail across agents, reviewers, and MCP clients",
    ],
    targetRoute: "mcp",
  },
];

export function LandingPage({
  projectId,
  health,
  documentCount,
  bidReport,
  techReport,
  scheduleReport,
  decisionReport,
  theme = "light",
  onToggleTheme,
  onLaunchWorkspace,
}: LandingPageProps) {
  const [activeStageId, setActiveStageId] = useState<string>("specialists");

  const boltState = resolveBoltState(bidReport, false);
  const atlasState = resolveAtlasState(techReport, false);
  const chronoState = resolveChronoState(scheduleReport, false);

  const selectedStage =
    WORKFLOW_STAGES.find((s) => s.id === activeStageId) ?? WORKFLOW_STAGES[0];

  const hasLiveData = Boolean(bidReport || techReport || scheduleReport || decisionReport);

  return (
    <div className="ag-canvas-dots min-h-screen text-[var(--ag-ink)]">
      {/* Minimal Top Navigation */}
      <header className="sticky top-0 z-40 border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface)]">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <a
            href="/"
            onClick={(e) => {
              e.preventDefault();
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            className="flex items-center gap-2.5"
          >
            <BrandShieldIcon className="h-8 w-8" />
            <div>
              <span className="font-display block text-base font-bold leading-none text-[var(--ag-ink)]">
                AmberGuard AI
              </span>
              <span className="font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-muted)]">
                Procurement Intelligence
              </span>
            </div>
          </a>

          <nav
            aria-label="Landing sections"
            className="hidden items-center gap-6 text-xs font-bold text-[var(--ag-ink-muted)] md:flex"
          >
            <a href="#meet-the-agents" className="hover:text-[var(--ag-ink)]">
              Meet the Agents
            </a>
            <a href="#how-it-works" className="hover:text-[var(--ag-ink)]">
              How It Works
            </a>
            <a href="#workflow-architecture" className="hover:text-[var(--ag-ink)]">
              Workflow &amp; MCP
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {health?.status === "ok" && (
              <span className="hidden sm:inline-flex">
                <StatusBadge dot tone="emerald" label="Backend Ready" />
              </span>
            )}
            {onToggleTheme && (
              <button
                type="button"
                onClick={onToggleTheme}
                aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
                className="ag-btn inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-xl bg-[var(--ag-surface-muted)] px-3 text-xs font-bold text-[var(--ag-ink)]"
              >
                {theme === "light" ? (
                  <MoonIcon className="h-3.5 w-3.5" />
                ) : (
                  <SunIcon className="h-3.5 w-3.5 text-[#FFCC00]" />
                )}
                <span className="hidden sm:inline">
                  {theme === "light" ? "Dark" : "Cream"}
                </span>
              </button>
            )}
            <Button
              variant="primary"
              size="sm"
              icon={<PlayIcon className="h-3.5 w-3.5" />}
              onClick={() => onLaunchWorkspace("overview")}
            >
              Launch Workspace
            </Button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-16 px-4 py-10 sm:px-6 lg:py-14">
        {/* Hero Section */}
        <section className="grid items-center gap-8 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-6">
            <div className="inline-flex flex-wrap items-center gap-2 rounded-full border-2 border-[var(--ag-border)] bg-[#FFCC00] px-3 py-1 font-mono text-[11px] font-bold uppercase text-[#202020] shadow-[var(--ag-shadow-sm)]">
              <span>Kaya AI Grand Challenge 2026</span>
              <span>•</span>
              <span>Track 03: Vertical Agents</span>
            </div>

            <h1 className="font-display text-4xl font-bold leading-[1.06] tracking-tight text-[var(--ag-ink)] sm:text-5xl">
              Meet your smartest construction crew.
            </h1>

            <p className="font-display text-lg font-bold text-[#2563A6] dark:text-[#60A5FA] sm:text-xl">
              Three intelligent specialists. One evidence-backed procurement decision.
            </p>

            <p className="max-w-xl text-sm leading-relaxed text-[var(--ag-ink-muted)]">
              AmberGuard AI pairs playful industrial AI specialists with strict deterministic
              procurement engineering. Inspect hidden commercial exclusions, verify unit-normalized
              technical compliance, simulate NetworkX schedule delays, and prove every figure down
              to the exact PDF bounding box.
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Button
                variant="primary"
                size="md"
                icon={<PlayIcon className="h-4 w-4" />}
                onClick={() => onLaunchWorkspace("overview")}
                className="px-6 text-sm"
              >
                Launch Workspace
              </Button>
              <a
                href="#meet-the-agents"
                className="ag-btn inline-flex h-10 items-center justify-center rounded-xl bg-[var(--ag-surface)] px-5 text-xs font-bold text-[var(--ag-ink)]"
              >
                Meet the Crew
              </a>
              <Button
                variant="ghost"
                size="md"
                onClick={() => onLaunchWorkspace("mcp")}
              >
                Inspect MCP Tools
              </Button>
            </div>

            <div className="grid grid-cols-3 gap-3 pt-2">
              <div className="ag-card-subtle p-3">
                <div className="font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                  Safety Gate Rule
                </div>
                <div className="font-display mt-0.5 text-sm font-bold text-[var(--ag-ink)]">
                  Non-Overridable
                </div>
              </div>
              <div className="ag-card-subtle p-3">
                <div className="font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                  Evidence Proof
                </div>
                <div className="font-display mt-0.5 text-sm font-bold text-[var(--ag-ink)]">
                  Page + BBox Exact
                </div>
              </div>
              <div className="ag-card-subtle p-3">
                <div className="font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                  Active Package
                </div>
                <div className="font-mono mt-0.5 truncate text-xs font-bold text-[#2563A6]">
                  {projectId} ({documentCount} docs)
                </div>
              </div>
            </div>
          </div>

          {/* Large Industrial Robot Trio Showcase */}
          <div className="lg:col-span-6">
            <div className="ag-card overflow-hidden bg-[var(--ag-surface)] p-5 shadow-[var(--ag-shadow-lg)]">
              <div className="flex items-center justify-between border-b-2 border-[var(--ag-border)] pb-3">
                <span className="font-mono text-xs font-bold uppercase text-[var(--ag-ink)]">
                  AmberGuard Specialist Roster
                </span>
                <span className="rounded-md border border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] px-2 py-0.5 font-mono text-[10px] font-bold text-[#202020]">
                  {hasLiveData ? "Live Package Synced" : "Standby • Ready for Upload"}
                </span>
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-3">
                {[
                  {
                    id: "bolt" as const,
                    name: "Bolt",
                    role: "Bid Intelligence",
                    tool: "BOQ & Landed Cost",
                    state: boltState,
                    tint: "var(--ag-yellow-tint)",
                    accent: "#FFCC00",
                    route: "bid" as AppRouteKey,
                  },
                  {
                    id: "atlas" as const,
                    name: "Atlas",
                    role: "Tech Compliance",
                    tool: "Unit Specs & Gates",
                    state: atlasState,
                    tint: "var(--ag-blue-tint)",
                    accent: "#2563A6",
                    route: "technical" as AppRouteKey,
                  },
                  {
                    id: "chrono" as const,
                    name: "Chrono",
                    role: "Schedule Risk",
                    tool: "NetworkX CPM",
                    state: chronoState,
                    tint: "var(--ag-orange-tint)",
                    accent: "#F97316",
                    route: "schedule" as AppRouteKey,
                  },
                ].map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => onLaunchWorkspace(c.route)}
                    className="ag-card-interactive flex cursor-pointer flex-col items-center p-3 text-center"
                    style={{
                      backgroundColor: c.tint,
                      borderTopWidth: "5px",
                      borderTopColor: c.accent,
                    }}
                  >
                    <MascotIllustration agent={c.id} state={c.state} size="md" />
                    <div className="font-display mt-2 text-sm font-bold text-[#202020] dark:text-[var(--ag-ink)]">
                      {c.name}
                    </div>
                    <div className="text-[11px] font-bold text-[#4b4943] dark:text-[var(--ag-ink-muted)]">
                      {c.role}
                    </div>
                    <div className="mt-1.5">
                      <StatusBadge
                        dot
                        tone={visualStateBadgeTone(c.state)}
                        label={STATE_LABELS[c.state].label}
                      />
                    </div>
                    <span className="mt-2 font-mono text-[10px] font-bold text-[#2563A6] underline">
                      Open {c.tool} -&gt;
                    </span>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Meet the Agents — Interactive Character Explorer */}
        <section id="meet-the-agents" className="scroll-mt-20 space-y-5">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="inline-block rounded-md border-2 border-[var(--ag-border)] bg-[#FFCC00] px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-[#202020]">
                Meet the Agents
              </span>
              <h2 className="font-display mt-2 text-3xl font-bold tracking-tight text-[var(--ag-ink)]">
                Interactive Specialist Character Explorer
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-[var(--ag-ink-muted)]">
                Switch between Bolt, Atlas, and Chrono to inspect their engineering tools,
                validation guarantees, and live backend execution states.
              </p>
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => onLaunchWorkspace("overview")}
            >
              Open Full Executive Dashboard -&gt;
            </Button>
          </div>

          <AgentExplorer
            bidReport={bidReport}
            techReport={techReport}
            scheduleReport={scheduleReport}
            hasDocs={documentCount > 0}
            onNavigate={(route) => onLaunchWorkspace(route)}
          />

          <div className="grid gap-4 md:grid-cols-3">
            {AGENT_LIST.map((profile) => (
              <div
                key={profile.id}
                className="ag-card p-4"
                style={{ borderTopWidth: "5px", borderTopColor: profile.accentHex }}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold uppercase text-[var(--ag-ink-subtle)]">
                    {profile.helmetCode}
                  </span>
                  <span className="rounded-md border border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-2 py-0.5 text-[10px] font-bold">
                    {profile.personality}
                  </span>
                </div>
                <h3 className="font-display mt-2 text-base font-bold text-[var(--ag-ink)]">
                  {profile.name} • {profile.role}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-[var(--ag-ink-muted)]">
                  {profile.tagline}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* How AmberGuard Works */}
        <section id="how-it-works" className="scroll-mt-20 space-y-5">
          <div>
            <span className="inline-block rounded-md border-2 border-[var(--ag-border)] bg-[#2563A6] px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-white">
              How AmberGuard Works
            </span>
            <h2 className="font-display mt-2 text-3xl font-bold tracking-tight text-[var(--ag-ink)]">
              Built for verifiable engineering rigor, never black-box guesswork.
            </h2>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              {
                icon: <DocumentsIcon className="h-5 w-5" />,
                bg: "bg-[#FFF3B8]",
                num: "01",
                title: "Upload & Sanitize",
                body: "Extracts PDF spans, tables & Excel sheets while quarantining embedded prompt injections and tracking document revisions.",
              },
              {
                icon: <BidIcon className="h-5 w-5" />,
                bg: "bg-[#FFCC00]",
                num: "02",
                title: "Normalize Commercials",
                body: "Uncovers excluded freight, FAT travel & warranty riders while keeping missing prices flagged as UNKNOWN — never $0.",
              },
              {
                icon: <ComplianceIcon className="h-5 w-5" />,
                bg: "bg-[#DBEAFE]",
                num: "03",
                title: "Enforce Mandatory Gates",
                body: "Normalizes electrical ratings & IP codes deterministically. Low prices can never override failed mandatory specifications.",
              },
              {
                icon: <ScheduleIcon className="h-5 w-5" />,
                bg: "bg-[#FFEDD5]",
                num: "04",
                title: "Simulate CPM & Decide",
                body: "Calculates NetworkX critical-path float absorption, target overruns, and ranks an Award Candidate for human approval.",
              },
            ].map((step) => (
              <div key={step.num} className="ag-card flex flex-col justify-between p-5">
                <div>
                  <div className="flex items-center justify-between">
                    <div
                      className={`flex h-10 w-10 items-center justify-center rounded-xl border-2 border-[#202020] text-[#202020] ${step.bg}`}
                    >
                      {step.icon}
                    </div>
                    <span className="font-mono text-lg font-bold text-[var(--ag-ink-subtle)]">
                      {step.num}
                    </span>
                  </div>
                  <h3 className="font-display mt-3 text-base font-bold text-[var(--ag-ink)]">
                    {step.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[var(--ag-ink-muted)]">
                    {step.body}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Interactive Multi-Agent Workflow Architecture */}
        <section id="workflow-architecture" className="scroll-mt-20 space-y-5">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="inline-block rounded-md border-2 border-[var(--ag-border)] bg-[#F97316] px-2.5 py-0.5 font-mono text-[10px] font-bold uppercase text-[#202020]">
                Interactive Architecture Blueprint
              </span>
              <h2 className="font-display mt-2 text-3xl font-bold tracking-tight text-[var(--ag-ink)]">
                Explore the 4-Stage Evidence Pipeline
              </h2>
              <p className="mt-1 max-w-2xl text-sm text-[var(--ag-ink-muted)]">
                Inspect each architectural handoff from raw PDF/XLSX upload to Unified Decision
                Engine and standalone FastMCP tool interoperability.
              </p>
            </div>
          </div>

          <div className="ag-card overflow-hidden p-0">
            {/* Stage Selector Strip */}
            <div className="grid border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] sm:grid-cols-2 lg:grid-cols-4">
              {WORKFLOW_STAGES.map((stage) => {
                const isSelected = stage.id === selectedStage.id;
                return (
                  <button
                    key={stage.id}
                    type="button"
                    onClick={() => setActiveStageId(stage.id)}
                    className={`flex cursor-pointer items-center gap-3 border-b-2 border-[var(--ag-border)] px-4 py-3.5 text-left transition-colors sm:border-r-2 lg:border-b-0 last:border-r-0 ${
                      isSelected
                        ? "bg-[#FFCC00] text-[#202020]"
                        : "hover:bg-[var(--ag-surface)] text-[var(--ag-ink)]"
                    }`}
                  >
                    <span
                      className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border-2 border-[#202020] font-mono text-xs font-bold ${
                        isSelected ? "bg-[#202020] text-[#FFCC00]" : "bg-[#FFFEF8] text-[#202020]"
                      }`}
                    >
                      {stage.stepNo}
                    </span>
                    <div className="min-w-0">
                      <div className="font-display truncate text-xs font-bold">
                        {stage.title}
                      </div>
                      <div className="truncate font-mono text-[10px] opacity-80">
                        {stage.actor}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Selected Workflow Stage Detail */}
            <div key={selectedStage.id} className="ag-badge-pop grid gap-6 p-6 lg:grid-cols-12">
              <div className="space-y-4 lg:col-span-7">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md border-2 border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] px-2 py-0.5 font-mono text-[11px] font-bold text-[#202020]">
                    Stage {selectedStage.stepNo}
                  </span>
                  <span className="font-mono text-xs font-bold text-[var(--ag-ink-muted)]">
                    {selectedStage.actor}
                  </span>
                </div>

                <h3 className="font-display text-2xl font-bold text-[var(--ag-ink)]">
                  {selectedStage.title}
                </h3>
                <p className="text-sm leading-relaxed text-[var(--ag-ink-muted)]">
                  {selectedStage.summary}
                </p>

                <div>
                  <div className="mb-2 font-mono text-[11px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                    Deterministic Safety &amp; Audit Guarantees
                  </div>
                  <div className="space-y-2">
                    {selectedStage.guarantees.map((g) => (
                      <div
                        key={g}
                        className="flex items-start gap-2 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-3 py-2 text-xs font-semibold text-[var(--ag-ink)]"
                      >
                        <CheckIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--ag-emerald-text)]" />
                        <span>{g}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="flex flex-col justify-between gap-4 rounded-2xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-5 lg:col-span-5">
                <div>
                  <div className="font-mono text-[11px] font-bold uppercase text-[var(--ag-ink-subtle)]">
                    Validated Stage Inputs / Artifacts
                  </div>
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    {selectedStage.inputs.map((inp) => (
                      <span
                        key={inp}
                        className="rounded-lg border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-2.5 py-1 font-mono text-[11px] font-bold text-[var(--ag-ink)]"
                      >
                        {inp}
                      </span>
                    ))}
                  </div>

                  <div className="mt-5 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] p-3 text-xs">
                    <div className="flex items-center gap-2 font-bold text-[var(--ag-ink)]">
                      <DecisionIcon className="h-4 w-4 text-[#2563A6]" />
                      <span>Human-in-the-Loop Policy</span>
                    </div>
                    <p className="mt-1 text-[11px] text-[var(--ag-ink-muted)]">
                      Automated runs surface verified award candidates only — final purchasing
                      sign-off and evidence-backed clarifications remain with engineering buyers.
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => onLaunchWorkspace(selectedStage.targetRoute)}
                    className="flex-1"
                  >
                    Open Stage Workspace -&gt;
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    icon={<McpIcon className="h-3.5 w-3.5" />}
                    onClick={() => onLaunchWorkspace("mcp")}
                  >
                    FastMCP
                  </Button>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Hackathon Footer */}
      <footer className="mt-12 border-t-2 border-[var(--ag-border)] bg-[var(--ag-surface)] py-8">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <BrandShieldIcon className="h-7 w-7" />
            <div>
              <div className="font-display text-sm font-bold text-[var(--ag-ink)]">
                AmberGuard AI — Kaya AI Grand Challenge 2026
              </div>
              <div className="text-xs font-medium text-[var(--ag-ink-muted)]">
                Track 03: Vertical Agents • Evidence-Backed Commercial, Technical &amp; Schedule Intelligence
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <Button
              variant="secondary"
              size="xs"
              icon={<AuditIcon className="h-3.5 w-3.5" />}
              onClick={() => onLaunchWorkspace("audit")}
            >
              Audit Trail
            </Button>
            <Button
              variant="secondary"
              size="xs"
              icon={<McpIcon className="h-3.5 w-3.5" />}
              onClick={() => onLaunchWorkspace("mcp")}
            >
              MCP Tools
            </Button>
            <Button
              variant="primary"
              size="xs"
              onClick={() => onLaunchWorkspace("overview")}
            >
              Launch Workspace
            </Button>
          </div>
        </div>
      </footer>
    </div>
  );
}
