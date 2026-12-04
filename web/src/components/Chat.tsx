import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { api, type ReadResponse, type SessionView } from "../api/client";
import {
  canListen,
  canSpeak,
  listen,
  onSpeakingChange,
  SILENCE,
  speak,
  speakingText,
  speechEnded,
  stopSpeaking,
  type Listener,
} from "../voice";
import { Notebook } from "./Notebook";
import { TwinWork } from "./TwinWork";
import { hasBox, PhotoStage } from "./PhotoStage";
import { Confetti } from "./Confetti";
import { Scribble } from "./Scribble";
import { StepPhoto } from "./StepPhoto";
import { Alert, Button, HelpMeter } from "./ui";

type Props = {
  initial: SessionView;
  question: string;
  lines: string[];
  photo: string | null;
  boxes: (number[] | null)[];
  onRestart: () => void;
  onMistakes: () => void;
  onPractice: (read: ReadResponse, photo: string | null) => void;
};

export function Chat({
  initial,
  question,
  lines,
  photo,
  boxes,
  onRestart,
  onMistakes,
  onPractice,
}: Props) {
  const [session, setSession] = useState(initial);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [micOk, setMicOk] = useState(false);
  const [listening, setListening] = useState(false);
  const [readAloud, setReadAloud] = useState(false);
  const [typedView, setTypedView] = useState(false);
  const [scribbling, setScribbling] = useState(false);
  const [stepFile, setStepFile] = useState<File | null>(null);
  const stepInput = useRef<HTMLInputElement>(null);
  const [practice, setPractice] = useState(false); // the student said yes to an extra problem
  const speaking = useSyncExternalStore(onSpeakingChange, speakingText);
  const listener = useRef<Listener | null>(null);
  const end = useRef<HTMLDivElement>(null);
  // One key per message the student sends; a retry of the same message reuses it.
  const pending = useRef<{ text: string; key: string } | null>(null);

  // a burst when the student's own fix goes through (not when a page was clean from the start)
  const [cheer, setCheer] = useState(0);
  const was = useRef(session.status);
  useEffect(() => {
    if (
      was.current === "tutoring" &&
      session.status === "resolved" &&
      session.break_line
    )
      setCheer((n) => n + 1);
    was.current = session.status;
  }, [session.status, session.break_line]);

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
  const busyNow = useRef(false);
  busyNow.current = busy;
  useEffect(() => {
    // the same page may be open on another device: pick up its replies while this one is tutoring
    if (session.status !== "tutoring") return;
    const pull = async () => {
      if (document.hidden || busyNow.current) return;
      try {
        const s = await api.getSession(session.id);
        setSession((cur) =>
          s.messages.length > cur.messages.length ? s : cur,
        );
      } catch {
        /* offline for a moment: try again next time */
      }
    };
    const t = setInterval(() => void pull(), 3000);
    document.addEventListener("visibilitychange", pull); // back on this tab: catch up at once
    return () => {
      clearInterval(t);
      document.removeEventListener("visibilitychange", pull);
    };
  }, [session.id, session.status]);
  useEffect(() => {
    void canListen().then(setMicOk);
    return () => stopSpeaking();
  }, []);
  useEffect(() => {
    if (
      readAloud &&
      !talking.current &&
      lastTutor &&
      speakingText() !== lastTutor.text
    )
      void speak(lastTutor.text, session.lang);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [readAloud, lastTutor?.text]);

  async function send(override?: string): Promise<SessionView | null> {
    const value = (override ?? text).trim();
    if (!value || busy) return null;
    if (pending.current?.text !== value)
      pending.current = { text: value, key: crypto.randomUUID() };
    setBusy(true);
    setError(null);
    try {
      const next = await api.reply(session.id, value, pending.current.key);
      setSession(next);
      setText("");
      pending.current = null;
      return next;
    } catch (e) {
      setError((e as Error).message);
      return null;
    } finally {
      setBusy(false);
    }
  }

  // ---- talk mode: listen, send, answer aloud, listen again, until the student stops it
  const [talk, setTalk] = useState(false);
  const [phase, setPhase] = useState<"listen" | "think" | "speak" | null>(null);
  const talking = useRef(false);
  const latest = useRef(session);
  latest.current = session;

  function stopTalk(note?: string) {
    talking.current = false;
    setTalk(false);
    setPhase(null);
    listener.current?.stop();
    stopSpeaking();
    if (note) setError(note);
  }

  async function heardOnce(): Promise<
    { text: string } | { silence: true } | { error: string }
  > {
    return new Promise((resolve) => {
      let got = "";
      listen(
        latest.current.lang,
        (t) => (got = t),
        (err) => {
          if (err === SILENCE) resolve({ silence: true });
          else if (err) resolve({ error: err });
          else resolve(got.trim() ? { text: got.trim() } : { silence: true });
        },
        { auto: true },
      )
        .then((l) => (listener.current = l))
        .catch(() =>
          resolve({
            error: "I can’t use the microphone. Please type your reply.",
          }),
        );
    });
  }

  async function talkLoop() {
    let quiet = 0;
    while (talking.current) {
      setPhase("listen");
      const heard = await heardOnce();
      if (!talking.current) return;
      if ("error" in heard) return stopTalk(heard.error);
      if ("silence" in heard) {
        if (++quiet >= 2)
          return stopTalk(
            "I stopped listening because I could not hear you. Tap Talk to start again.",
          );
        continue;
      }
      quiet = 0;
      setPhase("think");
      const next = await send(heard.text);
      if (!talking.current) return;
      if (!next) return stopTalk();
      const reply = [...next.messages]
        .reverse()
        .find((m) => m.role === "tutor");
      if (reply) {
        setPhase("speak");
        void speak(reply.text, next.lang);
        await speechEnded();
      }
      if (next.status !== "tutoring") return stopTalk();
    }
  }

  function toggleTalk() {
    if (talking.current) {
      stopTalk();
      return;
    }
    setError(null);
    stopSpeaking();
    talking.current = true;
    setTalk(true);
    void talkLoop();
  }
  useEffect(() => () => stopTalk(), []); // eslint-disable-line react-hooks/exhaustive-deps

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
      className={`flex flex-col gap-2 ${glass ? "max-h-[min(var(--chat-h,32vh),calc(100dvh-19rem))] overflow-y-auto overscroll-contain pr-0.5" : ""}`}
      aria-live="polite"
      aria-label="Conversation"
    >
      {session.messages.map((m, i) => {
        const isTutor = m.role === "tutor";
        const playing = speaking === m.text;
        return (
          <li
            key={i}
            className={
              isTutor
                ? glass
                  ? "max-w-[92%] self-start rounded-[20px] rounded-bl-md border border-white/70 bg-white/65 px-3.5 py-2.5 text-[15px] leading-snug shadow-sm"
                  : "max-w-[92%] self-start rounded-2xl rounded-tl-md border border-grid bg-sheet px-4 py-3"
                : glass
                  ? "max-w-[86%] self-end rounded-[20px] rounded-br-md bg-pen px-3.5 py-2 font-hand text-xl text-white shadow-sm"
                  : "max-w-[85%] self-end rounded-2xl rounded-br-md bg-pen-wash px-4 py-2.5 font-hand text-xl"
            }
          >
            {m.text}
            {isTutor && canSpeak() && (
              <button
                type="button"
                aria-label={playing ? "Stop reading" : "Read this aloud"}
                aria-pressed={playing}
                className={`ml-1.5 inline-grid size-7 place-items-center rounded-full align-middle transition-colors ${
                  playing ? "bg-pen text-white" : "text-pen hover:bg-pen-wash"
                }`}
                onClick={() => void speak(m.text, session.lang)}
              >
                {playing ? (
                  <span
                    className="size-2.5 rounded-[3px] bg-current"
                    aria-hidden="true"
                  />
                ) : (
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
                )}
              </button>
            )}
          </li>
        );
      })}
      {busy && (
        <li
          className="flex w-fit items-center gap-1 self-start rounded-[20px] rounded-bl-md bg-white/65 px-4 py-3"
          aria-label="Tutor is thinking"
        >
          {[0, 1, 2].map((n) => (
            <span
              key={n}
              className="size-1.5 animate-pulse rounded-full bg-ink-soft"
              style={{ animationDelay: `${n * 160}ms` }}
            />
          ))}
        </li>
      )}
      <div ref={end} />
    </ul>
  );

  const composer = (glass: boolean) =>
    open ? (
      <div className="flex flex-col gap-1.5">
        {scribbling && (
          <Scribble
            title="Write your reply"
            onClose={() => setScribbling(false)}
            onUse={(lines) => {
              setText(lines.join(" ; ").slice(0, 300));
              setScribbling(false);
            }}
          />
        )}
        {stepFile && (
          <StepPhoto
            file={stepFile}
            guess={session.break_line}
            onClose={() => setStepFile(null)}
            onUse={(line) => {
              setStepFile(null);
              setText(line);
              void send(line);
            }}
          />
        )}
        <input
          ref={stepInput}
          type="file"
          accept="image/*"
          capture="environment"
          className="sr-only"
          aria-label="Photo of your corrected step"
          onChange={(e) => {
            setStepFile(e.target.files?.[0] ?? null);
            e.target.value = "";
          }}
        />
        {talk && phase && (
          <p
            role="status"
            aria-live="polite"
            className="flex items-center gap-2 rounded-full bg-pen-wash/80 px-3 py-2 text-sm font-medium"
          >
            <span
              aria-hidden="true"
              className={`size-3 rounded-full ${
                phase === "listen"
                  ? "bg-mark motion-safe:animate-pulse"
                  : phase === "think"
                    ? "bg-hi motion-safe:animate-bounce"
                    : "bg-tick motion-safe:animate-pulse"
              }`}
            />
            {phase === "listen"
              ? "Listening… just talk"
              : phase === "think"
                ? "Thinking…"
                : "Speaking… tap Talk to stop"}
          </p>
        )}
        {error && <Alert kind="error">{error}</Alert>}
        <form
          className={`flex items-center gap-1.5 ${glass ? "rounded-full border border-white/70 bg-white/60 p-1 shadow-inner" : ""}`}
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
        >
          <input
            aria-label="Your reply"
            data-math
            className={`min-h-11 min-w-0 flex-1 px-3 font-hand text-xl outline-offset-4 ${
              glass
                ? "rounded-full bg-transparent"
                : "rounded-xl border border-grid bg-sheet"
            }`}
            value={text}
            maxLength={300}
            placeholder="Write the fixed line, or tell me your thinking"
            onChange={(e) => setText(e.target.value)}
          />
          <button
            type="button"
            aria-label="Upload a photo of your corrected step"
            title="Upload a photo of your step"
            onClick={() => stepInput.current?.click()}
            className="grid size-10 shrink-0 place-items-center rounded-full text-pen hover:bg-white/80"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M4 8h3l1.5-2h7L17 8h3v11H4V8Z"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
              <circle
                cx="12"
                cy="13"
                r="3.2"
                stroke="currentColor"
                strokeWidth="1.8"
              />
            </svg>
          </button>
          <button
            type="button"
            aria-label="Write your reply by hand"
            title="Write by hand"
            onClick={() => setScribbling(true)}
            className="grid size-10 shrink-0 place-items-center rounded-full text-pen hover:bg-white/80"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M4 20l1-4L16.5 4.5a2.1 2.1 0 0 1 3 3L8 19l-4 1Z"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
            </svg>
          </button>
          {micOk && (
            <button
              type="button"
              aria-label={
                talk ? "Stop talking with the tutor" : "Talk with the tutor"
              }
              aria-pressed={talk}
              title="Talk with the tutor"
              onClick={toggleTalk}
              className={`grid size-10 shrink-0 place-items-center rounded-full transition-colors ${
                talk ? "bg-pen text-white" : "text-pen hover:bg-white/80"
              }`}
            >
              <svg
                width="20"
                height="20"
                viewBox="0 0 24 24"
                fill="none"
                aria-hidden="true"
              >
                <path
                  d="M4 10v4M8 7v10M12 4v16M16 7v10M20 10v4"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
              </svg>
            </button>
          )}
          {micOk && (
            <button
              type="button"
              aria-label={listening ? "Stop recording" : "Speak your reply"}
              aria-pressed={listening}
              onClick={() => void toggleMic()}
              className={`grid size-10 shrink-0 place-items-center rounded-full transition-colors ${
                listening
                  ? "bg-mark-wash text-mark"
                  : "text-pen hover:bg-white/80"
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
          <button
            type="submit"
            aria-label="Send"
            disabled={busy || !text.trim()}
            className="grid size-10 shrink-0 place-items-center rounded-full bg-pen text-white shadow-sm transition-opacity hover:bg-pen-dark disabled:opacity-35"
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M12 19V5M5.5 11.5 12 5l6.5 6.5"
                stroke="currentColor"
                strokeWidth="2.4"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </form>
        {canSpeak() && (
          <label className="flex w-fit items-center gap-2 pl-2 text-xs text-ink-soft">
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
          className="spot rounded-[24px] border border-hi/70 bg-gradient-to-br from-hi-wash via-white to-hi-wash p-4 shadow-[0_18px_40px_-22px_rgba(200,150,0,0.6)]"
          aria-label="Next problem"
        >
          <p className="font-semibold">Now you try one</p>
          <p className="text-sm text-ink-soft">
            Same idea, different numbers. Show me your working to see if it has
            clicked.
          </p>
          <p className="mt-1.5 font-hand text-2xl">{session.twin_problem}</p>
          {session.status === "resolved" && (
            <TwinWork question={session.twin_problem} onWork={onPractice} />
          )}
        </section>
      )}

      {allClear && session.twin_problem && (
        <section
          className="rounded-[20px] border border-tick/50 bg-tick-wash/85 p-3.5"
          aria-label="Extra practice"
        >
          {practice ? (
            <>
              <p className="font-semibold">Try this one on your own</p>
              <p className="mt-1.5 font-hand text-2xl">
                {session.twin_problem}
              </p>
              <TwinWork question={session.twin_problem} onWork={onPractice} />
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

      {session.status !== "tutoring" && session.break_line !== null && (
        <button
          type="button"
          className="self-start min-h-11 text-sm font-medium text-pen underline"
          onClick={onMistakes}
        >
          Saved to My mistakes. See my revision sheet
        </button>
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
      <Confetti fire={cheer} />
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
