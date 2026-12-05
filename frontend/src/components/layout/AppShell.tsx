import { type FormEvent, type ReactNode, useEffect, useState } from "react";
import { APP_ROUTES, type AppRouteKey, getRouteMeta } from "../../lib/router";
import { formatWorkflowStatus } from "../../lib/statusLabels";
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
  MoonIcon,
  OverviewIcon,
  PlayIcon,
  ReviewIcon,
  ScheduleIcon,
  SunIcon,
} from "../ui/Icons";
import { Tooltip } from "../ui/Overlays";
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
  theme?: "light" | "dark";
  onToggleTheme?: () => void;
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
  theme = "light",
  onToggleTheme,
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
      <nav
        aria-label="Primary sidebar navigation"
        className="flex-1 space-y-5 overflow-y-auto px-3 py-4"
      >
        {sections.map((section) => {
          const items = APP_ROUTES.filter((r) => r.section === section);
          return (
            <div key={section}>
              {!collapsed && (
                <div className="mb-2 px-2.5 font-mono text-[10px] font-bold tracking-widest uppercase text-[var(--ag-ink-subtle)]">
                  {section}
                </div>
              )}
              <div className="space-y-1">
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
                      className={`group flex items-center justify-between rounded-xl px-2.5 py-2 text-xs font-bold transition-all ${
                        isActive
                          ? "border-2 border-[var(--ag-border)] bg-[#FFCC00] text-[#202020] shadow-[var(--ag-shadow-sm)]"
                          : "border-2 border-transparent text-[var(--ag-ink-muted)] hover:border-[var(--ag-border)] hover:bg-[var(--ag-surface-muted)] hover:text-[var(--ag-ink)]"
                      }`}
                    >
                      <span className="flex min-w-0 items-center gap-2.5">
                        <span
                          className={
                            isActive
                              ? "text-[#202020]"
                              : item.key === "bid"
                              ? "text-[#B45309] dark:text-[#FFCC00]"
                              : item.key === "technical"
                              ? "text-[#2563A6]"
                              : item.key === "schedule"
                              ? "text-[#C2410C] dark:text-[#F97316]"
                              : "text-[var(--ag-ink-muted)] group-hover:text-[var(--ag-ink)]"
                          }
                        >
                          {renderRouteIcon(item.key)}
                        </span>
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </span>
                      {!collapsed && item.key === "review" && openReviewCount > 0 && (
                        <span
                          className={`rounded-md border px-1.5 py-0.2 font-mono text-[10px] font-bold tabular-nums ${
                            isActive
                              ? "border-[#202020] bg-[#202020] text-[#FFCC00]"
                              : "border-[var(--ag-border)] bg-[#FFCC00] text-[#202020]"
                          }`}
                        >
                          {openReviewCount}
                        </span>
                      )}
                      {collapsed && item.key === "review" && openReviewCount > 0 && (
                        <span className="h-2 w-2 rounded-full border border-[var(--ag-border)] bg-[#FFCC00]" />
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
    <div className="ag-canvas-dots flex min-h-screen text-[var(--ag-ink)]">
      {/* Desktop Collapsible Sidebar */}
      <aside
        className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r-2 border-[var(--ag-border)] bg-[var(--ag-surface)] transition-all duration-200 lg:flex ${
          sidebarCollapsed ? "w-[72px]" : "w-64"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b-2 border-[var(--ag-border)] bg-[#FFCC00]/25 px-3.5">
          <a
            href="/"
            title="Return to Product Home (/)"
            onClick={(e) => {
              e.preventDefault();
              onNavigate("landing");
            }}
            className="flex min-w-0 items-center gap-2.5"
          >
            <BrandShieldIcon className="h-7 w-7 shrink-0" />
            {!sidebarCollapsed && (
              <div className="min-w-0">
                <div className="font-display truncate text-sm font-bold tracking-tight text-[var(--ag-ink)]">
                  AmberGuard AI
                </div>
                <div className="truncate font-mono text-[10px] font-bold uppercase text-[var(--ag-ink-muted)]">
                  Industrial Agents
                </div>
              </div>
            )}
          </a>

          <button
            type="button"
            onClick={() => setSidebarCollapsed((c) => !c)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="ag-btn inline-flex h-7 w-7 cursor-pointer items-center justify-center rounded-lg bg-[var(--ag-surface)] text-[var(--ag-ink)]"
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
          <div className="m-3 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] p-3 text-[11px] shadow-[var(--ag-shadow-sm)]">
            <div className="font-display font-bold text-[#202020]">
              Kaya Grand Challenge 2026
            </div>
            <div className="mt-0.5 font-medium text-[#4b4943]">
              Track 03 • Evidence-Backed AI
            </div>
          </div>
        )}
      </aside>

      {/* Mobile / Tablet Slide-Over Sidebar */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 flex bg-[#202020]/60 lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMobileMenuOpen(false);
          }}
        >
          <aside className="flex h-full w-64 flex-col border-r-2 border-[var(--ag-border)] bg-[var(--ag-surface)]">
            <div className="flex h-16 items-center justify-between border-b-2 border-[var(--ag-border)] bg-[#FFCC00]/30 px-4">
              <div className="flex items-center gap-2.5">
                <BrandShieldIcon className="h-6 w-6" />
                <span className="font-display text-sm font-bold text-[var(--ag-ink)]">
                  AmberGuard AI
                </span>
              </div>
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                aria-label="Close navigation"
                className="ag-btn rounded-lg bg-[var(--ag-surface)] p-1 text-[var(--ag-ink)]"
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
        {/* Sticky Command Top Bar */}
        <header className="sticky top-0 z-30 border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface)]">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            {/* Left: Mobile Trigger + Breadcrumb */}
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                aria-label="Open navigation menu"
                className="ag-btn inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-[var(--ag-surface)] text-[var(--ag-ink)] lg:hidden"
              >
                <MenuIcon className="h-4 w-4" />
              </button>

              <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-xs">
                <button
                  type="button"
                  onClick={() => onNavigate("landing")}
                  className="hidden cursor-pointer font-bold text-[var(--ag-ink-muted)] hover:text-[var(--ag-ink)] hover:underline sm:inline"
                >
                  AmberGuard
                </button>
                <span className="hidden text-[var(--ag-ink-subtle)] sm:inline">/</span>
                <span className="truncate rounded-md border border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] px-1.5 py-0.5 font-mono text-[11px] font-bold text-[#202020]">
                  {projectId}
                </span>
                <span className="text-[var(--ag-ink-subtle)]">/</span>
                <span className="font-display truncate font-bold text-[var(--ag-ink)]">
                  {routeMeta.label}
                </span>
              </nav>
            </div>

            {/* Right: Project Selector, Delay Input, Reviews, Health, Theme Switcher, Run CTA */}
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
                  className="ag-input h-8 w-36 px-2.5 font-mono text-[11px] font-semibold sm:w-44"
                />
                <datalist id="amberguard-known-projects">
                  {knownProjects.map((pid) => (
                    <option key={pid} value={pid} />
                  ))}
                </datalist>
              </form>

              <div className="hidden items-center gap-1.5 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-2.5 py-1 xl:flex">
                <span className="text-[10px] font-bold uppercase text-[var(--ag-ink-muted)]">
                  Delay $/d
                </span>
                <input
                  type="number"
                  min={0}
                  step={1000}
                  aria-label="Daily delay cost USD per day"
                  value={dailyDelayCostInput}
                  onChange={(e) => onDailyDelayCostChange(e.target.value)}
                  placeholder="Optional"
                  className="w-20 bg-transparent font-mono text-[11px] font-bold text-[var(--ag-ink)] placeholder:text-[var(--ag-ink-subtle)] focus:outline-none"
                />
              </div>

              <button
                type="button"
                onClick={() => onNavigate("review")}
                className="ag-btn inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-xl bg-[var(--ag-surface)] px-2.5 text-xs font-bold text-[var(--ag-ink)]"
              >
                <ReviewIcon className="h-3.5 w-3.5 text-[#2563A6]" />
                <span className="hidden sm:inline">Reviews</span>
                <span
                  className={`rounded-md border border-[var(--ag-border)] px-1.5 py-0.2 font-mono text-[10px] font-bold tabular-nums ${
                    openReviewCount > 0
                      ? "bg-[#FFCC00] text-[#202020]"
                      : "bg-[var(--ag-surface-muted)] text-[var(--ag-ink-muted)]"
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

              {onToggleTheme && (
                <button
                  type="button"
                  onClick={onToggleTheme}
                  aria-label={`Switch to ${theme === "light" ? "dark" : "light"} theme`}
                  title={`Theme: ${theme === "light" ? "Industrial Cream (Light)" : "Control Dark"}`}
                  className="ag-btn inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-xl bg-[var(--ag-surface-muted)] px-2.5 text-[11px] font-bold text-[var(--ag-ink)]"
                >
                  {theme === "light" ? (
                    <MoonIcon className="h-3.5 w-3.5" />
                  ) : (
                    <SunIcon className="h-3.5 w-3.5 text-[#FFCC00]" />
                  )}
                  <span className="hidden md:inline">
                    {theme === "light" ? "Dark" : "Cream"}
                  </span>
                </button>
              )}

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
          {/* Page Header */}
          <div className="flex flex-wrap items-end justify-between gap-4 border-b-2 border-[var(--ag-border)] pb-4">
            <div>
              <h1 className="font-display text-2xl font-bold tracking-tight text-[var(--ag-ink)]">
                {routeMeta.title}
              </h1>
              <p className="mt-1 text-xs font-medium text-[var(--ag-ink-muted)]">
                {routeMeta.subtitle}
              </p>
            </div>
            {workflowStatusBadge &&
              (() => {
                const wfInfo = formatWorkflowStatus(workflowStatusBadge);
                return (
                  <Tooltip content={`Backend status code: ${wfInfo.code}`}>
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
                      label={wfInfo.label}
                    />
                  </Tooltip>
                );
              })()}
          </div>

          {/* Global Loading / Progress Banner */}
          {runningWorkflow && workflowPhase && (
            <AlertBanner
              tone="amber"
              title="Multi-Agent Procurement Pipeline Executing"
              description={workflowPhase}
            />
          )}

          {/* Public Demo Synthetic-Only Safety Notice */}
          {health?.public_demo_mode && (
            <AlertBanner
              tone="amber"
              title="Public Demo Mode — Synthetic Procurement Documents Only"
              description="External LLM APIs are disabled and custom uploads/review mutations are restricted. Do not upload confidential, proprietary, or regulated procurement information."
            />
          )}

          {/* Global Stale Documents Warning */}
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

          {/* Global Error Banner */}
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
