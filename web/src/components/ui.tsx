import type { ReactNode } from "react";

export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5">
      <svg width="30" height="30" viewBox="0 0 64 64" aria-hidden="true">
        <defs>
          <linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="var(--color-pen)" />
            <stop offset="1" stopColor="var(--color-violet)" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="18" fill="url(#lg)" />
        <path
          className="logo-check"
          d="M17 34l10 10 20-24"
          fill="none"
          stroke="#fff"
          strokeWidth="7"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <span className="font-display text-xl font-extrabold tracking-tight whitespace-nowrap">
        Seekho Maths
      </span>
    </span>
  );
}

const STEPS = ["Your page", "Check lines", "Fix it"];

export function Stepper({ current }: { current: 0 | 1 | 2 }) {
  return (
    <ol className="flex items-center gap-2 text-sm" aria-label="Progress">
      {STEPS.map((s, i) => (
        <li
          key={s}
          aria-current={i === current ? "step" : undefined}
          className={`flex items-center gap-2 ${i === current ? "font-semibold text-ink" : i < current ? "text-tick" : "text-ink-soft"}`}
        >
          <span
            className={`grid size-6 place-items-center rounded-full text-xs font-semibold ${
              i < current
                ? "bg-tick text-white"
                : i === current
                  ? "bg-pen text-white ring-4 ring-pen/20"
                  : "border border-grid bg-sheet"
            }`}
          >
            {i < current ? "✓" : i + 1}
          </span>
          <span className="hidden sm:inline">{s}</span>
          {i < STEPS.length - 1 && (
            <span
              aria-hidden="true"
              className="h-0.5 w-5 overflow-hidden rounded bg-grid sm:w-8"
            >
              <span
                className="block h-full origin-left bg-tick transition-transform duration-700"
                style={{ transform: `scaleX(${i < current ? 1 : 0})` }}
              />
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

type BtnProps = {
  children: ReactNode;
  onClick?: () => void;
  type?: "button" | "submit";
  disabled?: boolean;
  variant?: "primary" | "quiet";
  className?: string;
  ariaLabel?: string;
};

export function Button({
  children,
  onClick,
  type = "button",
  disabled,
  variant = "primary",
  className = "",
  ariaLabel,
}: BtnProps) {
  const base =
    "inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-5 text-base font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-45";
  const look =
    variant === "primary"
      ? "bg-pen text-white hover:bg-pen-dark"
      : "border border-grid bg-sheet text-ink hover:bg-pen-wash";
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      aria-label={ariaLabel}
      className={`${base} ${look} ${className}`}
    >
      {children}
    </button>
  );
}

export function Alert({
  kind,
  children,
}: {
  kind: "error" | "note" | "warn";
  children: ReactNode;
}) {
  const look =
    kind === "error"
      ? "border-mark/40 bg-mark-wash text-mark"
      : kind === "warn"
        ? "border-hi bg-hi-wash text-ink"
        : "border-grid bg-sheet text-ink-soft";
  return (
    <p
      role={kind === "error" ? "alert" : "status"}
      className={`rounded-xl border px-4 py-3 text-sm ${look}`}
    >
      {children}
    </p>
  );
}

/** Five pencil ticks: how much help the student has used so far. */
export function HelpMeter({
  level,
  compact = false,
}: {
  level: number;
  compact?: boolean;
}) {
  return (
    <div
      className="flex items-center gap-3"
      role="img"
      aria-label={`Help level ${level} of 5`}
    >
      <div className="flex gap-1.5" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((n) => (
          <span
            key={n}
            className={`h-2 rounded-full ${compact ? "w-4" : "w-7"} ${n <= level ? (compact ? "bg-hi" : "bg-pen") : compact ? "bg-white/30" : "bg-grid"}`}
          />
        ))}
      </div>
      <span
        className={`text-sm ${compact ? "text-white/90" : "text-ink-soft"}`}
      >
        {compact ? `Hint ${level}/5` : `Help level ${level} of 5`}
      </span>
    </div>
  );
}
