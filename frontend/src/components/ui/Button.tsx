import type { ButtonHTMLAttributes, ReactNode } from "react";

type ButtonVariant = "primary" | "secondary" | "blue" | "ghost" | "danger";
type ButtonSize = "xs" | "sm" | "md";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  icon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "ag-btn bg-[#FFCC00] text-[#202020] font-bold hover:bg-[#F2BE00]",
  secondary:
    "ag-btn bg-[var(--ag-surface)] text-[var(--ag-ink)] font-semibold hover:bg-[var(--ag-surface-muted)]",
  blue:
    "ag-btn bg-[#2563A6] text-white font-semibold hover:bg-[#1E5390]",
  ghost:
    "ag-btn-flat bg-transparent text-[var(--ag-ink-muted)] font-semibold hover:text-[var(--ag-ink)]",
  danger:
    "ag-btn bg-[var(--ag-rose-bg)] text-[var(--ag-rose-text)] font-bold hover:brightness-95",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  xs: "h-7 px-2.5 text-[11px] rounded-lg gap-1.5",
  sm: "h-9 px-3.5 text-xs rounded-xl gap-2",
  md: "h-10 px-4 text-xs rounded-xl gap-2",
};

export function Button({
  variant = "secondary",
  size = "sm",
  loading = false,
  icon,
  disabled,
  className = "",
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex cursor-pointer items-center justify-center whitespace-nowrap disabled:cursor-not-allowed disabled:opacity-45 ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...rest}
    >
      {loading ? (
        <span
          className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
          aria-hidden="true"
        />
      ) : (
        icon
      )}
      <span>{children}</span>
    </button>
  );
}
