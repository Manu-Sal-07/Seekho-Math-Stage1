import { useEffect, useRef, useState } from "react";
import { api } from "../api/client";
import { Alert } from "./ui";

type Props = {
  title: string;
  multiline?: boolean; // several lines of working, or just one line
  onUse: (lines: string[]) => void;
  onClose: () => void;
};

type Stroke = { x: number; y: number }[];

const INK = "#1f2a6b";

/**
 * Write with a finger, pen or mouse. The strokes are sent as a picture to the same reader that
 * reads photos, and the student checks what it read before it goes anywhere.
 */
export function Scribble({ title, multiline = false, onUse, onClose }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const strokes = useRef<Stroke[]>([]);
  const live = useRef<Stroke | null>(null);
  const penSeen = useRef(false);
  const [count, setCount] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [read, setRead] = useState<string[] | null>(null);

  function paint() {
    const c = canvas.current;
    const ctx = c?.getContext("2d");
    if (!c || !ctx) return;
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, c.width, c.height);
    ctx.lineWidth = 3.2;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = INK;
    for (const s of [
      ...strokes.current,
      ...(live.current ? [live.current] : []),
    ]) {
      ctx.beginPath();
      s.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y)));
      if (s.length === 1) ctx.lineTo(s[0].x + 0.1, s[0].y);
      ctx.stroke();
    }
  }

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const fit = () => {
      const dpr = window.devicePixelRatio || 1;
      const r = c.getBoundingClientRect();
      c.width = Math.round(r.width * dpr);
      c.height = Math.round(r.height * dpr);
      paint();
    };
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, []);

  const at = (e: React.PointerEvent) => {
    const r = canvas.current!.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  function down(e: React.PointerEvent<HTMLCanvasElement>) {
    if (e.pointerType === "pen") penSeen.current = true;
    if (penSeen.current && e.pointerType === "touch") return; // palm resting on the screen
    e.currentTarget.setPointerCapture(e.pointerId);
    live.current = [at(e)];
    setRead(null);
    paint();
  }
  function move(e: React.PointerEvent<HTMLCanvasElement>) {
    if (!live.current) return;
    live.current.push(at(e));
    paint();
  }
  function up() {
    if (!live.current) return;
    strokes.current.push(live.current);
    live.current = null;
    setCount(strokes.current.length);
    paint();
  }

  function undo() {
    strokes.current.pop();
    setCount(strokes.current.length);
    setRead(null);
    paint();
  }
  function clear() {
    strokes.current = [];
    setCount(0);
    setRead(null);
    paint();
  }

  async function convert() {
    const c = canvas.current;
    if (!c || !count) return;
    setBusy(true);
    setError(null);
    try {
      // the reader wants dark ink on white paper
      const out = document.createElement("canvas");
      out.width = c.width;
      out.height = c.height;
      const ctx = out.getContext("2d")!;
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, out.width, out.height);
      ctx.drawImage(c, 0, 0);
      const blob = await new Promise<Blob>((ok, no) =>
        out.toBlob(
          (b) => (b ? ok(b) : no(new Error("Could not make a picture."))),
          "image/png",
        ),
      );
      const res = await api.read(
        new File([blob], "scribble.png", { type: "image/png" }),
      );
      let lines = res.lines
        .filter((l) => !l.is_crossed_out)
        .map((l) => l.plain_expr);
      if (res.question_text && (!multiline || !lines.length)) {
        // a single line is sometimes read as the "question" because nothing else is on the page
        lines = multiline ? [res.question_text] : [res.question_text, ...lines];
      }
      if (!lines.length)
        throw new Error("I could not read that. Try writing it larger.");
      setRead(multiline ? lines : [lines.join("  ")]);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[80] grid place-items-end bg-black/45 p-2 sm:place-items-center"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="glass flex w-full max-w-xl flex-col gap-3 rounded-[28px] p-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">{title}</h2>
          <button
            type="button"
            aria-label="Close"
            className="grid size-9 place-items-center rounded-full text-xl hover:bg-white/60"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <div className="relative overflow-hidden rounded-2xl border border-white/80 bg-white shadow-inner">
          <canvas
            ref={canvas}
            data-testid="scribble-canvas"
            aria-label="Writing area"
            className={`block w-full touch-none ${multiline ? "h-[42dvh]" : "h-40"}`}
            onPointerDown={down}
            onPointerMove={move}
            onPointerUp={up}
            onPointerCancel={up}
          />
          {!count && (
            <p className="pointer-events-none absolute inset-0 grid place-items-center px-6 text-center font-hand text-xl text-ink/35">
              {multiline
                ? "Write your question and steps here, one line under another"
                : "Write it here with your finger or pen"}
            </p>
          )}
        </div>

        {error && <Alert kind="error">{error}</Alert>}

        {read ? (
          <div className="flex flex-col gap-2">
            <label className="text-sm font-medium" htmlFor="scribble-read">
              This is what I read. Fix anything that is wrong.
            </label>
            <textarea
              id="scribble-read"
              value={read.join("\n")}
              rows={Math.min(Math.max(read.length, 1), 6)}
              onChange={(e) => setRead(e.target.value.split("\n"))}
              data-math
              className="rounded-xl border border-grid bg-white/80 px-3 py-2 font-hand text-xl"
            />
            <div className="flex gap-2">
              <button
                type="button"
                className="min-h-11 flex-1 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark"
                onClick={() => onUse(read.map((l) => l.trim()).filter(Boolean))}
              >
                Use this
              </button>
              <button
                type="button"
                className="min-h-11 rounded-full border border-ink/15 bg-white/60 px-4 font-semibold"
                onClick={() => setRead(null)}
              >
                Write again
              </button>
            </div>
          </div>
        ) : (
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!count || busy}
              className="min-h-11 flex-1 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark disabled:opacity-40"
              onClick={() => void convert()}
            >
              {busy ? "Reading your writing…" : "Read my writing"}
            </button>
            <button
              type="button"
              disabled={!count || busy}
              className="min-h-11 rounded-full border border-ink/15 bg-white/60 px-4 font-semibold disabled:opacity-40"
              onClick={undo}
            >
              Undo
            </button>
            <button
              type="button"
              disabled={!count || busy}
              className="min-h-11 rounded-full border border-ink/15 bg-white/60 px-4 font-semibold disabled:opacity-40"
              onClick={clear}
            >
              Clear
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
