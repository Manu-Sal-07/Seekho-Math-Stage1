import { Fragment } from "react";

type Props = {
  lines: string[];
  breakLine: number | null; // 1-based
  fixedText?: string | null; // the student's corrected line, once they have fixed it
};

function Row({
  no,
  children,
  tone = "plain",
  caption,
  circled = false,
}: {
  no: number | string;
  children: React.ReactNode;
  tone?: "plain" | "break" | "fixed" | "old" | "later";
  caption?: string;
  circled?: boolean;
}) {
  const bg =
    tone === "break"
      ? "bg-mark-wash"
      : tone === "fixed"
        ? "bg-tick-wash"
        : "bg-transparent";
  const fade = tone === "later" || tone === "old" ? "opacity-55" : "";
  return (
    <li className={`relative border-b border-grid ${bg} ${fade}`}>
      <div className="relative grid grid-cols-[48px_1fr] items-center">
        <span
          className={`select-none text-center text-xs font-medium ${tone === "fixed" ? "text-tick" : tone === "break" ? "text-mark" : "text-ink-soft"}`}
        >
          {tone === "fixed" ? "✓" : no}
        </span>
        <span
          className={`min-h-12 py-2 pr-3 pl-3 font-hand text-xl leading-snug break-words ${tone === "old" ? "line-through decoration-mark/60" : ""}`}
        >
          {children}
        </span>
        {circled && (
          <svg
            className="pointer-events-none absolute inset-0 size-full"
            viewBox="0 0 100 40"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            <path
              d="M7 22 C 6 8, 40 4, 70 6 S 98 10, 96 24 S 70 37, 38 35 S 5 34, 7 22 Z"
              fill="none"
              stroke="var(--color-mark)"
              strokeWidth="2"
              strokeLinecap="round"
              vectorEffect="non-scaling-stroke"
              pathLength={1}
              className="pen-draw"
            />
          </svg>
        )}
      </div>
      {caption && (
        <p
          className={`pb-2 pl-15 text-sm ${tone === "break" ? "text-mark" : "text-tick"} font-medium`}
        >
          {caption}
        </p>
      )}
    </li>
  );
}

export function Notebook({ lines, breakLine, fixedText }: Props) {
  const fixed = !!fixedText;
  return (
    <ol
      aria-label="Your working"
      className="margin-rule overflow-hidden rounded-page border border-grid bg-sheet"
    >
      {lines.map((text, i) => {
        const n = i + 1;
        if (breakLine && n === breakLine) {
          return fixed ? (
            <Fragment key={n}>
              <Row no={n} tone="old">
                {text}
              </Row>
              <Row no="✓" tone="fixed" caption="Fixed. Nicely done.">
                {fixedText}
              </Row>
            </Fragment>
          ) : (
            <Row
              key={n}
              no={n}
              tone="break"
              circled
              caption="This is where your working changes."
            >
              {text}
            </Row>
          );
        }
        const later = !!breakLine && !fixed && n > breakLine;
        return (
          <Row key={n} no={n} tone={later ? "later" : "plain"}>
            {text}
          </Row>
        );
      })}
    </ol>
  );
}
