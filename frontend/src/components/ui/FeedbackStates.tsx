import type { ReactNode } from "react";
import { CloseIcon } from "./Icons";

export function SkeletonBlock({ className = "h-4 w-full" }: { className?: string }) {
  return (
    <div
      className={`animate-pulse rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] ${className}`}
    />
  );
}

export function WorkspaceSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <SkeletonBlock className="h-24 rounded-2xl" />
        <SkeletonBlock className="h-24 rounded-2xl" />
        <SkeletonBlock className="h-24 rounded-2xl" />
        <SkeletonBlock className="h-24 rounded-2xl" />
      </div>
      <SkeletonBlock className="h-64 rounded-2xl" />
      <SkeletonBlock className="h-48 rounded-2xl" />
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div
      className="ag-card ag-card-enter flex flex-col items-center justify-center border-dashed px-6 py-10 text-center"
      style={{ backgroundColor: "var(--ag-surface)" }}
    >
      {icon && (
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl border-2 border-[var(--ag-border)] bg-[#FFCC00] text-[#202020] shadow-[var(--ag-shadow-sm)]">
          {icon}
        </div>
      )}
      <h3 className="font-display text-base font-bold text-[var(--ag-ink)]">{title}</h3>
      <p className="mt-1.5 max-w-md text-xs leading-relaxed text-[var(--ag-ink-muted)]">
        {description}
      </p>
      {action && <div className="mt-4 flex flex-wrap justify-center gap-2.5">{action}</div>}
    </div>
  );
}

export function AlertBanner({
  tone = "rose",
  title,
  description,
  actions,
}: {
  tone?: "rose" | "amber" | "emerald" | "sky";
  title: string;
  description?: string | ReactNode;
  actions?: ReactNode;
}) {
  const styles = {
    rose: "bg-[var(--ag-rose-bg)] text-[var(--ag-rose-text)]",
    amber: "bg-[var(--ag-yellow-tint)] text-[var(--ag-ink)]",
    emerald: "bg-[var(--ag-emerald-bg)] text-[var(--ag-emerald-text)]",
    sky: "bg-[var(--ag-sky-bg)] text-[var(--ag-sky-text)]",
  };
  return (
    <div
      className={`rounded-2xl border-2 border-[var(--ag-border)] px-4 py-3 text-xs shadow-[var(--ag-shadow-sm)] ${styles[tone]}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="font-display font-bold">{title}</div>
          {description && (
            <div className="mt-0.5 leading-relaxed opacity-90">{description}</div>
          )}
        </div>
        {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
      </div>
    </div>
  );
}

export function ErrorBanner({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <AlertBanner
      tone="rose"
      title="Operation Error"
      description={message}
      actions={
        onRetry ? (
          <button
            type="button"
            onClick={onRetry}
            className="ag-btn rounded-lg bg-[var(--ag-surface)] px-3 py-1 text-[11px] font-bold text-[var(--ag-ink)]"
          >
            Dismiss
          </button>
        ) : undefined
      }
    />
  );
}

export function ToastBanner({
  tone = "emerald",
  message,
  onDismiss,
}: {
  tone?: "emerald" | "rose" | "amber";
  message: string | null;
  onDismiss: () => void;
}) {
  if (!message) return null;
  const cls = {
    emerald: "bg-[var(--ag-emerald-bg)] text-[var(--ag-emerald-text)]",
    rose: "bg-[var(--ag-rose-bg)] text-[var(--ag-rose-text)]",
    amber: "bg-[#FFCC00] text-[#202020]",
  }[tone];

  return (
    <div
      role="status"
      className={`ag-badge-pop fixed right-5 bottom-5 z-50 flex max-w-md items-start gap-3 rounded-2xl border-2 border-[var(--ag-border)] px-4 py-3 text-xs font-semibold shadow-[var(--ag-shadow-lg)] ${cls}`}
    >
      <span className="flex-1 leading-relaxed">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="rounded-lg border border-transparent p-0.5 hover:border-[var(--ag-border)]"
      >
        <CloseIcon className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
