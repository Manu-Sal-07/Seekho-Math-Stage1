import { useEffect, useState } from "react";
import { api, type Doubt, setPendingDoubt } from "../api/client";
import { Alert } from "./ui";

type Incoming = { code: string; question: string; mine: boolean };
type Props = {
  incoming: Incoming | null;
  onBack: () => void;
  onTry: (question: string) => void;
};

const tone: Record<string, string> = {
  clean: "text-tick",
  alone: "text-tick",
  hints: "text-pen",
  stuck: "text-mark",
  open: "text-ink-soft",
};

const link = (code: string) => `${location.origin}/?doubt=${code}`;

function Mine({ d, onDelete }: { d: Doubt; onDelete: (c: string) => void }) {
  const [copied, setCopied] = useState(false);
  const share = async () => {
    const text = `Can you solve this? ${d.question}`;
    try {
      if (navigator.share) {
        await navigator.share({ text, url: link(d.code) });
        return;
      }
      await navigator.clipboard.writeText(`${text}\n${link(d.code)}`);
      setCopied(true);
    } catch {
      /* the share sheet was closed */
    }
  };
  return (
    <li className="card spot !rounded-[24px] p-5">
      <p className="font-hand text-xl">{d.question}</p>
      <p className="mt-1 text-sm text-ink-soft">
        Code{" "}
        <span className="rounded-lg bg-pen-wash px-2 py-0.5 font-mono font-semibold tracking-[0.25em] text-pen">
          {d.code}
        </span>
        {d.expired ? " · expired" : ""}
      </p>
      {d.attempts.length === 0 ? (
        <p className="mt-2 text-sm text-ink-soft">
          No friend has tried it yet.
        </p>
      ) : (
        <ul className="mt-2 flex flex-col gap-1" aria-label="Friends who tried">
          {d.attempts.map((a, i) => (
            <li
              key={i}
              className={`flex items-center gap-2 text-sm font-semibold ${tone[a.outcome]}`}
            >
              <span
                className="size-2 rounded-full bg-current"
                aria-hidden="true"
              />
              {a.who} {a.label}
            </li>
          ))}
        </ul>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        {!d.expired && (
          <button
            type="button"
            className="min-h-11 rounded-full bg-pen px-4 text-sm font-semibold text-white hover:bg-pen-dark"
            onClick={() => void share()}
          >
            {copied ? "Copied" : "Send to a friend"}
          </button>
        )}
        <button
          type="button"
          className="min-h-11 rounded-full border border-grid px-4 text-sm font-semibold"
          onClick={() => onDelete(d.code)}
        >
          Delete
        </button>
      </div>
    </li>
  );
}

/** Share a doubt with friends, or try one a friend sent. Only the question is shared. */
export function Doubts({ incoming, onBack, onTry }: Props) {
  const [question, setQuestion] = useState("");
  const [list, setList] = useState<Doubt[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = () =>
    api
      .myDoubts()
      .then(setList)
      .catch((e: Error) => setError(e.message));
  useEffect(() => {
    void load();
  }, []);

  async function post() {
    setBusy(true);
    setError(null);
    try {
      await api.shareDoubt(question);
      setQuestion("");
      await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(code: string) {
    await api.deleteDoubt(code).catch(() => undefined);
    await load();
  }

  return (
    <section className="flex flex-col gap-4" aria-labelledby="doubt-h">
      <button
        type="button"
        className="min-h-11 self-start rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold text-pen backdrop-blur hover:bg-white"
        onClick={onBack}
      >
        Back
      </button>
      <h1
        id="doubt-h"
        className="text-4xl font-extrabold tracking-tight sm:text-5xl"
      >
        Doubts with <span className="gradient-text">friends</span>
      </h1>

      {incoming && (
        <section
          aria-label="A doubt from a friend"
          className="card !rounded-[26px] bg-gradient-to-br from-pen-wash via-white to-hi-wash p-5"
        >
          <h2 className="font-semibold">
            {incoming.mine ? "Your doubt" : "A friend sent you this"}
          </h2>
          <p className="mt-2 font-hand text-2xl">{incoming.question}</p>
          {incoming.mine ? (
            <p className="mt-2 text-sm text-ink-soft">
              Friends open this link to try it. You see how they did below.
            </p>
          ) : (
            <>
              <p className="mt-2 text-sm text-ink-soft">
                Try it in your own notebook, then check your working. Your
                friend only sees how it went, never your working.
              </p>
              <button
                type="button"
                className="mt-3 min-h-11 rounded-full bg-pen px-5 font-semibold text-white hover:bg-pen-dark"
                onClick={() => {
                  setPendingDoubt(incoming.code);
                  onTry(incoming.question);
                }}
              >
                Try it
              </button>
            </>
          )}
        </section>
      )}

      <section
        className="card flex flex-col gap-2 p-5"
        aria-label="Share a doubt"
      >
        <label htmlFor="doubt-q" className="font-semibold">
          Stuck on a question? Ask your friends
        </label>
        <textarea
          id="doubt-q"
          data-math
          value={question}
          maxLength={300}
          rows={3}
          placeholder="Write only the question, for example: Solve x² − 5x + 6 = 0"
          onChange={(e) => setQuestion(e.target.value)}
          className="rounded-xl border border-grid bg-white/80 px-3 py-2 font-hand text-xl"
        />
        <p className="text-xs text-ink-soft">
          Only this question is shared, through a link that stops working after
          7 days. You can delete it any time.
        </p>
        {error && <Alert kind="error">{error}</Alert>}
        <button
          type="button"
          disabled={busy || question.trim().length < 5}
          className="min-h-11 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark disabled:opacity-40"
          onClick={() => void post()}
        >
          Make a link
        </button>
      </section>

      <section aria-label="My shared doubts" className="flex flex-col gap-2">
        <h2 className="text-2xl font-bold">Doubts I shared</h2>
        {list === null && !error && <p role="status">Loading…</p>}
        {list?.length === 0 && (
          <p className="text-ink-soft">Nothing shared yet.</p>
        )}
        <ul className="flex flex-col gap-3">
          {list?.map((d) => (
            <Mine key={d.code} d={d} onDelete={(c) => void remove(c)} />
          ))}
        </ul>
      </section>
    </section>
  );
}
