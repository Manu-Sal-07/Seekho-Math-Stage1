import { useEffect, useState } from "react";

type Props = {
  photo: string;
  steps: string[]; // status lines, shown one after another while the work runs
  className?: string;
};

/** The student's own photo with a light beam sweeping over it, so waiting feels like work being done. */
export function Scan({ photo, steps, className = "" }: Props) {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(
      () => setI((n) => Math.min(n + 1, steps.length - 1)),
      2200,
    );
    return () => clearInterval(t);
  }, [steps.length]);

  return (
    <div
      className={`flex flex-col items-center gap-4 ${className}`}
      role="status"
      aria-live="polite"
    >
      <div className="scan-frame relative overflow-hidden rounded-[22px] shadow-[0_18px_60px_rgba(0,0,0,0.35)] ring-1 ring-white/40">
        <img
          src={photo}
          alt="Your page, being read"
          className="block max-h-[52dvh] w-auto max-w-full"
          onLoad={(e) =>
            e.currentTarget.parentElement?.style.setProperty(
              "--scan-h",
              `${e.currentTarget.clientHeight}px`,
            )
          }
        />
        <div className="scan-wash" aria-hidden="true" />
        <div className="scan-beam" aria-hidden="true" />
        {[
          "top-2 left-2 border-t-2 border-l-2",
          "top-2 right-2 border-t-2 border-r-2",
          "bottom-2 left-2 border-b-2 border-l-2",
          "bottom-2 right-2 border-b-2 border-r-2",
        ].map((c) => (
          <span
            key={c}
            aria-hidden="true"
            className={`absolute size-5 rounded-sm border-white/90 ${c}`}
          />
        ))}
      </div>
      <div className="flex flex-col items-center gap-2">
        <p className="text-base font-semibold">{steps[i]}</p>
        <div className="flex gap-1.5" aria-hidden="true">
          {steps.map((_, n) => (
            <span
              key={n}
              className={`h-1.5 rounded-full transition-all duration-500 ${n <= i ? "w-6 bg-pen" : "w-1.5 bg-ink/20"}`}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
