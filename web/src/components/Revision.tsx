import { useEffect, useState } from "react";
import {
  api,
  type MistakeGroup,
  type Notebook,
  type ReadResponse,
} from "../api/client";
import { typedRead } from "../typed";
import { Alert } from "./ui";

type Props = {
  onBack: () => void;
  onPractice: (read: ReadResponse, photo: string | null) => void;
};

const WHEN = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
});

const tone: Record<string, string> = {
  alone: "text-tick",
  hints: "text-pen",
  teacher: "text-mark",
  open: "text-ink-soft",
};

function Group({
  g,
  onPractice,
}: {
  g: MistakeGroup;
  onPractice: Props["onPractice"];
}) {
  return (
    <article className="card spot break-inside-avoid !rounded-[24px] p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h3 className="text-xl font-bold">{g.name}</h3>
        <span className="rounded-full bg-mark-wash px-2.5 py-0.5 text-sm font-semibold text-mark">
          {g.count === 1 ? "once" : `${g.count} times`}
        </span>
      </div>
      {g.belief && (
        <p className="mt-1 text-sm text-ink-soft">
          What I believed:{" "}
          <span className="font-hand text-lg text-ink">{g.belief}</span>
        </p>
      )}

      <p className="mt-3 rounded-2xl border border-tick/15 bg-tick-wash px-3.5 py-2.5">
        <span className="block text-xs font-semibold text-tick">The rule</span>
        {g.rule}
      </p>
      {g.check && (
        <p className="mt-2 rounded-2xl border border-hi/50 bg-hi-wash px-3.5 py-2.5">
          <span className="block text-xs font-semibold text-ink-soft">
            A quick check
          </span>
          {g.check}
        </p>
      )}

      <ul className="mt-3 flex flex-col gap-2" aria-label="My examples">
        {g.examples.map((e, i) => (
          <li
            key={i}
            className="rounded-2xl border border-white/90 bg-white/60 px-3.5 py-2.5 text-sm"
          >
            {e.question && <p className="text-ink-soft">{e.question}</p>}
            <p>
              I wrote{" "}
              <span className="font-hand text-lg text-mark line-through decoration-mark/50">
                {e.wrote ?? "?"}
              </span>
            </p>
            {e.fixed && (
              <p>
                It should be{" "}
                <span className="font-hand text-lg text-tick">{e.fixed}</span>
              </p>
            )}
            <p className={`text-xs font-medium ${tone[e.outcome]}`}>
              {e.outcome_label} · {WHEN.format(new Date(e.when))}
            </p>
          </li>
        ))}
      </ul>

      {g.practice && (
        <div className="no-print mt-3 flex flex-wrap items-center gap-3">
          <button
            type="button"
            className="min-h-11 rounded-full bg-pen px-4 text-sm font-semibold text-white hover:bg-pen-dark"
            onClick={() => onPractice(typedRead(g.practice!, [""]), null)}
          >
            Practise this
          </button>
          <span className="font-hand text-lg text-ink-soft">{g.practice}</span>
        </div>
      )}
    </article>
  );
}

/** Every slip this student has made, grouped, with the rule to remember: a revision sheet. */
export function Revision({ onBack, onPractice }: Props) {
  const [book, setBook] = useState<Notebook | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sure, setSure] = useState(false);

  useEffect(() => {
    api
      .mistakes()
      .then(setBook)
      .catch((e: Error) => setError(e.message));
  }, []);

  async function forget() {
    try {
      await api.forgetMe();
      setBook(await api.mistakes());
      setSure(false);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="flex flex-col gap-4" aria-labelledby="rev-h">
      <div className="no-print flex items-center justify-between">
        <button
          type="button"
          className="min-h-11 rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold text-pen backdrop-blur hover:bg-white"
          onClick={onBack}
        >
          Back
        </button>
        {book && book.mistakes > 0 && (
          <button
            type="button"
            className="min-h-11 rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold backdrop-blur hover:bg-white"
            onClick={() => window.print()}
          >
            Print or save as PDF
          </button>
        )}
      </div>

      <div>
        <h1
          id="rev-h"
          className="text-4xl font-extrabold tracking-tight sm:text-5xl"
        >
          My <span className="gradient-text">mistakes</span>
        </h1>
        {book && book.mistakes > 0 && (
          <>
            <p className="mt-2 text-lg text-ink-soft">
              Read this the night before the exam.
            </p>
            <div className="mt-4 grid grid-cols-3 gap-3">
              <div className="tile bg-gradient-to-br from-mark-wash to-white">
                <b className="text-mark">{book.mistakes}</b>
                <span className="text-sm text-ink-soft">slips found</span>
              </div>
              <div className="tile bg-gradient-to-br from-tick-wash to-white">
                <b className="text-tick">{book.fixed_alone}</b>
                <span className="text-sm text-ink-soft">fixed on your own</span>
              </div>
              <div className="tile bg-gradient-to-br from-pen-wash to-white">
                <b className="text-pen">{book.groups.length}</b>
                <span className="text-sm text-ink-soft">kinds to remember</span>
              </div>
            </div>
          </>
        )}
      </div>

      {error && <Alert kind="error">{error}</Alert>}
      {!book && !error && <p role="status">Loading…</p>}

      {book && book.mistakes === 0 && (
        <p className="card p-6 text-center text-lg text-ink-soft">
          Nothing here yet. When you check a page that has a slip, it is saved
          here with the rule, so you can revise it before the exam.
        </p>
      )}

      {book && book.topics.length > 0 && (
        <section
          aria-label="How you are doing by topic"
          className="break-inside-avoid"
        >
          <h2 className="text-xl font-bold">
            How you are doing, topic by topic
          </h2>
          <ul className="mt-2 flex flex-col gap-2">
            {book.topics.map((t) => (
              <li key={t.topic} className="card !rounded-[18px] px-4 py-3">
                <div className="flex items-baseline justify-between gap-3">
                  <span className="font-medium">{t.topic}</span>
                  <span
                    className={`text-sm font-semibold ${
                      t.status === "strong"
                        ? "text-tick"
                        : t.status === "practise"
                          ? "text-mark"
                          : "text-ink-soft"
                    }`}
                  >
                    {t.advice}
                  </span>
                </div>
                <div
                  className="mt-2 h-2.5 overflow-hidden rounded-full bg-grid/70"
                  role="img"
                  aria-label={`${t.clean} of ${t.tries} pages needed little or no help`}
                >
                  <div
                    className={`grow h-full rounded-full ${t.status === "practise" ? "bg-gradient-to-r from-mark to-hi" : t.status === "new" ? "bg-gradient-to-r from-pen to-violet" : "bg-gradient-to-r from-tick to-aqua"}`}
                    style={{ width: `${(t.clean / t.tries) * 100}%` }}
                  />
                </div>
                <p className="mt-1 text-xs text-ink-soft">
                  {t.clean} of {t.tries} pages needed little or no help
                </p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {book && book.mistakes > 0 && (
        <>
          <section
            aria-label="Before the exam"
            className="card break-inside-avoid !rounded-[24px] bg-gradient-to-br from-pen-wash to-white p-5"
          >
            <h2 className="text-xl font-bold">Before the exam, remember</h2>
            <ul className="mt-2 flex flex-col gap-1.5">
              {book.checklist.map((t) => (
                <li key={t} className="flex gap-2">
                  <span className="mt-0.5 text-tick" aria-hidden="true">
                    ✓
                  </span>
                  {t}
                </li>
              ))}
            </ul>
          </section>
          <div className="flex flex-col gap-3">
            {book.groups.map((g) => (
              <Group key={g.id} g={g} onPractice={onPractice} />
            ))}
          </div>
        </>
      )}

      {book && book.sessions > 0 && (
        <div className="no-print mt-4 border-t border-grid pt-4 text-sm text-ink-soft">
          {!sure ? (
            <button
              type="button"
              className="min-h-11 underline"
              onClick={() => setSure(true)}
            >
              Delete my history
            </button>
          ) : (
            <p className="flex flex-wrap items-center gap-3">
              This removes every page you checked on this device. It cannot be
              undone.
              <button
                type="button"
                className="min-h-11 rounded-full bg-mark px-4 font-semibold text-white"
                onClick={() => void forget()}
              >
                Delete it all
              </button>
              <button
                type="button"
                className="min-h-11 underline"
                onClick={() => setSure(false)}
              >
                Keep it
              </button>
            </p>
          )}
        </div>
      )}
    </section>
  );
}
