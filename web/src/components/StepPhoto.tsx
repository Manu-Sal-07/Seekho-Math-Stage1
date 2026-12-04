import { useEffect, useState } from "react";
import { api } from "../api/client";
import { Alert } from "./ui";

type Props = {
  file: File;
  guess: number | null; // 1-based line the tutor is waiting for, if the page has that many lines
  onUse: (line: string) => void;
  onClose: () => void;
};

/** A photo of the corrected step: show what was read, let the student pick and fix the line. */
export function StepPhoto({ file, guess, onUse, onClose }: Props) {
  const [lines, setLines] = useState<string[] | null>(null);
  const [pick, setPick] = useState(0);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [url] = useState(() => URL.createObjectURL(file));

  useEffect(() => {
    let live = true;
    api
      .read(file)
      .then((r) => {
        if (!live) return;
        let got = r.lines
          .filter((l) => !l.is_crossed_out)
          .map((l) => l.plain_expr);
        if (!got.length && r.question_text) got = [r.question_text];
        if (!got.length)
          throw new Error(
            "I could not read a line in that photo. Try a closer, brighter one.",
          );
        // a page of full working: the tutor is waiting for the line that was wrong, else the last one
        const i =
          guess && guess <= got.length && got.length > 1
            ? guess - 1
            : got.length - 1;
        setLines(got);
        setPick(i);
        setText(got[i]);
      })
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
      URL.revokeObjectURL(url);
    };
  }, [file, guess, url]);

  return (
    <div
      className="fixed inset-0 z-[80] grid place-items-end bg-black/45 p-2 sm:place-items-center"
      role="dialog"
      aria-modal="true"
      aria-label="Your corrected step"
    >
      <div className="glass flex max-h-[92dvh] w-full max-w-xl flex-col gap-3 overflow-y-auto rounded-[28px] p-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold">Your corrected step</h2>
          <button
            type="button"
            aria-label="Close"
            className="grid size-9 place-items-center rounded-full text-xl hover:bg-white/60"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <img
          src={url}
          alt="Your photo"
          className="max-h-40 w-full rounded-2xl object-contain"
        />
        {error && <Alert kind="error">{error}</Alert>}
        {!lines && !error && (
          <p role="status" className="text-sm text-ink-soft">
            Reading your photo…
          </p>
        )}
        {lines && (
          <>
            {lines.length > 1 && (
              <fieldset className="flex flex-col gap-1">
                <legend className="text-sm font-medium">
                  Which line is the fixed step?
                </legend>
                {lines.map((l, i) => (
                  <label
                    key={i}
                    className={`flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border px-3 font-hand text-xl ${i === pick ? "border-pen bg-pen-wash/70" : "border-white/70 bg-white/50"}`}
                  >
                    <input
                      type="radio"
                      name="fixed-line"
                      className="accent-pen"
                      checked={i === pick}
                      onChange={() => {
                        setPick(i);
                        setText(l);
                      }}
                    />
                    <span className="text-xs text-ink-soft">{i + 1}</span>
                    {l}
                  </label>
                ))}
              </fieldset>
            )}
            <label className="flex flex-col gap-1 text-sm font-medium">
              This is what I read. Fix anything that is wrong.
              <input
                data-math
                value={text}
                maxLength={300}
                onChange={(e) => setText(e.target.value)}
                className="min-h-11 rounded-xl border border-grid bg-white/80 px-3 font-hand text-xl"
              />
            </label>
            <button
              type="button"
              disabled={!text.trim()}
              className="min-h-11 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark disabled:opacity-40"
              onClick={() => onUse(text.trim())}
            >
              Use this step
            </button>
          </>
        )}
      </div>
    </div>
  );
}
