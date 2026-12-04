import { useEffect, useState } from "react";
import { api, type ReadResponse, type RecentSession } from "../api/client";
import { typedRead } from "../typed";
import { Scan } from "./Scan";
import { Hero, Features } from "./Hero";
import { Scribble } from "./Scribble";
import { Alert, Button } from "./ui";

type Props = {
  onRead: (r: ReadResponse, photo: string | null) => void;
  onResume: (id: string) => Promise<void>;
  onDevices: () => void;
  onDoubts: () => void;
};

const EXAMPLES = [
  {
    title: "Linear equation",
    hint: "A sign slips when a term crosses the equals sign",
    question: "Solve 5x - 7 = 2x + 8",
    lines: ["5x - 7 = 2x + 8", "5x - 2x = 8 - 7", "3x = 1", "x = 1/3"],
  },
  {
    title: "Square of a sum",
    hint: "(x + 3)² is expanded too quickly",
    question: "Solve (x + 3)^2 = 2x + 15",
    lines: ["(x + 3)^2 = 2x + 15", "x^2 + 9 = 2x + 15", "x^2 - 2x - 6 = 0"],
  },
];

const LABEL = {
  tutoring: "Carry on",
  resolved: "Fixed",
  needs_teacher: "Ask your teacher",
} as const;

export function Start({ onRead, onResume, onDevices, onDoubts }: Props) {
  const [recent, setRecent] = useState<RecentSession[]>([]);
  useEffect(() => {
    api
      .mySessions()
      .then(setRecent)
      .catch(() => setRecent([]));
  }, []);
  const [mode, setMode] = useState<"photo" | "type">("photo");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [working, setWorking] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [scribbling, setScribbling] = useState(false);

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError(null);
    const url = URL.createObjectURL(file);
    setPreview(url);
    try {
      onRead(await api.read(file), url);
    } catch (e) {
      const msg = (e as Error).message;
      setError(
        /type your lines/i.test(msg)
          ? msg
          : `${msg} You can type your lines instead.`,
      );
      setMode("type");
    } finally {
      setBusy(false);
      setPreview(null);
    }
  }

  return (
    <>
      <Hero
        onStart={() =>
          document
            .getElementById("start-card")
            ?.scrollIntoView({ behavior: "smooth", block: "center" })
        }
        onExample={() =>
          document
            .getElementById("examples")
            ?.scrollIntoView({ behavior: "smooth", block: "center" })
        }
      />

      <div
        id="start-card"
        className="card rise mx-auto flex w-full max-w-2xl scroll-mt-24 flex-col gap-5 p-4 sm:p-6"
        style={{ "--i": 5 } as React.CSSProperties}
      >
        <div
          role="tablist"
          aria-label="How to share your working"
          className="flex gap-1 rounded-2xl bg-white/60 p-1 shadow-inner"
        >
          {(["photo", "type"] as const).map((m) => (
            <button
              key={m}
              role="tab"
              type="button"
              aria-selected={mode === m}
              onClick={() => setMode(m)}
              className={`min-h-11 flex-1 rounded-xl px-3 text-base font-semibold transition-all ${
                mode === m
                  ? "bg-white text-pen shadow-md"
                  : "text-ink-soft hover:text-ink"
              }`}
            >
              {m === "photo" ? "Photo of my page" : "Type it in"}
            </button>
          ))}
        </div>

        {mode === "photo" && busy && preview ? (
          <Scan
            photo={preview}
            steps={[
              "Finding your lines…",
              "Reading your handwriting…",
              "Checking it with a second reader…",
              "Almost there…",
            ]}
            className="py-2"
          />
        ) : mode === "photo" ? (
          <section className="flex flex-col gap-3">
            <label
              className={`graph drop grid cursor-pointer place-items-center px-6 py-14 text-center transition-transform hover:scale-[1.01] focus-within:ring-4 focus-within:ring-pen/25 ${busy ? "opacity-70" : ""}`}
            >
              <span className="flex flex-col items-center gap-3">
                <span className="pulse-ring grid size-20 place-items-center rounded-full bg-pen-wash">
                  <svg
                    width="44"
                    height="44"
                    viewBox="0 0 24 24"
                    fill="none"
                    aria-hidden="true"
                    className="text-pen"
                  >
                    <path
                      d="M4 8.5A2.5 2.5 0 0 1 6.5 6h1.4l1-1.6A1 1 0 0 1 9.8 4h4.4a1 1 0 0 1 .9.4l1 1.6h1.4A2.5 2.5 0 0 1 20 8.5v8A2.5 2.5 0 0 1 17.5 19h-11A2.5 2.5 0 0 1 4 16.5v-8Z"
                      stroke="currentColor"
                      strokeWidth="1.6"
                    />
                    <circle
                      cx="12"
                      cy="12.5"
                      r="3.2"
                      stroke="currentColor"
                      strokeWidth="1.6"
                    />
                  </svg>
                </span>
                <span className="font-display text-xl font-bold">
                  {busy ? "Reading your page…" : "Take a photo or choose one"}
                </span>
                <span className="max-w-xs text-sm text-ink-soft">
                  Put the question and all your steps in one picture. Keep your
                  name and face out of it.
                </span>
              </span>
              <input
                type="file"
                accept="image/*"
                capture="environment"
                className="sr-only"
                disabled={busy}
                onChange={(e) => void onFile(e.target.files?.[0])}
              />
            </label>
            {error && <Alert kind="error">{error}</Alert>}
          </section>
        ) : (
          <section className="flex flex-col gap-4">
            {error && <Alert kind="error">{error}</Alert>}
            <label className="flex flex-col gap-1.5 text-sm font-medium">
              Question
              <input
                data-math
                className="min-h-12 rounded-xl border border-grid bg-sheet px-3 font-hand text-xl"
                value={question}
                maxLength={500}
                placeholder="Solve 5x - 7 = 2x + 8"
                onChange={(e) => setQuestion(e.target.value)}
              />
            </label>
            <label className="flex flex-col gap-1.5 text-sm font-medium">
              Your working, one line per row
              <textarea
                data-math
                className="margin-rule min-h-40 rounded-xl border border-grid bg-sheet py-2 pr-3 pl-14 font-hand text-xl leading-[2.1rem]"
                value={working}
                placeholder={"5x - 7 = 2x + 8\n5x - 2x = 8 - 7\n3x = 1"}
                onChange={(e) => setWorking(e.target.value)}
              />
            </label>
            <button
              type="button"
              onClick={() => setScribbling(true)}
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-pen/40 bg-pen-wash px-4 font-semibold text-pen hover:bg-pen-wash/70"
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
              Write it by hand instead
            </button>
            {scribbling && (
              <Scribble
                multiline
                title="Write your question and working"
                onClose={() => setScribbling(false)}
                onUse={(lines) => {
                  // the first line is the question when none is typed yet
                  if (!question.trim() && lines.length > 1) {
                    setQuestion(lines[0]);
                    setWorking(lines.slice(1).join("\n"));
                  } else setWorking(lines.join("\n"));
                  setScribbling(false);
                }}
              />
            )}
            <Button
              disabled={!working.trim()}
              onClick={() =>
                onRead(
                  typedRead(
                    question,
                    working
                      .split("\n")
                      .map((l) => l.trim())
                      .filter(Boolean),
                  ),
                  null,
                )
              }
            >
              Continue
            </Button>
          </section>
        )}
      </div>

      <Features />

      {recent.length > 0 && (
        <section aria-labelledby="recent" className="mt-2">
          <h2 id="recent" className="text-2xl font-bold">
            Pick up where you left off
          </h2>
          <ul className="mt-2 flex flex-col gap-2">
            {recent.slice(0, 4).map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  className="card spot flex min-h-12 w-full items-center justify-between gap-3 !rounded-[20px] px-4 py-2 text-left"
                  onClick={() =>
                    void onResume(r.id).catch((e: Error) => setError(e.message))
                  }
                >
                  <span className="min-w-0">
                    <span className="block truncate font-hand text-lg">
                      {r.question ?? "A page of working"}
                    </span>
                    <span className="block text-xs text-ink-soft">
                      {new Intl.DateTimeFormat(undefined, {
                        day: "numeric",
                        month: "short",
                        hour: "numeric",
                        minute: "2-digit",
                      }).format(new Date(r.updated_at))}
                    </span>
                  </span>
                  <span
                    className={`shrink-0 text-sm font-semibold ${r.status === "tutoring" ? "text-pen" : "text-ink-soft"}`}
                  >
                    {LABEL[r.status]}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex flex-wrap justify-center gap-3">
        <button
          type="button"
          className="min-h-11 rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold text-pen backdrop-blur transition-colors hover:bg-white"
          onClick={onDevices}
        >
          Use on another device
        </button>
        <button
          type="button"
          className="min-h-11 rounded-full border border-white/90 bg-white/70 px-4 text-sm font-semibold text-pen backdrop-blur transition-colors hover:bg-white"
          onClick={onDoubts}
        >
          Share a doubt with friends
        </button>
      </div>

      <section id="examples" aria-labelledby="ex" className="mt-2 scroll-mt-24">
        <h2 id="ex" className="text-2xl font-bold">
          No page handy? Try an example
        </h2>
        <ul className="mt-2 grid gap-3 sm:grid-cols-2">
          {EXAMPLES.map((ex) => (
            <li key={ex.title}>
              <button
                type="button"
                onClick={() => onRead(typedRead(ex.question, ex.lines), null)}
                className="card spot h-full w-full !rounded-[22px] p-4 text-left"
              >
                <span className="block font-semibold">{ex.title}</span>
                <span className="block font-hand text-lg text-ink-soft">
                  {ex.question}
                </span>
                <span className="mt-1 block text-sm text-ink-soft">
                  {ex.hint}
                </span>
              </button>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
