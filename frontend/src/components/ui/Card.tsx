import type { ReactNode } from "react";

interface CardProps {
  children: ReactNode;
  className?: string;
  padded?: boolean;
}

export function Card({ children, className = "", padded = true }: CardProps) {
  return (
    <section
      className={`rounded-xl border border-slate-800/80 bg-[#0d1422] ${
        padded ? "p-5" : ""
      } ${className}`}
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
          <p className="text-[11px] font-semibold tracking-wider text-amber-400 uppercase">
            {eyebrow}
          </p>
        )}
        <h2 className="text-sm font-semibold tracking-tight text-slate-100">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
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
  default: "text-white",
  emerald: "text-emerald-300",
  amber: "text-amber-300",
  rose: "text-rose-300",
};

export function StatTile({
  label,
  value,
  hint,
  tone = "default",
  onClick,
}: StatTileProps) {
  const inner = (
    <>
      <div className="text-[11px] font-medium text-slate-400">{label}</div>
      <div className={`mt-1 truncate text-lg font-semibold tabular-nums ${TONE_MAP[tone]}`}>
        {value}
      </div>
      {hint && <div className="mt-0.5 truncate text-[11px] text-slate-500">{hint}</div>}
    </>
  );

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        className="w-full rounded-xl border border-slate-800/80 bg-[#0d1422] p-3.5 text-left transition-colors hover:border-slate-700 hover:bg-[#11192b]"
      >
        {inner}
      </button>
    );
  }

  return (
    <div className="rounded-xl border border-slate-800/80 bg-[#0d1422] p-3.5">
      {inner}
    </div>
  );
}
