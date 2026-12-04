import { useEffect, useState } from "react";

type Field = HTMLInputElement | HTMLTextAreaElement;

/** Keys a phone keyboard hides. Each one is something the checker already understands. */
const KEYS: { label: string; insert: string; name: string }[] = [
  { label: "±", insert: "±", name: "plus or minus" },
  { label: "√", insert: "√(", name: "square root" },
  { label: "x²", insert: "²", name: "squared" },
  { label: "^", insert: "^", name: "power" },
  { label: "÷", insert: "÷", name: "divide" },
  { label: "×", insert: "×", name: "times" },
  { label: "( )", insert: "()", name: "brackets" },
  { label: "−", insert: "−", name: "minus" },
  { label: "=", insert: "=", name: "equals" },
  { label: "π", insert: "π", name: "pi" },
  { label: "°", insert: "°", name: "degrees" },
];

/** Put text at the caret and tell React, which listens for input events, not for value changes. */
function insertAt(el: Field, text: string) {
  const start = el.selectionStart ?? el.value.length;
  const end = el.selectionEnd ?? el.value.length;
  const next = el.value.slice(0, start) + text + el.value.slice(end);
  const proto =
    el instanceof HTMLTextAreaElement
      ? HTMLTextAreaElement.prototype
      : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, "value")?.set?.call(el, next);
  el.dispatchEvent(new Event("input", { bubbles: true }));
  // for "()" and "√(" the caret goes inside the bracket
  const caret = start + (text === "()" ? 1 : text.length);
  el.setSelectionRange(caret, caret);
}

/**
 * One bar for every maths field (any input marked data-math). It sits just above the on-screen
 * keyboard, so a student never has to hunt for ± or √ on a phone.
 */
export function MathBar() {
  const [field, setField] = useState<Field | null>(null);
  const [lift, setLift] = useState(0);

  useEffect(() => {
    const onIn = (e: FocusEvent) => {
      const t = e.target as HTMLElement | null;
      if (t?.matches?.("input[data-math], textarea[data-math]"))
        setField(t as Field);
    };
    const onOut = (e: FocusEvent) => {
      // keep the bar while a key is being pressed (those presses never take focus)
      const to = e.relatedTarget as HTMLElement | null;
      if (!to?.closest?.("[data-mathbar]")) setField(null);
    };
    document.addEventListener("focusin", onIn);
    document.addEventListener("focusout", onOut);
    return () => {
      document.removeEventListener("focusin", onIn);
      document.removeEventListener("focusout", onOut);
    };
  }, []);

  useEffect(() => {
    // lift the bar above the on-screen keyboard where the browser does not resize the page for it
    const vv = window.visualViewport;
    if (!vv) return;
    const fit = () =>
      setLift(Math.max(0, window.innerHeight - vv.height - vv.offsetTop));
    fit();
    vv.addEventListener("resize", fit);
    vv.addEventListener("scroll", fit);
    return () => {
      vv.removeEventListener("resize", fit);
      vv.removeEventListener("scroll", fit);
    };
  }, []);

  if (!field) return null;
  return (
    <div
      data-mathbar
      role="toolbar"
      aria-label="Maths symbols"
      className="glass fixed inset-x-2 z-[90] mx-auto flex max-w-xl items-center gap-1 overflow-x-auto rounded-full p-1.5"
      style={{ bottom: `calc(${lift}px + 0.5rem)` }}
    >
      {KEYS.map((k) => (
        <button
          key={k.label}
          type="button"
          aria-label={k.name}
          title={k.name}
          // pointer down must not steal focus from the field, or the keyboard closes
          onPointerDown={(e) => e.preventDefault()}
          onClick={() => {
            insertAt(field, k.insert);
            field.focus();
          }}
          className="grid h-10 min-w-10 shrink-0 place-items-center rounded-full px-2.5 text-lg font-semibold text-ink hover:bg-white/80 active:bg-white"
        >
          {k.label}
        </button>
      ))}
    </div>
  );
}
