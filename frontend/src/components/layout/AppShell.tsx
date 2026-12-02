import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { APP_ROUTES, type AppRouteKey, getRouteMeta } from "../../lib/router";
import type { HealthStatusResponse } from "../../types/procurement";
import { Button } from "../ui/Button";
import { AlertBanner, ErrorBanner } from "../ui/FeedbackStates";
import {
  AuditIcon,
  BidIcon,
  BrandShieldIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  CloseIcon,
  ComplianceIcon,
  DecisionIcon,
  DocumentsIcon,
  McpIcon,
  MenuIcon,
  OverviewIcon,
  PlayIcon,
  ReviewIcon,
  ScheduleIcon,
} from "../ui/Icons";
import { StatusBadge } from "../ui/StatusBadge";

interface AppShellProps {
  activeRoute: AppRouteKey;
  onNavigate: (route: AppRouteKey) => void;
  projectId: string;
  onSelectProject: (nextProjectId: string) => void;
  knownProjects: string[];
  dailyDelayCostInput: string;
  onDailyDelayCostChange: (val: string) => void;
  health: HealthStatusResponse | null;
  healthError: string | null;
  openReviewCount: number;
  runningWorkflow: boolean;
  workflowPhase: string | null;
  globalError: string | null;
  staleBannerWarnings: string[];
  workflowStatusBadge?: string | null;
  onRunCompleteAnalysis: () => Promise<void>;
  onDismissError: () => void;
  children: ReactNode;
}

function renderRouteIcon(key: AppRouteKey) {
  const cls = "h-4 w-4 shrink-0";
  switch (key) {
    case "overview":
      return <OverviewIcon className={cls} />;
    case "documents":
      return <DocumentsIcon className={cls} />;
    case "bid":
      return <BidIcon className={cls} />;
    case "technical":
      return <ComplianceIcon className={cls} />;
    case "schedule":
      return <ScheduleIcon className={cls} />;
    case "decision":
      return <DecisionIcon className={cls} />;
    case "review":
      return <ReviewIcon className={cls} />;
    case "audit":
      return <AuditIcon className={cls} />;
    case "mcp":
      return <McpIcon className={cls} />;
  }
}

export function AppShell({
  activeRoute,
  onNavigate,
  projectId,
  onSelectProject,
  knownProjects,
  dailyDelayCostInput,
  onDailyDelayCostChange,
  health,
  healthError,
  openReviewCount,
  runningWorkflow,
  workflowPhase,
  globalError,
  staleBannerWarnings,
  workflowStatusBadge,
  onRunCompleteAnalysis,
  onDismissError,
  children,
}: AppShellProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [projectDraft, setProjectDraft] = useState(projectId);

  useEffect(() => {
    setProjectDraft(projectId);
  }, [projectId]);

  const routeMeta = getRouteMeta(activeRoute);
  const sections: ("Workspace" | "Specialist Agents" | "Governance")[] = [
    "Workspace",
    "Specialist Agents",
    "Governance",
  ];

  function handleProjectSubmit(e: FormEvent) {
    e.preventDefault();
    const cleaned = projectDraft.trim();
    if (cleaned && cleaned !== projectId) {
      onSelectProject(cleaned);
    }
  }

  function renderNavItems(collapsed: boolean, onAfterClick?: () => void) {
    return (
      <nav aria-label="Primary sidebar navigation" className="flex-1 space-y-5 overflow-y-auto px-2.5 py-4">
        {sections.map((section) => {
          const items = APP_ROUTES.filter((r) => r.section === section);
          return (
            <div key={section}>
              {!collapsed && (
                <div className="mb-1.5 px-2.5 text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
                  {section}
                </div>
              )}
              <div className="space-y-0.5">
                {items.map((item) => {
                  const isActive = activeRoute === item.key;
                  return (
                    <a
                      key={item.key}
                      href={item.path}
                      onClick={(e) => {
                        e.preventDefault();
                        onNavigate(item.key);
                        onAfterClick?.();
                      }}
                      title={collapsed ? item.label : undefined}
                      className={`group flex items-center justify-between rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                        isActive
                          ? "bg-amber-500/12 text-amber-300 ring-1 ring-amber-500/25"
                          : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100"
                      }`}
                    >
                      <span className="flex min-w-0 items-center gap-2.5">
                        <span
                          className={
                            isActive
                              ? "text-amber-400"
                              : "text-slate-500 group-hover:text-slate-300"
                          }
                        >
                          {renderRouteIcon(item.key)}
                        </span>
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </span>
                      {!collapsed && item.key === "review" && openReviewCount > 0 && (
                        <span className="rounded-full bg-amber-500/20 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-amber-300 tabular-nums">
                          {openReviewCount}
                        </span>
                      )}
                      {collapsed && item.key === "review" && openReviewCount > 0 && (
                        <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
                      )}
                    </a>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#090d16] text-slate-100">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r border-slate-800/80 bg-[#0b101b] transition-all duration-200 lg:flex ${
          sidebarCollapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-slate-800/80 px-3.5">
          <a
            href="/overview"
            onClick={(e) => {
              e.preventDefault();
              onNavigate("overview");
            }}
            className="flex min-w-0 items-center gap-2.5"
          >
            <BrandShieldIcon className="h-6 w-6 shrink-0" />
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <div className="truncate text-sm font-semibold tracking-tight text-white">
                  AmberGuard
                </div>
                <div className="truncate text-[10px] font-medium text-amber-400/90">
                  Procurement AI
                </div>
              </div>
            )}
          </a>

          <button
            type="button"
            onClick={() => setSidebarCollapsed((c) => !c)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="inline-flex h-7 w-7 items-center justify-center rounded-md text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            {sidebarCollapsed ? (
              <ChevronRightIcon className="h-4 w-4" />
            ) : (
              <ChevronLeftIcon className="h-4 w-4" />
            )}
          </button>
        </div>

        {renderNavItems(sidebarCollapsed)}

        {!sidebarCollapsed && (
          <div className="border-t border-slate-800/80 p-3.5 text-[11px] text-slate-500">
            <div className="font-medium text-slate-400">Kaya Grand Challenge 2026</div>
            <div className="mt-0.5">Track 03 • Evidence-Backed Agents</div>
          </div>
        )}
      </aside>

      {/* Mobile / Tablet Slide-Over Sidebar */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 flex bg-slate-950/75 backdrop-blur-xs lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileMenuOpen(false);
          }}
        >
          <aside className="flex h-full w-64 flex-col border-r border-slate-800 bg-[#0b101b]">
            <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
              <div className="flex items-center gap-2.5">
                <BrandShieldIcon className="h-5 w-5" />
                <span className="text-sm font-semibold text-white">AmberGuard AI</span>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation"
                className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <CloseIcon className="h-4 w-4" />
              </button>
            </div>
            {renderNavItems(false, () => setMobileMenuOpen(false))}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#090d16]/95 backdrop-blur-sm">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            {/* Left: Mobile Trigger + Breadcrumb */}
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-800 bg-[#0e1420] text-slate-300 hover:bg-slate-800 lg:hidden"
              >
                <MenuIcon className="h-4 w-4" />
              </button>

              <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-xs">
                <span className="hidden text-slate-500 sm:inline">AmberGuard</span>
                <span className="hidden text-slate-600 sm:inline">/</span>
                <span className="truncate font-mono text-[11px] font-medium text-amber-300">
                  {projectId}
                </span>
                <span className="text-slate-600">/</span>
                <span className="truncate font-semibold text-white">{routeMeta.label}</span>
              </nav>
            </div>

            {/* Right: Project Selector, Health, Review Counter, Primary CTA */}
            <div className="flex flex-wrap items-center gap-2">
              <form onSubmit={handleProjectSubmit} className="flex items-center gap-1.5">
                <label className="sr-only" htmlFor="global-project-input">
                  Active Project ID
                </label>
                <input
                  id="global-project-input"
                  list="amberguard-known-projects"
                  type="text"
                  value={projectDraft}
                  onChange={(e) => setProjectDraft(e.target.value)}
                  onBlur={() => {
                    const cleaned = projectDraft.trim();
                    if (cleaned && cleaned !== projectId) onSelectProject(cleaned);
                  }}
                  placeholder="Project ID"
                  className="h-8 w-36 rounded-lg border border-slate-700/80 bg-[#0d1422] px-2.5 font-mono text-[11px] text-slate-200 focus:border-amber-400 focus:outline-none sm:w-44"
                />
                <datalist id="amberguard-known-projects">
                  {knownProjects.map((pid) => (
                    <option key={pid} value={pid} />
                  ))}
                </datalist>
              </form>

              <div className="hidden items-center gap-1.5 rounded-lg border border-slate-800 bg-[#0d1422] px-2 py-1 xl:flex">
                <span className="text-[10px] text-slate-400">Delay $/d</span>
                <input
                  type="number"
                  min={0}
                  step={1000}
                  aria-label="Daily delay cost USD per day"
                  value={dailyDelayCostInput}
                  onChange={(e) => onDailyDelayCostChange(e.target.value)}
                  placeholder="Optional"
                  className="w-20 bg-transparent font-mono text-[11px] text-white placeholder:text-slate-600 focus:outline-none"
                />
              </div>

              <button
                type="button"
                onClick={() => onNavigate("review")}
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-800 bg-[#0d1422] px-2.5 text-xs text-slate-300 transition-colors hover:border-slate-700 hover:text-white"
              >
                <ReviewIcon className="h-3.5 w-3.5 text-amber-400" />
                <span className="hidden sm:inline">Reviews</span>
                <span
                  className={`rounded px-1.5 py-0.2 font-mono text-[10px] font-semibold tabular-nums ${
                    openReviewCount > 0
                      ? "bg-amber-500/20 text-amber-300"
                      : "bg-slate-800 text-slate-400"
                  }`}
                >
                  {openReviewCount}
                </span>
              </button>

              <StatusBadge
                dot
                tone={health?.status === "ok" ? "emerald" : "rose"}
                label={
                  health?.status === "ok"
                    ? "API Healthy"
                    : healthError
                    ? "API Offline"
                    : "Connecting..."
                }
              />

              <Button
                variant="primary"
                size="sm"
                loading={runningWorkflow}
                icon={<PlayIcon className="h-3.5 w-3.5" />}
                onClick={() => onRunCompleteAnalysis()}
              >
                <span className="hidden sm:inline">
                  {runningWorkflow ? "Running Pipeline..." : "Run Complete Analysis"}
                </span>
                <span className="sm:hidden">Run All</span>
              </Button>
            </div>
          </div>
        </header>

        {/* Page Container */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 px-4 py-6 sm:px-6">
          {/* Consistent Page Header */}
          <div className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-800/70 pb-4">
            <div>
              <h1 className="text-xl font-semibold tracking-tight text-white">
                {routeMeta.title}
              </h1>
              <p className="mt-1 text-xs text-slate-400">{routeMeta.subtitle}</p>
            </div>
            {workflowStatusBadge && (
              <StatusBadge
                dot
                tone={
                  workflowStatusBadge === "COMPLETED"
                    ? "emerald"
                    : workflowStatusBadge === "PARTIAL_FAILURE" ||
                      workflowStatusBadge === "FAILED"
                    ? "rose"
                    : "amber"
                }
                label={
                  workflowStatusBadge === "COMPLETED_WITH_BLOCKERS"
                    ? "Workflow: COMPLETED_WITH_BLOCKERS (Approval Pending)"
                    : `Workflow: ${workflowStatusBadge}`
                }
              />
            )}
          </div>

          {/* Global Loading / Progress State */}
          {runningWorkflow && workflowPhase && (
            <AlertBanner
              tone="amber"
              title="Multi-Agent Procurement Pipeline Executing"
              description={workflowPhase}
            />
          )}

          {/* Global Stale Documents / Review Warning */}
          {staleBannerWarnings.length > 0 && (
            <AlertBanner
              tone="amber"
              title="Stale Agent Outputs Detected"
              description={staleBannerWarnings[0]}
              actions={
                <Button
                  variant="primary"
                  size="xs"
                  loading={runningWorkflow}
                  onClick={() => onRunCompleteAnalysis()}
                >
                  Re-Run Complete Analysis
                </Button>
              }
            />
          )}

          {/* Global Error State */}
          {globalError && (
            <ErrorBanner
              message={globalError}
              onRetry={() => {
                onDismissError();
              }}
            />
          )}

          {children}
        </main>
      </div>
    </div>
  );
}
