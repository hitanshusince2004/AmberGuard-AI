import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function BaseIcon({ children, className = "h-4 w-4", ...rest }: IconProps) {
  return (
    <svg
      viewBox="0 0 20 20"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
      {...rest}
    >
      {children}
    </svg>
  );
}

export function BrandShieldIcon(props: IconProps) {
  return (
    <svg
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className={props.className || "h-7 w-7"}
    >
      <path
        d="M14 2.5L4.5 6.4v6.3c0 5.9 4 11.3 9.5 12.8 5.5-1.5 9.5-6.9 9.5-12.8V6.4L14 2.5z"
        fill="#FFCC00"
        stroke="#202020"
        strokeWidth="2.3"
        strokeLinejoin="round"
      />
      <path
        d="M9.8 14l2.7 2.8 5.7-5.9"
        stroke="#202020"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SunIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <circle cx="10" cy="10" r="3.4" />
      <path d="M10 2.5v1.6M10 15.9v1.6M4.7 4.7l1.1 1.1M14.2 14.2l1.1 1.1M2.5 10h1.6M15.9 10h1.6M4.7 15.3l1.1-1.1M14.2 5.8l1.1-1.1" />
    </BaseIcon>
  );
}

export function MoonIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M15.8 11.9A6.2 6.2 0 0 1 8.1 4.2a6.2 6.2 0 1 0 7.7 7.7Z" />
    </BaseIcon>
  );
}

export function OverviewIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <rect x="3" y="3" width="6" height="6" rx="1.2" />
      <rect x="11" y="3" width="6" height="4" rx="1.2" />
      <rect x="3" y="11" width="6" height="6" rx="1.2" />
      <rect x="11" y="9" width="6" height="8" rx="1.2" />
    </BaseIcon>
  );
}

export function DocumentsIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M5.5 2.5h6l4 4v11a1 1 0 01-1 1h-9a1 1 0 01-1-1v-14a1 1 0 011-1z" />
      <path d="M11.5 2.5v4h4" />
      <path d="M7.5 10h5M7.5 13h5" />
    </BaseIcon>
  );
}

export function BidIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M4 15.5V9.5M8.5 15.5V5.5M13 15.5V11M17 15.5V7.5" />
      <path d="M2.5 17.5h15" />
    </BaseIcon>
  );
}

export function ComplianceIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M10 2.5l6.5 2.6v4.6c0 4.1-2.8 7.5-6.5 8.5-3.7-1-6.5-4.4-6.5-8.5V5.1L10 2.5z" />
      <path d="M7.5 10.2l1.8 1.8 3.5-3.6" />
    </BaseIcon>
  );
}

export function ScheduleIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <circle cx="4.5" cy="5.5" r="2" />
      <circle cx="15.5" cy="5.5" r="2" />
      <circle cx="10" cy="14.5" r="2" />
      <path d="M6.5 5.5h7M5.5 7.2l3.3 5.5M14.5 7.2l-3.3 5.5" />
    </BaseIcon>
  );
}

export function DecisionIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M10 3v14M4.5 7.5h11" />
      <path d="M3 12l1.5-4.5L6 12a2 2 0 01-3 0z" />
      <path d="M14 12l1.5-4.5L17 12a2 2 0 01-3 0z" />
      <path d="M6.5 17h7" />
    </BaseIcon>
  );
}

export function ReviewIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M3.5 5a1.5 1.5 0 011.5-1.5h10A1.5 1.5 0 0116.5 5v7.5a1.5 1.5 0 01-1.5 1.5H8l-3.5 3v-3H5A1.5 1.5 0 013.5 12.5V5z" />
      <path d="M7.5 8.5h5M7.5 11h3" />
    </BaseIcon>
  );
}

export function AuditIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <circle cx="10" cy="10" r="7" />
      <path d="M10 6v4l2.8 1.8" />
    </BaseIcon>
  );
}

export function McpIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M7 6.5L3.5 10 7 13.5M13 6.5L16.5 10 13 13.5M11 4.5l-2 11" />
    </BaseIcon>
  );
}

export function UploadIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M10 13V4.5M6.5 8L10 4.5 13.5 8" />
      <path d="M3.5 14v1.5a1.5 1.5 0 001.5 1.5h10a1.5 1.5 0 001.5-1.5V14" />
    </BaseIcon>
  );
}

export function SearchIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <circle cx="8.8" cy="8.8" r="5.3" />
      <path d="M13 13l3.8 3.8" />
    </BaseIcon>
  );
}

export function ChevronLeftIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M12.5 5l-5 5 5 5" />
    </BaseIcon>
  );
}

export function ChevronRightIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M7.5 5l5 5-5 5" />
    </BaseIcon>
  );
}

export function CloseIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M5 5l10 10M15 5L5 15" />
    </BaseIcon>
  );
}

export function MenuIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M3.5 5.5h13M3.5 10h13M3.5 14.5h13" />
    </BaseIcon>
  );
}

export function CopyIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <rect x="6.5" y="6.5" width="9.5" height="9.5" rx="1.5" />
      <path d="M4 13.5V4.5A1.5 1.5 0 015.5 3h9" />
    </BaseIcon>
  );
}

export function CheckIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M4.5 10.5l3.5 3.5 7.5-8" />
    </BaseIcon>
  );
}

export function PlayIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M6 4.5l9.5 5.5L6 15.5V4.5z" />
    </BaseIcon>
  );
}

export function ExternalEyeIcon(props: IconProps) {
  return (
    <BaseIcon {...props}>
      <path d="M2.5 10s2.8-5 7.5-5 7.5 5 7.5 5-2.8 5-7.5 5-7.5-5-7.5-5z" />
      <circle cx="10" cy="10" r="2" />
    </BaseIcon>
  );
}
