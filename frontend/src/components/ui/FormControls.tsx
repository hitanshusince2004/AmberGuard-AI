import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

const INPUT_BASE =
  "ag-input w-full px-3 py-2 text-xs font-medium text-[var(--ag-ink)] placeholder:text-[var(--ag-ink-subtle)] disabled:opacity-50";

export function TextInput({
  label,
  className = "",
  ...rest
}: { label?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1 block text-[11px] font-bold tracking-wide text-[var(--ag-ink-muted)]">
          {label}
        </span>
      )}
      <input className={`${INPUT_BASE} ${className}`} {...rest} />
    </label>
  );
}

export function SelectInput({
  label,
  children,
  className = "",
  ...rest
}: { label?: string; children: ReactNode } & SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1 block text-[11px] font-bold tracking-wide text-[var(--ag-ink-muted)]">
          {label}
        </span>
      )}
      <select className={`${INPUT_BASE} ${className}`} {...rest}>
        {children}
      </select>
    </label>
  );
}

export function TextareaInput({
  label,
  className = "",
  ...rest
}: { label?: string } & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1 block text-[11px] font-bold tracking-wide text-[var(--ag-ink-muted)]">
          {label}
        </span>
      )}
      <textarea className={`${INPUT_BASE} ${className}`} {...rest} />
    </label>
  );
}

export interface TabOption<T extends string> {
  key: T;
  label: string;
  count?: number;
}

export function Tabs<T extends string>({
  options,
  value,
  onChange,
  ariaLabel = "Section tabs",
}: {
  options: TabOption<T>[];
  value: T;
  onChange: (key: T) => void;
  ariaLabel?: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className="inline-flex flex-wrap items-center gap-1 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] p-1"
    >
      {options.map((opt) => {
        const active = opt.key === value;
        return (
          <button
            key={opt.key}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(opt.key)}
            className={`inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-bold transition-colors ${
              active
                ? "border-2 border-[var(--ag-border)] bg-[#FFCC00] text-[#202020] shadow-[var(--ag-shadow-sm)]"
                : "border-2 border-transparent text-[var(--ag-ink-muted)] hover:bg-[var(--ag-surface)] hover:text-[var(--ag-ink)]"
            }`}
          >
            <span>{opt.label}</span>
            {opt.count !== undefined && (
              <span
                className={`rounded-md px-1.5 py-0.2 font-mono text-[10px] font-bold ${
                  active
                    ? "bg-[#202020] text-[#FFCC00]"
                    : "border border-[var(--ag-border)] bg-[var(--ag-surface)] text-[var(--ag-ink)]"
                }`}
              >
                {opt.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function DataTableWrapper({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`w-full overflow-x-auto rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] ${className}`}
    >
      {children}
    </div>
  );
}
