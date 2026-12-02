import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from "react";

const INPUT_BASE =
  "w-full rounded-lg border border-slate-700/80 bg-[#090d16] px-3 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 transition-colors focus:border-amber-400 focus:outline-none disabled:opacity-50";

export function TextInput({
  label,
  className = "",
  ...rest
}: { label?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block">
      {label && (
        <span className="mb-1 block text-[11px] font-medium text-slate-400">{label}</span>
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
        <span className="mb-1 block text-[11px] font-medium text-slate-400">{label}</span>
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
        <span className="mb-1 block text-[11px] font-medium text-slate-400">{label}</span>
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
      className="inline-flex flex-wrap items-center gap-1 rounded-lg border border-slate-800/80 bg-[#090d16] p-1"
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
            className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              active
                ? "bg-amber-500 text-slate-950 font-semibold"
                : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
            }`}
          >
            <span>{opt.label}</span>
            {opt.count !== undefined && (
              <span
                className={`rounded px-1.5 py-0.2 font-mono text-[10px] ${
                  active
                    ? "bg-slate-950/20 text-slate-950"
                    : "bg-slate-800 text-slate-400"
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
      className={`w-full overflow-x-auto rounded-lg border border-slate-800/70 bg-[#090d16]/50 ${className}`}
    >
      {children}
    </div>
  );
}
