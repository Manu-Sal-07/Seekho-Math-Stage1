import { useState } from "react";
import {
  api,
  type ReadLine,
  type ReadResponse,
  type SessionView,
} from "../api/client";
import { Scan } from "./Scan";
import { Alert, Button } from "./ui";

type Props = {
  read: ReadResponse;
  photo: string | null;
  onBack: () => void;
  onStarted: (
    s: SessionView,
    question: string,
    lines: string[],
    boxes: (number[] | null)[],
  ) => void;
};

type Row = ReadLine & { text: string; include: boolean };

const blank = (n: number): Row => ({
  line_no: n,
  latex: "",
  plain_expr: "",
  bbox: [],
  confidence: 1,
  is_crossed_out: false,
  script: "latin",
  status: "agreed",
  needs_confirmation: false,
  alt_plain_expr: null,
  text: "",
  include: true,
});

export function Confirm({ read, photo, onBack, onStarted }: Props) {
  const [question, setQuestion] = useState(read.question_text);
  const [rows, setRows] = useState<Row[]>(
    read.lines.map((l) => ({
      ...l,
      text: l.plain_expr,
      include: !l.is_crossed_out,
    })),
  );
  const [active, setActive] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const update = (i: number, patch: Partial<Row>) =>
    setRows((rs) => rs.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  const included = rows.filter((r) => r.include && r.text.trim());
  const toCheck = rows.filter((r) => r.include && r.needs_confirmation).length;

  async function go() {
    setBusy(true);
    setError(null);
    const lines = included.map((r) => r.text.trim());
    try {
      const boxes = included.map((r) => (r.bbox.length === 4 ? r.bbox : null));
      onStarted(
        await api.startSession(
          question.trim() || null,
          lines,
          photo ? read.image_sha256 : null,
          photo ? boxes : null,
        ),
        question,
        lines,
        boxes,
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {busy && photo && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-paper/80 p-4 backdrop-blur-md">
          <Scan
            photo={photo}
            steps={[
              "Comparing each step with the one before…",
              "Looking for the first slip…",
              "Getting your hint ready…",
            ]}
          />
        </div>
      )}
      <section className="pt-2">
        <h1 className="text-4xl leading-tight font-extrabold tracking-tight sm:text-5xl">
          Is this what you wrote?
        </h1>
        <p className="mt-2 max-w-prose text-ink-soft">
          Match each line to your notebook.{" "}
          <strong className="font-semibold text-ink">
            Keep your mistakes in.
          </strong>{" "}
          I need them to find where it went wrong.
        </p>
      </section>

      {read.warnings.map((w) => (
        <Alert key={w} kind="warn">
          {w}
        </Alert>
      ))}
      {toCheck > 0 && (
        <Alert kind="warn">
          {toCheck === 1 ? "1 line is" : `${toCheck} lines are`} marked yellow
          because I wasn’t sure. Please check
          {toCheck === 1 ? " it" : " them"}.
        </Alert>
      )}

      {photo && (
        <div className="card relative overflow-hidden !rounded-[24px] p-1.5">
          <img src={photo} alt="Your notebook page" className="block w-full" />
          {rows.map(
            (r, i) =>
              r.bbox.length === 4 && (
                <div
                  key={i}
                  aria-hidden="true"
                  className={`pointer-events-none absolute rounded-sm border-2 transition-colors ${
                    active === i
                      ? "border-hi bg-hi/40"
                      : r.needs_confirmation
                        ? "border-hi"
                        : "border-pen/40"
                  }`}
                  style={{
                    top: `${r.bbox[0] / 10}%`,
                    left: `${r.bbox[1] / 10}%`,
                    height: `${(r.bbox[2] - r.bbox[0]) / 10}%`,
                    width: `${(r.bbox[3] - r.bbox[1]) / 10}%`,
                  }}
                >
                  <span className="absolute -top-2.5 -left-2.5 grid size-5 place-items-center rounded-full bg-pen text-[11px] font-semibold text-white">
                    {i + 1}
                  </span>
                </div>
              ),
          )}
        </div>
      )}

      <label className="flex flex-col gap-1.5 text-sm font-medium">
        Question
        <input
          data-math
          className="min-h-12 rounded-2xl border border-white/90 bg-white/80 px-3.5 font-hand text-xl shadow-sm"
          value={question}
          maxLength={500}
          onChange={(e) => setQuestion(e.target.value)}
        />
      </label>

      <ol
        className="margin-rule card overflow-hidden !rounded-[24px]"
        aria-label="Lines I read"
      >
        {rows.map((r, i) => (
          <li
            key={i}
            className={`border-b border-grid last:border-b-0 ${r.needs_confirmation && r.include ? "bg-hi-wash" : ""} ${r.include ? "" : "opacity-50"}`}
          >
            <div className="grid grid-cols-[48px_1fr_auto] items-center">
              <span className="text-center text-xs font-medium text-ink-soft">
                {i + 1}
              </span>
              <input
                aria-label={`Line ${i + 1}`}
                data-math
                className="min-h-12 min-w-0 bg-transparent py-2 pr-2 pl-3 font-hand text-xl"
                value={r.text}
                maxLength={300}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(null)}
                onChange={(e) => update(i, { text: e.target.value })}
              />
              <button
                type="button"
                className="min-h-12 px-3 text-sm font-medium text-ink-soft hover:text-ink"
                aria-label={
                  r.include ? `Skip line ${i + 1}` : `Use line ${i + 1}`
                }
                onClick={() => update(i, { include: !r.include })}
              >
                {r.include ? "Skip" : "Use"}
              </button>
            </div>
            {(r.is_crossed_out ||
              (r.needs_confirmation && r.include) ||
              r.alt_plain_expr) && (
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pb-2 pl-15 text-sm">
                {r.is_crossed_out && (
                  <span className="text-ink-soft">
                    Looks crossed out, so skipped.
                  </span>
                )}
                {r.needs_confirmation && r.include && (
                  <span className="font-medium">
                    {r.status === "disputed"
                      ? "Two readers disagreed. Check this line."
                      : r.status === "single_reader"
                        ? "Only one reader saw this. Check it."
                        : "Hard to read. Check it."}
                  </span>
                )}
                {r.alt_plain_expr && r.alt_plain_expr !== r.text && (
                  <button
                    type="button"
                    className="font-medium text-pen underline underline-offset-2"
                    onClick={() => update(i, { text: r.alt_plain_expr! })}
                  >
                    Use{" "}
                    <span className="font-hand text-base">
                      {r.alt_plain_expr}
                    </span>{" "}
                    instead
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>
      <button
        type="button"
        className="min-h-11 self-start rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold text-pen backdrop-blur hover:bg-white"
        onClick={() => setRows((rs) => [...rs, blank(rs.length + 1)])}
      >
        Add a line I missed
      </button>

      {error && <Alert kind="error">{error}</Alert>}

      <div className="bar-glass sticky bottom-0 z-30 -mx-4 flex gap-3 px-4 py-3 sm:-mx-6 sm:px-6">
        <Button variant="quiet" onClick={onBack}>
          Back
        </Button>
        <Button
          className="flex-1"
          disabled={busy || included.length === 0}
          onClick={() => void go()}
        >
          {busy ? "Checking each step…" : "Check my working"}
        </Button>
      </div>
    </>
  );
}
