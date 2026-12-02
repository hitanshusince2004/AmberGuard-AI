import type { ReactNode } from "react";
import { CloseIcon } from "./Icons";

export function SkeletonBlock({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`animate-pulse rounded-md bg-slate-800/70 ${className}`} />;
}

export function WorkspaceSkeleton() {
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <SkeletonBlock className="h-20 rounded-xl" />
        <SkeletonBlock className="h-20 rounded-xl" />
        <SkeletonBlock className="h-20 rounded-xl" />
        <SkeletonBlock className="h-20 rounded-xl" />
      </div>
      <SkeletonBlock className="h-64 rounded-xl" />
      <SkeletonBlock className="h-48 rounded-xl" />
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
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-[#0d1422]/60 px-6 py-10 text-center">
      {icon && (
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-lg border border-slate-800 bg-[#141c2b] text-amber-400">
          {icon}
        </div>
      )}
      <h3 className="text-sm font-semibold text-white">{title}</h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-400">{description}</p>
      {action && <div className="mt-4 flex flex-wrap justify-center gap-2">{action}</div>}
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
    rose: "border-rose-500/35 bg-rose-950/25 text-rose-200",
    amber: "border-amber-500/35 bg-amber-950/20 text-amber-100",
    emerald: "border-emerald-500/35 bg-emerald-950/20 text-emerald-100",
    sky: "border-sky-500/35 bg-sky-950/20 text-sky-100",
  };
  return (
    <div className={`rounded-xl border px-4 py-3 text-xs ${styles[tone]}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="font-semibold">{title}</div>
          {description && <div className="mt-0.5 text-slate-300">{description}</div>}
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
            className="rounded-md border border-rose-400/40 bg-rose-500/15 px-2.5 py-1 text-[11px] font-medium text-rose-100 hover:bg-rose-500/25"
          >
            Retry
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
    emerald: "border-emerald-500/40 bg-[#0d1f1d] text-emerald-200",
    rose: "border-rose-500/40 bg-[#221017] text-rose-200",
    amber: "border-amber-500/40 bg-[#20190c] text-amber-200",
  }[tone];

  return (
    <div
      role="status"
      className={`fixed right-5 bottom-5 z-50 flex max-w-md items-start gap-3 rounded-xl border px-4 py-3 text-xs shadow-2xl ${cls}`}
    >
      <span className="flex-1 leading-relaxed">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss notification"
        className="rounded p-0.5 opacity-70 hover:opacity-100"
      >
        <CloseIcon className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
