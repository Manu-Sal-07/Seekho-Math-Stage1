import { useEffect, useMemo, useState } from "react";

const COLOURS = [
  "#2540c8",
  "#6d3df0",
  "#12b5d6",
  "#f7d64a",
  "#17784f",
  "#cf3329",
];

/** A short burst when the student fixes their line. Purely decorative, hidden for reduced motion. */
export function Confetti({ fire }: { fire: number }) {
  const [live, setLive] = useState(false);
  useEffect(() => {
    if (!fire) return;
    setLive(true);
    const t = setTimeout(() => setLive(false), 3600);
    return () => clearTimeout(t);
  }, [fire]);
  const bits = useMemo(
    () =>
      Array.from({ length: 70 }, (_, i) => ({
        i,
        x: `${Math.random() * 100}%`,
        w: `${6 + Math.random() * 7}px`,
        c: COLOURS[i % COLOURS.length],
        t: `${2 + Math.random() * 1.4}s`,
        dl: `${Math.random() * 0.5}s`,
        dx: `${(Math.random() - 0.5) * 260}px`,
        rot: `${(Math.random() - 0.5) * 1100}deg`,
      })),
    [fire], // eslint-disable-line react-hooks/exhaustive-deps
  );
  if (!live) return null;
  return (
    <div className="confetti" aria-hidden="true">
      {bits.map((b) => (
        <i
          key={b.i}
          style={
            {
              "--x": b.x,
              "--w": b.w,
              "--c": b.c,
              "--t": b.t,
              "--dl": b.dl,
              "--dx": b.dx,
              "--rot": b.rot,
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
