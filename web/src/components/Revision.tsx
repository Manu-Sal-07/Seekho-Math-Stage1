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
    <article className="break-inside-avoid rounded-page border border-grid bg-sheet p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h3 className="text-lg font-semibold">{g.name}</h3>
        <span className="text-sm font-medium text-mark">
          {g.count === 1 ? "once" : `${g.count} times`}
        </span>
      </div>
      {g.belief && (
        <p className="mt-1 text-sm text-ink-soft">
          What I believed:{" "}
          <span className="font-hand text-lg text-ink">{g.belief}</span>
        </p>
      )}

      <p className="mt-3 rounded-xl bg-tick-wash px-3 py-2">
        <span className="block text-xs font-semibold text-tick">The rule</span>
        {g.rule}
      </p>
      {g.check && (
        <p className="mt-2 rounded-xl bg-hi-wash px-3 py-2">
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
            className="rounded-xl border border-grid px-3 py-2 text-sm"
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
          className="min-h-11 text-sm font-medium text-pen"
          onClick={onBack}
        >
          Back
        </button>
        {book && book.mistakes > 0 && (
          <button
            type="button"
            className="min-h-11 rounded-full border border-grid bg-sheet px-4 text-sm font-semibold"
            onClick={() => window.print()}
          >
            Print or save as PDF
          </button>
        )}
      </div>

      <div>
        <h1 id="rev-h" className="text-3xl font-semibold tracking-tight">
          My mistakes
        </h1>
        {book && book.mistakes > 0 && (
          <p className="mt-1 text-ink-soft">
            {book.mistakes} slip{book.mistakes === 1 ? "" : "s"} found so far,
            and you fixed {book.fixed_alone} on your own. Read this the night
            before the exam.
          </p>
        )}
      </div>

      {error && <Alert kind="error">{error}</Alert>}
      {!book && !error && <p role="status">Loading…</p>}

      {book && book.mistakes === 0 && (
        <p className="rounded-page border border-grid bg-sheet p-4 text-ink-soft">
          Nothing here yet. When you check a page that has a slip, it is saved
          here with the rule, so you can revise it before the exam.
        </p>
      )}

      {book && book.topics.length > 0 && (
        <section
          aria-label="How you are doing by topic"
          className="break-inside-avoid"
        >
          <h2 className="font-semibold">How you are doing, topic by topic</h2>
          <ul className="mt-2 flex flex-col gap-2">
            {book.topics.map((t) => (
              <li
                key={t.topic}
                className="rounded-xl border border-grid bg-sheet px-3 py-2"
              >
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
                  className="mt-1.5 h-2 overflow-hidden rounded-full bg-grid"
                  role="img"
                  aria-label={`${t.clean} of ${t.tries} pages needed little or no help`}
                >
                  <div
                    className={`h-full ${t.status === "practise" ? "bg-mark" : "bg-tick"}`}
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
            className="break-inside-avoid rounded-page border border-pen/40 bg-pen-wash p-4"
          >
            <h2 className="font-semibold">Before the exam, remember</h2>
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
