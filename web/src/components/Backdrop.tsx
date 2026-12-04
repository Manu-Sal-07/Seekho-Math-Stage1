import { useEffect, useRef } from "react";

const SYMBOLS: {
  s: string;
  x: number;
  y: number;
  size: number;
  d: number;
  r: number;
  k: number;
}[] = [
  { s: "∑", x: 6, y: 14, size: 84, d: 15, r: -8, k: 26 },
  { s: "π", x: 88, y: 10, size: 96, d: 18, r: 10, k: 34 },
  { s: "√", x: 20, y: 62, size: 110, d: 17, r: 6, k: 22 },
  { s: "x²", x: 78, y: 58, size: 90, d: 13, r: -6, k: 30 },
  { s: "±", x: 48, y: 8, size: 64, d: 16, r: 12, k: 18 },
  { s: "∫", x: 93, y: 82, size: 100, d: 19, r: -10, k: 28 },
  { s: "θ", x: 4, y: 88, size: 80, d: 14, r: 8, k: 24 },
  { s: "÷", x: 60, y: 90, size: 70, d: 12, r: -12, k: 16 },
  { s: "∞", x: 34, y: 30, size: 60, d: 20, r: 5, k: 14 },
  { s: "=", x: 70, y: 32, size: 56, d: 15, r: -5, k: 20 },
];

/**
 * The living background: soft colour blobs, a faint graph grid and drifting maths symbols that lean
 * away from the pointer. It also drives the cursor glow on every `.spot` card (event delegation, so
 * no card needs its own handler).
 */
export function Backdrop() {
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let raf = 0;
    const move = (e: PointerEvent) => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(() => {
        const el = root.current;
        if (el) {
          el.style.setProperty("--px", String(e.clientX / innerWidth - 0.5));
          el.style.setProperty("--py", String(e.clientY / innerHeight - 0.5));
        }
        const card = (e.target as HTMLElement | null)?.closest?.<HTMLElement>(
          ".spot",
        );
        if (card) {
          const r = card.getBoundingClientRect();
          card.style.setProperty("--mx", `${e.clientX - r.left}px`);
          card.style.setProperty("--my", `${e.clientY - r.top}px`);
        }
      });
    };
    addEventListener("pointermove", move, { passive: true });
    return () => {
      removeEventListener("pointermove", move);
      cancelAnimationFrame(raf);
    };
  }, []);

  return (
    <div ref={root} className="backdrop no-print" aria-hidden="true">
      <div className="blob b1" />
      <div className="blob b2" />
      <div className="blob b3" />
      <div className="backdrop-grid" />
      {SYMBOLS.map((s) => (
        <span
          key={s.s + s.x}
          className="sym"
          style={
            {
              left: `${s.x}%`,
              top: `${s.y}%`,
              fontSize: s.size,
              "--d": `${s.d}s`,
              "--r": `${s.r}deg`,
              "--k": s.k,
            } as React.CSSProperties
          }
        >
          {s.s}
        </span>
      ))}
    </div>
  );
}
