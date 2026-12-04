import { useEffect, useRef, useState } from "react";
import { api, type SessionView } from "../api/client";
import {
  canListen,
  canSpeak,
  listen,
  speak,
  stopSpeaking,
  type Listener,
} from "../voice";
import { Notebook } from "./Notebook";
import { hasBox, PhotoStage } from "./PhotoStage";
import { Alert, Button, HelpMeter } from "./ui";

type Props = {
  initial: SessionView;
  question: string;
  lines: string[];
  photo: string | null;
  boxes: (number[] | null)[];
  onRestart: () => void;
};

export function Chat({
  initial,
  question,
  lines,
  photo,
  boxes,
  onRestart,
}: Props) {
  const [session, setSession] = useState(initial);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [micOk, setMicOk] = useState(false);
  const [listening, setListening] = useState(false);
  const [readAloud, setReadAloud] = useState(false);
  const [typedView, setTypedView] = useState(false);
  const [practice, setPractice] = useState(false); // the student said yes to an extra problem
  const listener = useRef<Listener | null>(null);
  const end = useRef<HTMLDivElement>(null);
  // One key per message the student sends; a retry of the same message reuses it.
  const pending = useRef<{ text: string; key: string } | null>(null);

  const open = session.status === "tutoring";
  const allClear = session.status === "resolved" && session.break_line === null;
  const lastTutor = [...session.messages]
    .reverse()
    .find((m) => m.role === "tutor");
  const lastStudent = [...session.messages]
    .reverse()
    .find((m) => m.role === "student");
  const fixedText =
    session.status === "resolved" && session.break_line
      ? lastStudent?.text
      : null;
  const stageOn =
    !!photo &&
    !typedView &&
    (session.break_line === null
      ? boxes.some((b) => b && b.length === 4)
      : hasBox(boxes, session.break_line));

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [session.messages.length, busy]);
  useEffect(() => {
    void canListen().then(setMicOk);
    return () => stopSpeaking();
  }, []);
  useEffect(() => {
    if (readAloud && lastTutor) void speak(lastTutor.text, session.lang);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readAloud, lastTutor?.text]);

  async function send() {
    const value = text.trim();
    if (!value || busy) return;
    if (pending.current?.text !== value)
      pending.current = { text: value, key: crypto.randomUUID() };
    setBusy(true);
    setError(null);
    try {
      setSession(await api.reply(session.id, value, pending.current.key));
      setText("");
      pending.current = null;
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function toggleMic() {
    if (listening) {
      listener.current?.stop();
      return;
    }
    setError(null);
    stopSpeaking();
    try {
      setListening(true);
      listener.current = await listen(
        session.lang,
        (t) => setText((old) => (old ? `${old} ${t}` : t)), // the student reviews it before sending
        (err) => {
          setListening(false);
          if (err) setError(err);
        },
      );
    } catch {
      setListening(false);
      setError("I can’t use the microphone. Please type your reply.");
    }
  }

  const messages = (glass: boolean) => (
    <ul
      className={`flex flex-col gap-2.5 ${glass ? "max-h-[34vh] overflow-y-auto pr-1" : ""}`}
      aria-live="polite"
      aria-label="Conversation"
    >
      {session.messages.map((m, i) => (
        <li
          key={i}
          className={
            m.role === "tutor"
              ? `max-w-[94%] self-start rounded-2xl rounded-tl-md px-3.5 py-2.5 ${
                  glass
                    ? "border border-white/70 bg-white/60 text-[15px] leading-snug"
                    : "border border-grid bg-sheet px-4 py-3"
                }`
              : `max-w-[88%] self-end rounded-2xl rounded-br-md bg-pen-wash/90 px-3.5 py-2 font-hand text-xl`
          }
        >
          {m.text}
          {m.role === "tutor" && canSpeak() && (
            <button
              type="button"
              aria-label="Read this aloud"
              className="ml-1.5 inline-grid size-7 place-items-center rounded-full align-middle text-pen hover:bg-pen-wash"
              onClick={() => void speak(m.text, session.lang)}
            >
              <svg
                width="17"
                height="17"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
              >
                <path d="M4 10v4h3l5 4V6L7 10H4Z" fill="currentColor" />
                <path
                  d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                />
              </svg>
            </button>
          )}
        </li>
      ))}
      {busy && (
        <li
          className="self-start rounded-2xl bg-white/60 px-3.5 py-2 text-sm text-ink-soft"
          aria-live="polite"
        >
          Thinking…
        </li>
      )}
      <div ref={end} />
    </ul>
  );

  const composer = (glass: boolean) =>
    open ? (
      <div className="flex flex-col gap-1.5">
        {error && <Alert kind="error">{error}</Alert>}
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
        >
          <input
            aria-label="Your reply"
            className={`min-h-11 min-w-0 flex-1 rounded-xl border px-3 font-hand text-xl ${
              glass ? "border-white/80 bg-white/75" : "border-grid bg-sheet"
            }`}
            value={text}
            maxLength={300}
            placeholder="Write the fixed line, or tell me your thinking"
            onChange={(e) => setText(e.target.value)}
          />
          {micOk && (
            <button
              type="button"
              aria-label={listening ? "Stop recording" : "Speak your reply"}
              aria-pressed={listening}
              onClick={() => void toggleMic()}
              className={`grid size-11 shrink-0 place-items-center rounded-xl border transition-colors ${
                listening
                  ? "border-mark bg-mark-wash text-mark"
                  : "border-white/80 bg-white/75 text-pen hover:bg-white"
              }`}
            >
              {listening ? (
                <span
                  className="size-3.5 rounded-sm bg-mark"
                  aria-hidden="true"
                />
              ) : (
                <svg
                  width="21"
                  height="21"
                  viewBox="0 0 24 24"
                  fill="none"
                  aria-hidden="true"
                >
                  <rect
                    x="9"
                    y="3"
                    width="6"
                    height="11"
                    rx="3"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  />
                  <path
                    d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
              )}
            </button>
          )}
          <Button
            type="submit"
            className="!min-h-11"
            disabled={busy || !text.trim()}
          >
            {busy ? "…" : "Send"}
          </Button>
        </form>
        {canSpeak() && (
          <label className="flex w-fit items-center gap-2 text-xs text-ink-soft">
            <input
              type="checkbox"
              className="size-4 accent-pen"
              checked={readAloud}
              onChange={(e) => {
                setReadAloud(e.target.checked);
                if (!e.target.checked) stopSpeaking();
              }}
            />
            Read hints aloud
          </label>
        )}
      </div>
    ) : null;

  const after = (glass: boolean) => (
    <>
      {session.twin_problem && session.break_line !== null && (
        <section
          className="rounded-2xl border border-hi bg-hi-wash/90 p-3"
          aria-label="Next problem"
        >
          <p className="font-semibold">Now you try one</p>
          <p className="text-sm text-ink-soft">Same idea, different numbers.</p>
          <p className="mt-1.5 font-hand text-2xl">{session.twin_problem}</p>
        </section>
      )}

      {allClear && session.twin_problem && (
        <section
          className="rounded-2xl border border-tick/50 bg-tick-wash/90 p-3"
          aria-label="Extra practice"
        >
          {practice ? (
            <>
              <p className="font-semibold">Try this one on your own</p>
              <p className="mt-1.5 font-hand text-2xl">
                {session.twin_problem}
              </p>
            </>
          ) : (
            <>
              <p className="font-semibold">
                Want one more for extra confidence?
              </p>
              <p className="text-sm text-ink-soft">
                Same kind of question, new numbers. Your call.
              </p>
              <div className="mt-2 flex gap-2">
                <Button onClick={() => setPractice(true)}>
                  Yes, give me one
                </Button>
                <Button variant="quiet" onClick={onRestart}>
                  Not now
                </Button>
              </div>
            </>
          )}
        </section>
      )}

      {session.status === "needs_teacher" && (
        <Alert kind="warn">
          Show your notebook to your teacher, starting at line{" "}
          {session.break_line}. You already found where it changes.
        </Alert>
      )}

      {!glass && error && !open && <Alert kind="error">{error}</Alert>}

      {!open && !allClear && (
        <Button className="self-start" onClick={onRestart}>
          Try another question
        </Button>
      )}
    </>
  );

  if (stageOn && photo) {
    return (
      <PhotoStage
        photo={photo}
        boxes={boxes}
        breakLine={session.break_line}
        fixed={!!fixedText || allClear}
        badge={
          open && session.level ? (
            <HelpMeter level={session.level} compact />
          ) : null
        }
        onTyped={() => setTypedView(true)}
        onRestart={onRestart}
      >
        {messages(true)}
        {after(true)}
        {composer(true)}
      </PhotoStage>
    );
  }

  return (
    <>
      {question && (
        <section aria-label="Question" className="pt-2">
          <p className="text-sm font-medium text-ink-soft">Question</p>
          <p className="font-hand text-2xl leading-snug">{question}</p>
        </section>
      )}

      <Notebook
        lines={lines}
        breakLine={session.break_line}
        fixedText={fixedText}
      />
      {photo && (
        <button
          type="button"
          className="self-start text-sm font-medium text-pen underline underline-offset-2"
          onClick={() => setTypedView(false)}
        >
          Show on my photo
        </button>
      )}

      {open && session.level && <HelpMeter level={session.level} />}
      {messages(false)}
      {after(false)}
      {open && (
        <div className="sticky bottom-0 -mx-4 border-t border-grid bg-paper px-4 py-3 sm:-mx-6 sm:px-6">
          {composer(false)}
        </div>
      )}
    </>
  );
}
