import { AGENT_PROFILES, type MascotId, type MascotVisualState, STATE_LABELS } from "../../lib/agents";
import { StatusBadge, type BadgeTone } from "../ui/StatusBadge";

interface MascotIllustrationProps {
  agent: MascotId;
  state?: MascotVisualState;
  size?: "sm" | "md" | "lg" | "xl";
  className?: string;
}

const SIZE_PX: Record<"sm" | "md" | "lg" | "xl", number> = {
  sm: 52,
  md: 76,
  lg: 124,
  xl: 156,
};

function StateOverlayBadge({ state }: { state: MascotVisualState }) {
  if (state === "idle") return null;

  if (state === "running") {
    return (
      <g className="ag-warning-pulse">
        <circle cx="96" cy="96" r="15" fill="#FFCC00" stroke="#202020" strokeWidth="2.5" />
        <path
          d="M90 96a6 6 0 0 1 10.5-4M102 96a6 6 0 0 1-10.5 4"
          fill="none"
          stroke="#202020"
          strokeWidth="2.4"
          strokeLinecap="round"
        />
      </g>
    );
  }

  if (state === "completed") {
    return (
      <g className="ag-badge-pop">
        <circle cx="96" cy="96" r="15" fill="#16A34A" stroke="#202020" strokeWidth="2.5" />
        <path
          d="M89.5 96.2l4.2 4.2 8.8-8.8"
          fill="none"
          stroke="#FFFFFF"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
    );
  }

  if (state === "warning") {
    return (
      <g className="ag-warning-pulse">
        <path
          d="M96 81 L111 108 H81 Z"
          fill="#FFCC00"
          stroke="#202020"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        <path
          d="M96 90v7M96 101.5v.8"
          stroke="#202020"
          strokeWidth="2.6"
          strokeLinecap="round"
        />
      </g>
    );
  }

  return (
    <g className="ag-badge-pop">
      <circle cx="96" cy="96" r="15" fill="#DC2626" stroke="#202020" strokeWidth="2.5" />
      <path
        d="M90.5 90.5l11 11M101.5 90.5l-11 11"
        stroke="#FFFFFF"
        strokeWidth="2.8"
        strokeLinecap="round"
      />
    </g>
  );
}

/**
 * Original industrial robot mascots for AmberGuard AI:
 * - Bolt (#FFCC00): Safety helmet, calculator keypad & quotation documents
 * - Atlas (#2563A6): Engineering helmet, safety shield & rolled blueprint
 * - Chrono (#F97316): Orange stopwatch helmet, analog gauge & schedule board
 */
export function MascotIllustration({
  agent,
  state = "idle",
  size = "lg",
  className = "",
}: MascotIllustrationProps) {
  const px = SIZE_PX[size];
  const motionCls =
    state === "running"
      ? "ag-mascot-running"
      : state === "idle" || state === "completed" || state === "warning"
      ? "ag-mascot-idle"
      : "";

  const isFailed = state === "failed";
  const isRunning = state === "running";

  const bodyColor =
    agent === "bolt" ? "#FFCC00" : agent === "atlas" ? "#2563A6" : "#F97316";
  const secondaryColor =
    agent === "bolt" ? "#FFE680" : agent === "atlas" ? "#60A5FA" : "#FED7AA";
  const visorAccent =
    isFailed ? "#EF4444" : state === "completed" ? "#22C55E" : secondaryColor;

  return (
    <svg
      width={px}
      height={px}
      viewBox="0 0 120 120"
      role="img"
      aria-label={`${AGENT_PROFILES[agent].name} mascot (${STATE_LABELS[state].label})`}
      className={`ag-mascot-interactive shrink-0 overflow-visible ${motionCls} ${className}`}
    >
      {/* Offset Ground Shadow */}
      <ellipse cx="58" cy="111" rx="34" ry="5.5" fill="#202020" opacity="0.2" />

      {/* Robot Antenna / Helmet Top Crest */}
      <line x1="60" y1="8" x2="60" y2="17" stroke="#202020" strokeWidth="3" strokeLinecap="round" />
      <circle
        cx="60"
        cy="7"
        r="4"
        fill={isRunning ? "#FFCC00" : isFailed ? "#EF4444" : "#22C55E"}
        stroke="#202020"
        strokeWidth="2.2"
      />

      {/* Torso */}
      <rect
        x="30"
        y="62"
        width="56"
        height="40"
        rx="12"
        fill={bodyColor}
        stroke="#202020"
        strokeWidth="2.8"
      />

      {/* Left Arm + Character-Specific Industrial Prop */}
      {agent === "bolt" && (
        <g>
          {/* Quotation Sheet Stack held on left */}
          <rect
            x="9"
            y="58"
            width="23"
            height="30"
            rx="4"
            fill="#FFFEF8"
            stroke="#202020"
            strokeWidth="2.4"
            transform="rotate(-8 20 73)"
          />
          <line x1="14" y1="65" x2="27" y2="63" stroke="#202020" strokeWidth="2" strokeLinecap="round" />
          <line x1="14" y1="71" x2="26" y2="69" stroke="#202020" strokeWidth="2" strokeLinecap="round" />
          <line x1="15" y1="77" x2="24" y2="76" stroke="#2563A6" strokeWidth="2.2" strokeLinecap="round" />
          {/* Live document scanning laser sweep when Bolt is running */}
          {isRunning && (
            <line
              x1="11"
              y1="66"
              x2="29"
              y2="66"
              stroke="#FFCC00"
              strokeWidth="2.8"
              strokeLinecap="round"
              className="ag-doc-scan-line"
            />
          )}
          {/* Right Arm */}
          <path d="M86 73 L97 66" stroke="#202020" strokeWidth="5" strokeLinecap="round" />
          <circle cx="98" cy="65" r="4.5" fill="#FFFEF8" stroke="#202020" strokeWidth="2.2" />
          {/* Calculator Chest Module */}
          <rect x="39" y="69" width="38" height="26" rx="5" fill="#FFFEF8" stroke="#202020" strokeWidth="2.2" />
          <rect x="43" y="73" width="30" height="7" rx="2" fill="#202020" />
          <rect x="44" y="83" width="6" height="4" rx="1" fill="#FFCC00" stroke="#202020" strokeWidth="1.2" />
          <rect x="53" y="83" width="6" height="4" rx="1" fill="#2563A6" stroke="#202020" strokeWidth="1.2" />
          <rect x="62" y="83" width="9" height="9" rx="1" fill="#16A34A" stroke="#202020" strokeWidth="1.2" />
          <rect x="44" y="89" width="6" height="4" rx="1" fill="#EFE7C2" stroke="#202020" strokeWidth="1.2" />
          <rect x="53" y="89" width="6" height="4" rx="1" fill="#EFE7C2" stroke="#202020" strokeWidth="1.2" />
        </g>
      )}

      {agent === "atlas" && (
        <g>
          {/* Technical Safety Shield held on left */}
          <path
            d="M21 56 L33 61 V74 C33 83 27 90 21 93 C15 90 9 83 9 74 V61 Z"
            fill="#FFFEF8"
            stroke="#202020"
            strokeWidth="2.5"
            strokeLinejoin="round"
          />
          <path
            d="M16 74 L20 78 L27 70"
            fill="none"
            stroke="#16A34A"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Engineering Blueprint Tube on right */}
          <rect
            x="87"
            y="55"
            width="13"
            height="34"
            rx="5"
            fill="#DBEAFE"
            stroke="#202020"
            strokeWidth="2.4"
            transform="rotate(10 93 72)"
          />
          <line x1="89" y1="63" x2="99" y2="65" stroke="#2563A6" strokeWidth="2" />
          <line x1="88" y1="81" x2="97" y2="83" stroke="#2563A6" strokeWidth="2" />
          {isRunning && (
            <line
              x1="43"
              y1="74"
              x2="73"
              y2="74"
              stroke="#2563A6"
              strokeWidth="2.5"
              strokeLinecap="round"
              className="ag-doc-scan-line"
            />
          )}
          {/* Chest Engineering Spec Meter */}
          <rect x="39" y="69" width="38" height="25" rx="5" fill="#FFFEF8" stroke="#202020" strokeWidth="2.2" />
          <line x1="44" y1="76" x2="72" y2="76" stroke="#2563A6" strokeWidth="2.5" strokeLinecap="round" />
          <line x1="44" y1="82" x2="66" y2="82" stroke="#202020" strokeWidth="2.2" strokeLinecap="round" />
          <line x1="44" y1="88" x2="58" y2="88" stroke="#16A34A" strokeWidth="2.2" strokeLinecap="round" />
        </g>
      )}

      {agent === "chrono" && (
        <g>
          {/* Project Schedule Board on left */}
          <rect
            x="8"
            y="59"
            width="24"
            height="28"
            rx="4"
            fill="#FFFEF8"
            stroke="#202020"
            strokeWidth="2.4"
            transform="rotate(-5 20 73)"
          />
          <rect x="13" y="65" width="9" height="3.5" rx="1.5" fill="#2563A6" />
          <rect x="17" y="71" width="11" height="3.5" rx="1.5" fill="#F97316" />
          <rect x="13" y="77" width="13" height="3.5" rx="1.5" fill="#16A34A" />
          {isRunning && (
            <line
              x1="10"
              y1="66"
              x2="29"
              y2="66"
              stroke="#F97316"
              strokeWidth="2.5"
              strokeLinecap="round"
              className="ag-doc-scan-line"
            />
          )}
          {/* Right Arm + Stopwatch Prop */}
          <circle cx="96" cy="70" r="10" fill="#FFFEF8" stroke="#202020" strokeWidth="2.4" />
          <line x1="96" y1="70" x2="96" y2="64" stroke="#202020" strokeWidth="2" strokeLinecap="round" />
          <line x1="96" y1="70" x2="101" y2="73" stroke="#F97316" strokeWidth="2" strokeLinecap="round" />
          {/* Chest CPM Clock Dial */}
          <circle cx="58" cy="82" r="13" fill="#FFFEF8" stroke="#202020" strokeWidth="2.2" />
          <path d="M58 82 V73.5 M58 82 L64 85.5" stroke="#202020" strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="58" cy="82" r="2.2" fill="#F97316" />
        </g>
      )}

      {/* Robot Head */}
      <rect
        x="31"
        y="25"
        width="54"
        height="34"
        rx="11"
        fill="#FFFEF8"
        stroke="#202020"
        strokeWidth="2.8"
      />

      {/* Dark Visor Screen */}
      <rect x="37" y="33" width="42" height="19" rx="7" fill="#202020" />

      {/* Expressive Visor Eyes (natural blinking unless failed) */}
      {isFailed ? (
        <g stroke="#EF4444" strokeWidth="2.6" strokeLinecap="round">
          <path d="M46 38.5l6 6M52 38.5l-6 6" />
          <path d="M64 38.5l6 6M70 38.5l-6 6" />
        </g>
      ) : (
        <g className="ag-eye-blink">
          <circle cx="49" cy="41.5" r="4.2" fill={visorAccent} />
          <circle cx="67" cy="41.5" r="4.2" fill={visorAccent} />
          <circle cx="50.2" cy="40.2" r="1.4" fill="#FFFEF8" />
          <circle cx="68.2" cy="40.2" r="1.4" fill="#FFFEF8" />
        </g>
      )}

      {/* Expressive Personality Smile / Mouth Gauge */}
      {!isFailed && state !== "warning" && (
        <path
          d="M53.5 47.2 Q58 50.2 62.5 47.2"
          fill="none"
          stroke="#FFFEF8"
          strokeWidth="1.9"
          strokeLinecap="round"
        />
      )}
      {state === "warning" && (
        <line
          x1="53"
          y1="48"
          x2="63"
          y2="48"
          stroke="#FFCC00"
          strokeWidth="2"
          strokeLinecap="round"
        />
      )}

      {/* Active Visor Scanning Beam (only while running!) */}
      {isRunning && (
        <rect
          x="39"
          y="41"
          width="38"
          height="3.5"
          rx="1.5"
          fill="#FFCC00"
          className="ag-scan-beam"
        />
      )}

      {/* Consistent Industrial Construction Safety Helmet */}
      <path
        d="M27 31 C27 17 41 13 58 13 C75 13 89 17 89 31 Z"
        fill={bodyColor}
        stroke="#202020"
        strokeWidth="2.8"
        strokeLinejoin="round"
      />
      <path
        d="M52 14 L54 29 M64 14 L62 29"
        stroke="#202020"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.45"
      />
      <rect
        x="24"
        y="27.5"
        width="68"
        height="6.5"
        rx="3.2"
        fill={secondaryColor}
        stroke="#202020"
        strokeWidth="2.5"
      />
      <rect x="52" y="17" width="12" height="8" rx="2" fill="#FFFEF8" stroke="#202020" strokeWidth="1.8" />
      <path d="M55 21h6" stroke="#202020" strokeWidth="1.8" strokeLinecap="round" />

      {/* Live Status Indicator Overlay */}
      <StateOverlayBadge state={state} />
    </svg>
  );
}

export function visualStateBadgeTone(state: MascotVisualState): BadgeTone {
  switch (state) {
    case "completed":
      return "emerald";
    case "running":
      return "amber";
    case "warning":
      return "amber";
    case "failed":
      return "rose";
    default:
      return "slate";
  }
}

export function AgentHeaderStrip({
  agent,
  state,
  runId,
  detail,
  actions,
}: {
  agent: MascotId;
  state: MascotVisualState;
  runId?: string | null;
  detail: string;
  actions?: React.ReactNode;
}) {
  const profile = AGENT_PROFILES[agent];
  const stateInfo = STATE_LABELS[state];

  return (
    <div
      className="ag-card ag-card-enter flex flex-wrap items-center justify-between gap-4 px-5 py-4"
      style={{
        backgroundColor: "var(--ag-surface)",
        borderTopWidth: "6px",
        borderTopColor: profile.accentHex,
      }}
    >
      <div className="flex min-w-0 items-center gap-4">
        <div
          className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl border-2 border-[var(--ag-border)]"
          style={{ backgroundColor: profile.tintVar }}
        >
          <MascotIllustration agent={agent} state={state} size="sm" />
        </div>
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[11px] font-bold tracking-wider uppercase text-[var(--ag-ink-muted)]">
              {profile.helmetCode} • {profile.name}
            </span>
            <StatusBadge
              dot
              tone={visualStateBadgeTone(state)}
              label={stateInfo.label}
            />
            {runId && (
              <span className="rounded-md border-2 border-[var(--ag-border)] bg-[var(--ag-surface-muted)] px-2 py-0.5 font-mono text-[11px] font-semibold">
                {runId}
              </span>
            )}
          </div>
          <p className="mt-1 text-xs font-medium text-[var(--ag-ink-muted)]">
            {detail}
          </p>
        </div>
      </div>

      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
