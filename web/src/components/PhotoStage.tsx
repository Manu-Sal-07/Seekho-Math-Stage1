import { canSpeak, speak } from "../voice";

type Box = number[] | null; // [ymin, xmin, ymax, xmax], 0-1000, null when the reader gave none

type Props = {
  photo: string;
  boxes: Box[]; // one per line the student confirmed, in order
  breakLine: number | null; // 1-based
  fixed: boolean;
  hint: string | null; // the tutor's latest words, pinned beside the line
  lang: string;
  onWrongLine: () => void;
};

const ok = (b: Box): b is number[] =>
  !!b && b.length === 4 && b[2] > b[0] && b[3] > b[1];

/**
 * The student's own photo is the stage. Earlier lines get a green tick, the first broken line
 * is circled in red pen and the tutor's hint is pinned just under it.
 * Boxes from the reader can be half a row off, so the highlight is a generous band, not a tight frame.
 */
export function PhotoStage({
  photo,
  boxes,
  breakLine,
  fixed,
  hint,
  lang,
  onWrongLine,
}: Props) {
  const target = breakLine ? boxes[breakLine - 1] : null;
  const lastGood = breakLine ? breakLine - 1 : boxes.length;
  // Pin the bubble below the line, or above it when the line is near the bottom of the page.
  const below = !ok(target) || target[2] < 700;

  return (
    <figure className="relative rounded-page border border-grid bg-sheet shadow-sm">
      <img
        src={photo}
        alt="Your notebook page, marked up"
        className="block w-full rounded-page"
      />

      {boxes.slice(0, lastGood).map(
        (b, i) =>
          ok(b) && (
            <span
              key={i}
              aria-hidden="true"
              className="pointer-events-none absolute grid size-5 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-tick text-[11px] font-bold text-white shadow"
              style={{
                top: `${(b[0] + b[2]) / 20}%`,
                left: `${Math.max(b[1] / 10 - 2.5, 2)}%`,
              }}
            >
              ✓
            </span>
          ),
      )}

      {ok(target) && (
        <>
          <div
            aria-hidden="true"
            className={`pointer-events-none absolute rounded-md ${fixed ? "bg-tick/15" : "bg-mark/12"}`}
            style={{
              top: `${Math.max(target[0] / 10 - 0.6, 0)}%`,
              left: `${Math.max(target[1] / 10 - 1.5, 0)}%`,
              width: `${Math.min((target[3] - target[1]) / 10 + 3, 100)}%`,
              height: `${(target[2] - target[0]) / 10 + 1.2}%`,
            }}
          >
            <svg
              className="absolute -inset-x-2 -inset-y-1.5 size-[calc(100%+1rem)]"
              style={{
                width: "calc(100% + 1rem)",
                height: "calc(100% + 0.75rem)",
              }}
              viewBox="0 0 100 40"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              <path
                d="M5 22 C 4 6, 40 3, 70 5 S 99 10, 97 25 S 70 38, 38 36 S 3 35, 5 22 Z"
                fill="none"
                stroke={fixed ? "var(--color-tick)" : "var(--color-mark)"}
                strokeWidth="2.5"
                strokeLinecap="round"
                vectorEffect="non-scaling-stroke"
                pathLength={1}
                className="pen-draw"
              />
            </svg>
          </div>

          {(hint || fixed) && (
            <div
              role="status"
              className="absolute right-[3%] left-[3%] z-10 max-w-md"
              style={
                below
                  ? { top: `${target[2] / 10 + 1.5}%` }
                  : { bottom: `${100 - target[0] / 10 + 1.5}%` }
              }
            >
              <div
                className={`relative rounded-2xl border bg-sheet px-4 py-3 text-[15px] leading-snug shadow-lg ${
                  fixed ? "border-tick" : "border-mark"
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`absolute size-3 rotate-45 border bg-sheet ${
                    below
                      ? "-top-1.5 border-r-0 border-b-0"
                      : "-bottom-1.5 border-t-0 border-l-0"
                  } ${fixed ? "border-tick" : "border-mark"}`}
                  style={{
                    left: `${Math.min(Math.max((target[1] + target[3]) / 20, 6), 90)}%`,
                  }}
                />
                <p className={fixed ? "font-semibold text-tick" : ""}>
                  {fixed ? "Fixed. Nicely done." : hint}
                </p>
                <div className="mt-1.5 flex items-center gap-3 text-sm">
                  {!fixed && hint && canSpeak() && (
                    <button
                      type="button"
                      className="font-medium text-pen"
                      onClick={() => void speak(hint, lang)}
                    >
                      Read aloud
                    </button>
                  )}
                  {!fixed && (
                    <button
                      type="button"
                      className="text-ink-soft underline underline-offset-2"
                      onClick={onWrongLine}
                    >
                      Not this line?
                    </button>
                  )}
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </figure>
  );
}

export const hasBox = (boxes: Box[], breakLine: number | null) =>
  breakLine ? ok(boxes[breakLine - 1] ?? null) : false;
