import { useEffect, useRef, useState } from "react";

const HINT =
  "Look at line 2. What happens to the −7 when it crosses the = sign?";
const LINES = [
  { t: "5x − 7 = 2x + 8", ok: true },
  { t: "5x − 2x = 8 − 7", ok: false },
];
const FIXED = "5x − 2x = 8 + 7";

/** A looping, self-playing demo of the whole product: write, catch the slip, hint, fix, tick. */
function Demo() {
  const still = useRef(matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [stage, setStage] = useState(still.current ? 6 : 0);
  const [typed, setTyped] = useState(still.current ? HINT.length : 0);
  const card = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (still.current) return;
    const plan = [900, 1100, 1100, 1300, 900, 2800, 2600]; // time spent in each stage
    let n = 0;
    let t: ReturnType<typeof setTimeout>;
    const next = () => {
      t = setTimeout(() => {
        n = (n + 1) % plan.length;
        setStage(n);
        if (n === 0) setTyped(0);
        next();
      }, plan[n]);
    };
    next();
    return () => clearTimeout(t);
  }, []);

  useEffect(() => {
    if (still.current || stage !== 4) return;
    setTyped(0);
    const id = setInterval(
      () => setTyped((c) => (c >= HINT.length ? c : c + 1)),
      32,
    );
    return () => clearInterval(id);
  }, [stage]);

  const tilt = (e: React.PointerEvent) => {
    if (still.current) return;
    const r = card.current!.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width - 0.5;
    const y = (e.clientY - r.top) / r.height - 0.5;
    card.current!.style.setProperty("--ry", `${x * 10}deg`);
    card.current!.style.setProperty("--rx", `${-y * 8}deg`);
  };
  const flat = () => {
    card.current?.style.setProperty("--ry", "0deg");
    card.current?.style.setProperty("--rx", "0deg");
  };

  const fixed = stage >= 6;
  return (
    <div
      ref={card}
      className="tilt relative mx-auto w-full max-w-md"
      onPointerMove={tilt}
      onPointerLeave={flat}
      aria-label="A short demo: a slip in line 2 is found, hinted and fixed"
      role="img"
    >
      <div className="graph relative overflow-hidden rounded-[28px] border border-white/90 px-6 pt-6 pb-24 shadow-[0_40px_80px_-30px_rgba(37,64,200,0.55)]">
        <p className="font-hand text-sm text-ink-soft">Solve 5x − 7 = 2x + 8</p>
        <div className="mt-3 flex flex-col gap-5">
          {LINES.map((l, i) => {
            const shown = stage >= i + 1;
            const line = i === 1 && fixed ? FIXED : l.t;
            return (
              <div key={i} className="relative flex h-9 items-center gap-3">
                <span className="w-4 text-xs text-ink-soft">{i + 1}</span>
                {shown && (
                  <span
                    key={line}
                    className="write relative font-hand text-[26px] leading-none text-pen"
                  >
                    {line}
                    {i === 1 && stage >= 3 && !fixed && (
                      <svg
                        className="pen-circle absolute -inset-x-3 -inset-y-2 h-[calc(100%+16px)] w-[calc(100%+24px)] overflow-visible"
                        viewBox="0 0 100 40"
                        preserveAspectRatio="none"
                        aria-hidden="true"
                      >
                        <path
                          d="M8 22C3 8 30 2 52 3s46 4 44 17-30 17-52 16S4 34 8 22Z"
                          fill="none"
                          stroke="var(--color-mark)"
                          strokeWidth="1.8"
                          pathLength="1"
                          vectorEffect="non-scaling-stroke"
                        />
                      </svg>
                    )}
                  </span>
                )}
                {shown && (i === 0 || fixed) && (
                  <span className="pop ml-auto grid size-6 place-items-center rounded-full bg-tick text-sm text-white">
                    ✓
                  </span>
                )}
                {i === 1 && shown && stage >= 3 && !fixed && (
                  <span className="pop ml-auto rounded-full bg-mark-wash px-2 py-0.5 text-xs font-semibold text-mark">
                    slip here
                  </span>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* tutor bubble, hanging off the page like the real chat panel */}
      <div
        className={`glass absolute -right-2 -bottom-3 left-8 rounded-[22px] px-4 py-3 transition-all duration-500 sm:-right-6 ${
          stage >= 4 ? "translate-y-0 opacity-100" : "translate-y-3 opacity-0"
        }`}
      >
        <p className="text-xs font-semibold text-pen">Tutor</p>
        <p className={`text-[15px] leading-snug ${stage === 4 ? "caret" : ""}`}>
          {fixed ? "That’s it. You found it yourself." : HINT.slice(0, typed)}
        </p>
      </div>
      {fixed && (
        <span className="pop absolute -top-3 -right-3 rotate-6 rounded-full bg-tick px-3 py-1 text-sm font-semibold text-white shadow-lg">
          Fixed it yourself ✓
        </span>
      )}
    </div>
  );
}

const TOPICS = [
  "Linear equations",
  "Quadratic equations",
  "Arithmetic progressions",
  "Trigonometry",
  "Coordinate geometry",
  "Mensuration",
  "Polynomials",
  "Probability",
  "Real numbers",
  "Circles",
];

const CHIPS = [
  "5 hint levels",
  "English · हिन्दी · Hinglish",
  "Talk to it",
  "Never hands you the answer",
];

export function Hero({
  onStart,
  onExample,
}: {
  onStart: () => void;
  onExample: () => void;
}) {
  return (
    <>
      <section className="grid items-center gap-10 pt-4 pb-2 lg:grid-cols-[1.05fr_0.95fr] lg:gap-6 lg:pt-10">
        <div>
          <p
            className="rise inline-flex items-center gap-2 rounded-full border border-white/90 bg-white/70 px-3.5 py-1.5 text-sm font-medium shadow-sm backdrop-blur"
            style={{ "--i": 0 } as React.CSSProperties}
          >
            <span className="relative flex size-2.5">
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-tick opacity-60" />
              <span className="relative inline-flex size-2.5 rounded-full bg-tick" />
            </span>
            AI maths tutor for Class 10
          </p>
          <h1
            className="rise mt-5 text-[2.6rem] leading-[1.02] font-extrabold sm:text-6xl lg:text-[4.4rem]"
            style={{ "--i": 1 } as React.CSSProperties}
          >
            Find the exact line where your maths{" "}
            <span className="relative inline-block">
              <span className="gradient-text">broke.</span>
              <svg
                className="pen-circle pointer-events-none absolute -inset-x-3 -inset-y-1 h-[calc(100%+8px)] w-[calc(100%+24px)] overflow-visible"
                viewBox="0 0 100 40"
                preserveAspectRatio="none"
                aria-hidden="true"
              >
                <path
                  d="M6 24C0 8 30 2 54 3s44 5 42 17-30 16-52 15S10 36 6 24Z"
                  fill="none"
                  stroke="var(--color-mark)"
                  strokeWidth="2.2"
                  pathLength="1"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
            </span>
          </h1>
          <p
            className="rise mt-5 max-w-xl text-lg text-ink-soft sm:text-xl"
            style={{ "--i": 2 } as React.CSSProperties}
          >
            Snap your notebook page. Code, not a chatbot, checks every step and
            finds the first slip. Then you get hints, one level at a time, until{" "}
            <em className="font-semibold text-ink not-italic">you</em> fix it.
          </p>
          <div
            className="rise mt-7 flex flex-wrap items-center gap-3"
            style={{ "--i": 3 } as React.CSSProperties}
          >
            <button
              type="button"
              onClick={onStart}
              className="min-h-14 rounded-full bg-pen px-7 text-lg font-semibold text-white"
            >
              Check my page
            </button>
            <button
              type="button"
              onClick={onExample}
              className="min-h-14 rounded-full border border-white/90 bg-white/70 px-6 text-lg font-semibold backdrop-blur transition-colors hover:bg-white"
            >
              See it work
            </button>
          </div>
          <ul
            className="rise mt-7 flex flex-wrap gap-2"
            style={{ "--i": 4 } as React.CSSProperties}
          >
            {CHIPS.map((c) => (
              <li
                key={c}
                className="rounded-full border border-white/90 bg-white/60 px-3 py-1 text-sm font-medium text-ink-soft backdrop-blur"
              >
                {c}
              </li>
            ))}
          </ul>
        </div>
        <div
          className="rise lg:pl-6"
          style={{ "--i": 3 } as React.CSSProperties}
        >
          <Demo />
        </div>
      </section>

      <div
        className="marquee rise mt-6"
        style={{ "--i": 5 } as React.CSSProperties}
        aria-hidden="true"
      >
        <div>
          {[...TOPICS, ...TOPICS].map((t, i) => (
            <span
              key={i}
              className="rounded-full border border-white/90 bg-white/60 px-4 py-1.5 font-display text-sm font-semibold text-pen backdrop-blur"
            >
              {t}
            </span>
          ))}
        </div>
      </div>
    </>
  );
}

const FEATURES = [
  {
    title: "Checked by code",
    body: "SymPy compares each line with the one before it. No guessing, and if it is unsure it says so instead of blaming you.",
    icon: "M5 12l4 4 10-10",
    tint: "from-pen/15 to-violet/10",
  },
  {
    title: "Hints, never answers",
    body: "Five levels, from “look at line 2” to the one fixed step. The model only rewords. A policy in code decides how much help you get.",
    icon: "M12 3a6 6 0 0 0-3 11.2V17h6v-2.8A6 6 0 0 0 12 3ZM9.5 20h5",
    tint: "from-hi/40 to-hi-wash",
  },
  {
    title: "Just talk to it",
    body: "Explain your thinking out loud in English, हिन्दी or Hinglish. It listens, answers aloud and listens again.",
    icon: "M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4",
    tint: "from-aqua/20 to-pen/10",
  },
  {
    title: "Study with friends",
    body: "Share just a question. See whether your friends cracked it, and which topics you are strong in.",
    icon: "M8 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM16 12a2.5 2.5 0 1 0 0-5M3 19c0-3 2.5-5 5-5s5 2 5 5M15 14c2.5 0 6 1 6 5",
    tint: "from-violet/15 to-mark/10",
  },
];

export function Features() {
  return (
    <section
      aria-label="What makes it different"
      className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
    >
      {FEATURES.map((f, i) => (
        <article
          key={f.title}
          className={`card spot rise bg-gradient-to-br ${f.tint} p-5`}
          style={{ "--i": i + 6 } as React.CSSProperties}
        >
          <span className="grid size-11 place-items-center rounded-2xl bg-white/80 text-pen shadow-sm">
            <svg
              width="22"
              height="22"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d={f.icon}
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <h3 className="mt-3 text-lg font-bold">{f.title}</h3>
          <p className="mt-1 text-[15px] text-ink-soft">{f.body}</p>
        </article>
      ))}
    </section>
  );
}
