import { useState, type ReactNode } from "react";
import { Logo } from "./ui";

type Box = number[] | null; // [ymin, xmin, ymax, xmax], 0-1000, null when the reader gave none

type Props = {
  photo: string;
  boxes: Box[]; // one per line the student confirmed, in order
  breakLine: number | null; // 1-based; null when nothing is wrong
  fixed: boolean;
  badge?: ReactNode; // e.g. the help meter, shown in the top bar
  onTyped: () => void;
  onRestart: () => void;
  children: ReactNode; // the conversation and the reply box, shown in the glass panel
};

const ok = (b: Box): b is number[] =>
  !!b && b.length === 4 && b[2] > b[0] && b[3] > b[1];

/**
 * Full-screen tutoring on the student's own photo. Earlier lines get a green tick, the first broken
 * line is circled in red pen, and the whole conversation lives in one frosted-glass panel pinned
 * under that line, so the student answers right where the mistake is.
 * Reader boxes can be half a row off, so the circle is a generous band, not a tight frame.
 */
export function PhotoStage({
  photo,
  boxes,
  breakLine,
  fixed,
  badge,
  onTyped,
  onRestart,
  children,
}: Props) {
  const [open, setOpen] = useState(true);
  const target = breakLine ? boxes[breakLine - 1] : null;
  const lastGood = breakLine ? breakLine - 1 : boxes.length;
  // Under the line, or above it when the line is low on the page; pinned to the bottom if nothing is wrong.
  const anchored = ok(target);
  const below = !anchored || target[2] < 640;
  const tone = fixed || !breakLine ? "tick" : "mark";
  const place = anchored
    ? below
      ? { top: `${target[2] / 10 + 1.8}%` }
      : { bottom: `${100 - target[0] / 10 + 1.8}%` }
    : { bottom: "1.5%" };

  return (
    <div
      className="fixed inset-0 z-30 overflow-y-auto bg-[#0e1316]"
      data-testid="photo-stage"
    >
      <header className="sticky top-0 z-40 flex items-center justify-between gap-3 border-b border-white/15 bg-black/40 px-4 py-2.5 text-white backdrop-blur-md">
        <div className="[&_*]:!text-white">
          <Logo />
        </div>
        <div className="flex items-center gap-3 text-sm">
          {badge}
          <button
            type="button"
            className="rounded-lg px-2 py-1.5 font-medium hover:bg-white/15"
            onClick={onTyped}
          >
            Typed lines
          </button>
          <button
            type="button"
            className="rounded-lg bg-white/90 px-3 py-1.5 font-semibold text-ink hover:bg-white"
            onClick={onRestart}
          >
            New question
          </button>
        </div>
      </header>

      <div className="relative mx-auto w-full max-w-3xl">
        <img
          src={photo}
          alt="Your notebook page, marked up"
          className="block w-full"
        />

        {boxes.slice(0, lastGood).map(
          (b, i) =>
            ok(b) && (
              <span
                key={i}
                aria-hidden="true"
                className="pointer-events-none absolute grid size-5 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-tick text-[11px] font-bold text-white shadow"
                style={{
                  top: `${(b[0] + b[2]) / 20}%`,
                  left: `${Math.max(b[1] / 10 - 2.5, 2)}%`,
                }}
              >
                ✓
              </span>
            ),
        )}

        {anchored && (
          <div
            aria-hidden="true"
            className={`pointer-events-none absolute rounded-md ${tone === "tick" ? "bg-tick/15" : "bg-mark/15"}`}
            style={{
              top: `${Math.max(target[0] / 10 - 0.6, 0)}%`,
              left: `${Math.max(target[1] / 10 - 1.5, 0)}%`,
              width: `${Math.min((target[3] - target[1]) / 10 + 3, 100)}%`,
              height: `${(target[2] - target[0]) / 10 + 1.2}%`,
            }}
          >
            <svg
              className="absolute -inset-x-2 -inset-y-1.5"
              style={{
                width: "calc(100% + 1rem)",
                height: "calc(100% + 0.75rem)",
              }}
              viewBox="0 0 100 40"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path
                d="M5 22 C 4 6, 40 3, 70 5 S 99 10, 97 25 S 70 38, 38 36 S 3 35, 5 22 Z"
                fill="none"
                stroke={
                  tone === "tick" ? "var(--color-tick)" : "var(--color-mark)"
                }
                strokeWidth="2.5"
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
                pathLength={1}
                className="pen-draw"
              />
            </svg>
          </div>
        )}

        <section
          aria-label="Tutor"
          className={`right-[3%] left-[3%] z-10 mx-auto max-w-xl ${anchored ? "absolute" : "relative mt-3 px-3"}`}
          style={place}
        >
          {open ? (
            <div
              className={`relative rounded-3xl border bg-white/55 shadow-2xl backdrop-blur-[5px] backdrop-saturate-150 ${
                tone === "tick" ? "border-tick/60" : "border-mark/50"
              }`}
            >
              <button
                type="button"
                aria-label="Hide the tutor to see your page"
                className="absolute top-2 right-2 grid size-8 place-items-center rounded-full text-ink-soft hover:bg-white/70"
                onClick={() => setOpen(false)}
              >
                <svg
                  width="16"
                  height="16"
                  viewBox="0 0 24 24"
                  fill="none"
                  aria-hidden="true"
                >
                  <path
                    d="M6 9l6 6 6-6"
                    stroke="currentColor"
                    strokeWidth="2.4"
                    strokeLinecap="round"
                  />
                </svg>
              </button>
              <div className="flex flex-col gap-2.5 p-3 pr-11">{children}</div>
            </div>
          ) : (
            <button
              type="button"
              className="ml-auto flex items-center gap-2 rounded-full border border-white/70 bg-white/70 px-4 py-2 text-sm font-semibold shadow-lg backdrop-blur-md"
              onClick={() => setOpen(true)}
            >
              <span
                className={`size-2.5 rounded-full ${tone === "tick" ? "bg-tick" : "bg-mark"}`}
                aria-hidden="true"
              />
              Show tutor
            </button>
          )}
        </section>
      </div>
      <div className="h-28" aria-hidden="true" />
    </div>
  );
}

export const hasBox = (boxes: Box[], breakLine: number | null) =>
  breakLine ? ok(boxes[breakLine - 1] ?? null) : false;
