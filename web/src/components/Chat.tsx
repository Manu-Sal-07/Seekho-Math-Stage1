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
  const listener = useRef<Listener | null>(null);
  const end = useRef<HTMLDivElement>(null);
  // One key per message the student sends; a retry of the same message reuses it.
  const pending = useRef<{ text: string; key: string } | null>(null);

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [session.messages.length]);
  useEffect(() => {
    void canListen().then(setMicOk);
    return () => stopSpeaking();
  }, []);

  const lastTutor = [...session.messages]
    .reverse()
    .find((m) => m.role === "tutor");
  useEffect(() => {
    if (readAloud && lastTutor) void speak(lastTutor.text, session.lang);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readAloud, lastTutor?.text]);

  const open = session.status === "tutoring";
  const lastStudent = [...session.messages]
    .reverse()
    .find((m) => m.role === "student");
  const stageOn = !!photo && !typedView && hasBox(boxes, session.break_line);
  const fixedText =
    session.status === "resolved" && session.break_line
      ? lastStudent?.text
      : null;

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

  return (
    <>
      {question && (
        <section aria-label="Question" className="pt-2">
          <p className="text-sm font-medium text-ink-soft">Question</p>
          <p className="font-hand text-2xl leading-snug">{question}</p>
        </section>
      )}

      {stageOn ? (
        <>
          <PhotoStage
            photo={photo}
            boxes={boxes}
            breakLine={session.break_line}
            fixed={!!fixedText}
            hint={open ? (lastTutor?.text ?? null) : null}
            lang={session.lang}
            onWrongLine={() => setTypedView(true)}
          />
          <button
            type="button"
            className="self-start text-sm font-medium text-pen underline underline-offset-2"
            onClick={() => setTypedView(true)}
          >
            Show as typed lines
          </button>
        </>
      ) : (
        <>
          <Notebook
            lines={lines}
            breakLine={session.break_line}
            fixedText={fixedText}
          />
          {photo && hasBox(boxes, session.break_line) && (
            <button
              type="button"
              className="self-start text-sm font-medium text-pen underline underline-offset-2"
              onClick={() => setTypedView(false)}
            >
              Show on my photo
            </button>
          )}
        </>
      )}

      {open && session.level && <HelpMeter level={session.level} />}

      <ul
        className="flex flex-col gap-3"
        aria-live="polite"
        aria-label="Conversation"
      >
        {session.messages.map((m, i) =>
          stageOn && open && m === lastTutor ? null : (
            <li
              key={i}
              className={
                m.role === "tutor"
                  ? "max-w-[92%] self-start rounded-2xl rounded-tl-md border border-grid bg-sheet px-4 py-3"
                  : "max-w-[85%] self-end rounded-2xl rounded-br-md bg-pen-wash px-4 py-2.5 font-hand text-xl"
              }
            >
              {m.text}
              {m.role === "tutor" && canSpeak() && (
                <button
                  type="button"
                  aria-label="Read this aloud"
                  className="ml-2 inline-grid size-8 place-items-center rounded-full align-middle text-pen hover:bg-pen-wash"
                  onClick={() => void speak(m.text, session.lang)}
                >
                  <svg
                    width="18"
                    height="18"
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
          ),
        )}
      </ul>

      {session.twin_problem && (
        <section
          className="rounded-page border border-hi bg-hi-wash p-4"
          aria-label="Next problem"
        >
          <p className="font-semibold">Now you try one</p>
          <p className="text-sm text-ink-soft">Same idea, different numbers.</p>
          <p className="mt-2 font-hand text-2xl">{session.twin_problem}</p>
        </section>
      )}

      {session.status === "needs_teacher" && (
        <Alert kind="warn">
          Show your notebook to your teacher, starting at line{" "}
          {session.break_line}. You already found where it changes.
        </Alert>
      )}

      {error && <Alert kind="error">{error}</Alert>}
      <div ref={end} />

      {open ? (
        <div className="sticky bottom-0 -mx-4 flex flex-col gap-2 border-t border-grid bg-paper px-4 py-3 sm:-mx-6 sm:px-6">
          {canSpeak() && (
            <label className="flex w-fit items-center gap-2 text-sm text-ink-soft">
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
          <form
            className="flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              void send();
            }}
          >
            <input
              aria-label="Your reply"
              className="min-h-12 min-w-0 flex-1 rounded-xl border border-grid bg-sheet px-3 font-hand text-xl"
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
                className={`grid size-12 shrink-0 place-items-center rounded-xl border transition-colors ${
                  listening
                    ? "border-mark bg-mark-wash text-mark"
                    : "border-grid bg-sheet text-pen hover:bg-pen-wash"
                }`}
              >
                {listening ? (
                  <span
                    className="size-3.5 rounded-sm bg-mark"
                    aria-hidden="true"
                  />
                ) : (
                  <svg
                    width="22"
                    height="22"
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
            <Button type="submit" disabled={busy || !text.trim()}>
              {busy ? "Sending…" : "Send"}
            </Button>
          </form>
        </div>
      ) : (
        <Button className="self-start" onClick={onRestart}>
          Try another question
        </Button>
      )}
    </>
  );
}
