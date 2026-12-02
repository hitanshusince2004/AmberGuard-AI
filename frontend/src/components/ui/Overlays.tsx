import { type ReactNode, useEffect, useState } from "react";
import { CloseIcon } from "./Icons";

interface DrawerProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  eyebrow?: string;
  widthClass?: string;
  headerActions?: ReactNode;
  children: ReactNode;
}

export function Drawer({
  open,
  onClose,
  title,
  subtitle,
  eyebrow,
  widthClass = "max-w-4xl",
  headerActions,
  children,
}: DrawerProps) {
  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#202020]/55"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className={`flex h-full w-full ${widthClass} flex-col border-l-2 border-[var(--ag-border)] bg-[var(--ag-canvas)] text-[var(--ag-ink)] shadow-[-6px_0px_0px_var(--ag-shadow-color)]`}
      >
        <div className="flex items-start justify-between gap-4 border-b-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-6 py-4">
          <div className="min-w-0">
            {eyebrow && (
              <p className="inline-block rounded border border-[var(--ag-border)] bg-[#FFCC00] px-2 py-0.5 font-mono text-[10px] font-bold tracking-wider uppercase text-[#202020]">
                {eyebrow}
              </p>
            )}
            <h2 className="font-display mt-1 truncate text-base font-bold text-[var(--ag-ink)]">
              {title}
            </h2>
            {subtitle && (
              <p className="mt-0.5 truncate text-xs text-[var(--ag-ink-muted)]">
                {subtitle}
              </p>
            )}
          </div>

          <div className="flex items-center gap-2">
            {headerActions}
            <button
              type="button"
              onClick={onClose}
              aria-label="Close panel"
              className="ag-btn inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg bg-[var(--ag-surface)] text-[var(--ag-ink)]"
            >
              <CloseIcon className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
}

interface ModalDialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}

export function ModalDialog({ open, onClose, title, children }: ModalDialogProps) {
  useEffect(() => {
    if (!open) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#202020]/60 p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="ag-card ag-badge-pop w-full max-w-xl p-5">
        <div className="flex items-center justify-between border-b-2 border-[var(--ag-border)] pb-3">
          <h3 className="font-display text-base font-bold text-[var(--ag-ink)]">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="ag-btn rounded-lg bg-[var(--ag-surface)] p-1 text-[var(--ag-ink)]"
          >
            <CloseIcon className="h-4 w-4" />
          </button>
        </div>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  );
}

export function Tooltip({
  content,
  children,
}: {
  content: string;
  children: ReactNode;
}) {
  const [visible, setVisible] = useState(false);

  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}
      {visible && (
        <span
          role="tooltip"
          className="pointer-events-none absolute bottom-full left-1/2 z-40 mb-2 w-60 -translate-x-1/2 rounded-xl border-2 border-[var(--ag-border)] bg-[var(--ag-surface)] px-3 py-2 text-[11px] font-medium leading-snug text-[var(--ag-ink)] shadow-[var(--ag-shadow-sm)]"
        >
          {content}
        </span>
      )}
    </span>
  );
}
