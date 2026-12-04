import { useRef, useState } from "react";
import { api, type ReadResponse } from "../api/client";
import { typedRead } from "../typed";
import { Alert } from "./ui";

type Props = {
  question: string; // the practice problem
  onWork: (read: ReadResponse, photo: string | null) => void;
};

/** The student shows their working for a practice problem: a photo, or typed lines. */
export function TwinWork({ question, onWork }: Props) {
  const file = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function pick(f: File | undefined) {
    if (!f) return;
    setBusy(true);
    setError(null);
    try {
      const read = await api.read(f);
      onWork({ ...read, question_text: question }, URL.createObjectURL(f)); // the question is known, not re-read
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (file.current) file.current.value = "";
    }
  }

  return (
    <div className="mt-2.5 flex flex-col gap-2">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={busy}
          onClick={() => file.current?.click()}
          className="inline-flex min-h-11 items-center gap-2 rounded-full bg-pen px-4 text-sm font-semibold text-white shadow-sm hover:bg-pen-dark disabled:opacity-60"
        >
          <svg
            width="18"
            height="18"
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
          {busy ? "Reading your page…" : "Upload my working"}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => onWork(typedRead(question, [""]), null)}
          className="min-h-11 rounded-full border border-ink/15 bg-white/60 px-4 text-sm font-semibold hover:bg-white/80"
        >
          Type it instead
        </button>
      </div>
      <input
        ref={file}
        type="file"
        accept="image/*"
        capture="environment"
        className="sr-only"
        aria-label="Photo of your working"
        onChange={(e) => void pick(e.target.files?.[0])}
      />
      {error && <Alert kind="error">{error}</Alert>}
    </div>
  );
}
