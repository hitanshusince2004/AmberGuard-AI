import type { CSSProperties, ReactNode } from "react";

interface CardProps {
  children: ReactNode;
  className?: string;
  padded?: boolean;
  style?: CSSProperties;
}

export function Card({ children, className = "", padded = true, style }: CardProps) {
  return (
    <section
      style={style}
      className={`ag-card ag-card-enter ${padded ? "p-5" : ""} ${className}`}
    >
      {children}
    </section>
  );
}

interface CardHeaderProps {
  eyebrow?: string;
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  className?: string;
}

export function CardHeader({
  eyebrow,
  title,
  subtitle,
  actions,
  className = "",
}: CardHeaderProps) {
  return (
    <div className={`flex flex-wrap items-start justify-between gap-3 ${className}`}>
      <div className="min-w-0">
        {eyebrow && (
          <p className="inline-block rounded-md border border-[var(--ag-border)] bg-[var(--ag-yellow-tint)] px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase text-[var(--ag-ink)]">
            {eyebrow}
          </p>
        )}
        <h2 className="font-display mt-1.5 text-base font-bold tracking-tight text-[var(--ag-ink)]">
          {title}
        </h2>
        {subtitle && (
          <p className="mt-0.5 text-xs leading-relaxed text-[var(--ag-ink-muted)]">
            {subtitle}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export interface StatTileProps {
  label: string;
  value: string | number;
  hint?: string;
  tone?: "default" | "emerald" | "amber" | "rose";
  onClick?: () => void;
}

const TONE_MAP = {
  default: {
    text: "text-[var(--ag-ink)]",
    accent: "bg-[var(--ag-surface-muted)]",
  },
  emerald: {
    text: "text-[var(--ag-emerald-text)]",
    accent: "bg-[var(--ag-emerald-bg)]",
  },
  amber: {
    text: "text-[var(--ag-amber-text)]",
    accent: "bg-[var(--ag-amber-bg)]",
  },
  rose: {
    text: "text-[var(--ag-rose-text)]",
    accent: "bg-[var(--ag-rose-bg)]",
  },
};

export function StatTile({
  label,
  value,
  hint,
  tone = "default",
  onClick,
}: StatTileProps) {
  const styling = TONE_MAP[tone];
  const inner = (
    <div className="flex h-full flex-col justify-between gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-bold tracking-wide uppercase text-[var(--ag-ink-muted)]">
          {label}
        </span>
        <span
          className={`h-2.5 w-2.5 shrink-0 rounded-full border border-[var(--ag-border)] ${styling.accent}`}
        />
      </div>
      <div
        className={`font-display truncate text-xl font-bold tracking-tight tabular-nums ${styling.text}`}
      >
        {value}
      </div>
      {hint && (
        <div className="truncate text-[11px] font-medium text-[var(--ag-ink-subtle)]">
          {hint}
        </div>
      )}
    </div>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="ag-card-interactive w-full cursor-pointer p-3.5 text-left"
      >
        {inner}
      </button>
    );
  }

  return <div className="ag-card p-3.5">{inner}</div>;
}
