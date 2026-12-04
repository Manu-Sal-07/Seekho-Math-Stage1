import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type PointerEvent,
  type ReactNode,
} from "react";
import { Logo } from "./ui";

type Box = number[] | null; // [ymin, xmin, ymax, xmax], 0-1000, null when the reader gave none

type Props = {
  photo: string;
  boxes: Box[]; // one per line the student confirmed, in order
  breakLine: number | null; // 1-based; null when nothing is wrong
  fixed: boolean;
  badge?: ReactNode; // e.g. the hint dots, shown in the top pill
  onTyped: () => void;
  onRestart: () => void;
  children: ReactNode; // the conversation and the reply box, shown in the glass panel
};

const ok = (b: Box): b is number[] =>
  !!b && b.length === 4 && b[2] > b[0] && b[3] > b[1];

/**
 * Full-screen tutoring on the student's own photo, centred on a blurred copy of itself.
 * Earlier lines get a green tick, the first broken line is circled in red pen, and the whole
 * conversation lives in one liquid-glass panel pinned under that line.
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
  // The student can drag the panel anywhere, so it never hides the line they are working on.
  const [off, setOff] = useState({ x: 0, y: 0 });
  const panel = useRef<HTMLElement>(null);
  const drag = useRef<{
    px: number;
    py: number;
    ox: number;
    oy: number;
  } | null>(null);

  function startDrag(e: PointerEvent<HTMLElement>) {
    if ((e.target as HTMLElement).closest("button")) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = { px: e.clientX, py: e.clientY, ox: off.x, oy: off.y };
  }
  function moveDrag(e: PointerEvent<HTMLElement>) {
    const d = drag.current;
    if (!d) return;
    let x = d.ox + e.clientX - d.px;
    let y = d.oy + e.clientY - d.py;
    const r = panel.current?.getBoundingClientRect();
    if (r) {
      // keep the whole panel on screen: clamp the move, don't refuse it
      const clamp = (v: number, lo: number, hi: number) =>
        Math.min(Math.max(v, lo), Math.max(lo, hi));
      const dx = clamp(x - off.x, 8 - r.left, window.innerWidth - 8 - r.right);
      const dy = clamp(
        y - off.y,
        60 - r.top,
        window.innerHeight - 6 - r.bottom,
      );
      x = off.x + dx;
      y = off.y + dy;
    }
    setOff({ x, y });
  }
  function endDrag() {
    drag.current = null;
  }

  // Resize from the bottom-right corner, within limits. The panel is centred, so width grows both ways.
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  const sizing = useRef<{
    px: number;
    py: number;
    w: number;
    h: number;
  } | null>(null);
  const W_MIN = 280;
  const H_MIN = 90;
  const limits = () => ({
    wMax: Math.min(760, window.innerWidth - 16),
    hMax: Math.round(window.innerHeight * 0.55),
  });
  function startSize(e: PointerEvent<HTMLElement>) {
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    const r = panel.current?.getBoundingClientRect();
    const list = panel.current?.querySelector("ul");
    sizing.current = {
      px: e.clientX,
      py: e.clientY,
      w: size?.w ?? r?.width ?? 448,
      h: size?.h ?? list?.clientHeight ?? 200,
    };
  }
  function moveSize(e: PointerEvent<HTMLElement>) {
    const s = sizing.current;
    if (!s) return;
    const { wMax, hMax } = limits();
    const w = Math.min(Math.max(s.w + 2 * (e.clientX - s.px), W_MIN), wMax);
    const h = Math.min(Math.max(s.h + (e.clientY - s.py), H_MIN), hMax);
    setSize({ w, h });
  }
  function endSize() {
    sizing.current = null;
  }

  // The whole panel always stays on screen, below the top pill: when the conversation grows, the
  // window changes, the page scrolls or the student drags or resizes it, nudge it back in.
  const fit = useCallback(() => {
    const r = panel.current?.getBoundingClientRect();
    if (!r || (r.width === 0 && r.height === 0)) return;
    const top = 64;
    const bottom = window.innerHeight - 8;
    let dx = 0;
    let dy = 0;
    if (r.right > window.innerWidth - 8) dx = window.innerWidth - 8 - r.right;
    if (r.left + dx < 8) dx = 8 - r.left;
    if (r.bottom > bottom) dy = bottom - r.bottom;
    if (r.top + dy < top) dy = top - r.top;
    if (Math.abs(dx) > 0.5 || Math.abs(dy) > 0.5)
      setOff((o) => ({ x: o.x + dx, y: o.y + dy }));
  }, []);
  useEffect(() => {
    const el = panel.current;
    const stage = el?.closest<HTMLElement>("[data-testid=photo-stage]");
    const ro = new ResizeObserver(fit);
    if (el) ro.observe(el);
    window.addEventListener("resize", fit);
    stage?.addEventListener("scroll", fit, { passive: true });
    fit();
    return () => {
      ro.disconnect();
      window.removeEventListener("resize", fit);
      stage?.removeEventListener("scroll", fit);
    };
  }, [fit, open]);
  useEffect(() => {
    fit();
  }, [off, size, fit]);
  const target = breakLine ? boxes[breakLine - 1] : null;
  const lastGood = breakLine ? breakLine - 1 : boxes.length;
  const anchored = ok(target);
  // Under the line, or above it when the line is low on the page; below the photo if nothing is wrong.
  const below = !anchored || target[2] < 640;
  const tone = fixed || !breakLine ? "tick" : "mark";
  const place = anchored
    ? below
      ? { top: `${target[2] / 10 + 1.8}%` }
      : { bottom: `${100 - target[0] / 10 + 1.8}%` }
    : undefined;

  return (
    <div
      className="fixed inset-0 z-30 overflow-y-auto bg-[#0b1015]"
      data-testid="photo-stage"
    >
      {/* the page, blurred, as the room it sits in */}
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 scale-125 bg-cover bg-center opacity-55 blur-3xl saturate-150"
        style={{ backgroundImage: `url(${photo})` }}
      />
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 bg-gradient-to-b from-black/30 via-transparent to-black/50"
      />

      <header className="glass glass-dark fixed top-3 left-1/2 z-40 flex w-[min(34rem,calc(100vw-1.5rem))] -translate-x-1/2 items-center justify-between gap-2 rounded-full py-1.5 whitespace-nowrap pr-1.5 pl-4">
        <div className="[&_*]:!text-white">
          <Logo />
        </div>
        <div className="flex items-center gap-1 text-sm">
          {badge}
          <button
            type="button"
            className="rounded-full px-3 py-1.5 font-medium hover:bg-white/15"
            onClick={onTyped}
          >
            Typed lines
          </button>
          <button
            type="button"
            className="rounded-full bg-white/90 px-3.5 py-1.5 font-semibold text-ink hover:bg-white"
            onClick={onRestart}
          >
            New question
          </button>
        </div>
      </header>

      <div className="relative flex min-h-full flex-col items-center justify-center px-3 pt-20 pb-16">
        <div className="relative inline-block max-w-full">
          <img
            src={photo}
            alt="Your notebook page, marked up"
            className="block h-auto max-h-[calc(100dvh-9rem)] w-auto max-w-full rounded-[26px] shadow-[0_24px_80px_rgba(0,0,0,0.55)] ring-1 ring-white/25"
          />

          {boxes.slice(0, lastGood).map(
            (b, i) =>
              ok(b) && (
                <span
                  key={i}
                  aria-hidden="true"
                  className="pointer-events-none absolute grid size-5 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-tick text-[11px] font-bold text-white shadow-md ring-2 ring-white/70"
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
            ref={panel}
            aria-label="Tutor"
            className={`z-10 ${
              anchored
                ? "absolute left-1/2 w-[min(28rem,calc(100vw-1.5rem))]"
                : "relative mx-auto mt-5 w-[min(28rem,calc(100vw-1.5rem))]"
            }`}
            style={{
              ...place,
              maxWidth: "calc(100vw - 1rem)",
              ...(size
                ? ({
                    width: size.w,
                    "--chat-h": `${size.h}px`,
                  } as React.CSSProperties)
                : {}),
              transform: `translate(${anchored ? `calc(-50% + ${off.x}px)` : `${off.x}px`}, ${off.y}px)`,
            }}
          >
            {open ? (
              <div className="glass rounded-[28px]">
                <div
                  className="flex cursor-grab touch-none items-center justify-between rounded-t-[28px] px-4 pt-2 pb-1 select-none active:cursor-grabbing"
                  onPointerDown={startDrag}
                  onPointerMove={moveDrag}
                  onPointerUp={endDrag}
                  onPointerCancel={endDrag}
                  onDoubleClick={() => {
                    setOff({ x: 0, y: 0 });
                    setSize(null);
                  }}
                  title="Drag to move. Double-click to put it back."
                  data-testid="tutor-grip"
                >
                  <div className="flex items-center gap-2 text-sm font-semibold text-ink">
                    <span
                      className="grid grid-cols-2 gap-[3px] opacity-45"
                      aria-hidden="true"
                    >
                      {Array.from({ length: 6 }, (_, i) => (
                        <i key={i} className="size-[3px] rounded-full bg-ink" />
                      ))}
                    </span>
                    <span
                      className={`size-2.5 rounded-full ${tone === "tick" ? "bg-tick" : "bg-mark"} shadow-[0_0_0_3px_rgba(255,255,255,0.6)]`}
                      aria-hidden="true"
                    />
                    Tutor
                  </div>
                  <button
                    type="button"
                    aria-label="Hide the tutor to see your page"
                    className="grid size-8 place-items-center rounded-full text-ink-soft hover:bg-white/60"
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
                </div>
                <div className="flex flex-col gap-2.5 px-3 pb-3">
                  {children}
                </div>
                <div
                  role="separator"
                  aria-label="Resize the tutor"
                  data-testid="tutor-resize"
                  title="Drag to resize"
                  className="absolute right-1 bottom-1 grid size-7 cursor-nwse-resize touch-none place-items-center rounded-full text-ink/45 hover:text-ink/70"
                  onPointerDown={startSize}
                  onPointerMove={moveSize}
                  onPointerUp={endSize}
                  onPointerCancel={endSize}
                >
                  <svg
                    width="12"
                    height="12"
                    viewBox="0 0 12 12"
                    aria-hidden="true"
                  >
                    <path
                      d="M10 3L3 10M10 7L7 10"
                      stroke="currentColor"
                      strokeWidth="1.6"
                      strokeLinecap="round"
                    />
                  </svg>
                </div>
              </div>
            ) : (
              <button
                type="button"
                className="glass ml-auto flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold"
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
      </div>
    </div>
  );
}

export const hasBox = (boxes: Box[], breakLine: number | null) =>
  breakLine ? ok(boxes[breakLine - 1] ?? null) : false;
