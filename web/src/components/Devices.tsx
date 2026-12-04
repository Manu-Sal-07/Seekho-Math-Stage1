import { useEffect, useState } from "react";
import { api } from "../api/client";
import { adoptStudent } from "../student";
import { Alert } from "./ui";

type Props = { onClose: () => void };

/** Join two devices to one student with a short code: start on a phone, carry on on a laptop. */
export function Devices({ onClose }: Props) {
  const [code, setCode] = useState<string | null>(null);
  const [left, setLeft] = useState(0);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!code) return;
    const t = setInterval(() => setLeft((n) => Math.max(0, n - 1)), 1000);
    return () => clearInterval(t);
  }, [code]);

  async function make() {
    setBusy(true);
    setError(null);
    try {
      const r = await api.makeCode();
      setCode(r.code);
      setLeft(r.expires_in);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function join(value: string) {
    setBusy(true);
    setError(null);
    try {
      const r = await api.redeemCode(value.replace(/\D/g, ""));
      adoptStudent(r.student_id);
      window.location.replace("/"); // start fresh as the joined student
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");

  return (
    <div
      className="fixed inset-0 z-[80] grid place-items-end bg-black/45 p-2 sm:place-items-center"
      role="dialog"
      aria-modal="true"
      aria-label="Use on another device"
    >
      <div className="glass flex max-h-[92dvh] w-full max-w-md flex-col gap-4 overflow-y-auto rounded-[28px] p-5">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-bold">Use on another device</h2>
          <button
            type="button"
            aria-label="Close"
            className="grid size-9 place-items-center rounded-full text-xl hover:bg-white/60"
            onClick={onClose}
          >
            ×
          </button>
        </div>
        <p className="text-sm text-ink-soft">
          Start on your phone, carry on on your laptop, write a step on a
          tablet. Every device you join shows the same pages and the same chat.
        </p>
        {error && <Alert kind="error">{error}</Alert>}

        <section className="flex flex-col gap-2" aria-label="Show a code">
          <h3 className="font-semibold">This device has my pages</h3>
          {!code || left === 0 ? (
            <button
              type="button"
              disabled={busy}
              className="min-h-11 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark disabled:opacity-50"
              onClick={() => void make()}
            >
              {code ? "Make a new code" : "Show a code"}
            </button>
          ) : (
            <>
              <p
                className="gradient-text rounded-2xl bg-white/70 py-4 text-center font-mono text-5xl font-bold tracking-[0.25em]"
                aria-label={`Your code is ${code.split("").join(" ")}`}
              >
                {code.slice(0, 3)} {code.slice(3)}
              </p>
              <p className="text-center text-sm text-ink-soft">
                Works once, for {mm}:{ss} more. On the other device, tap “Use on
                another device” and enter it.
              </p>
              <button
                type="button"
                className="min-h-11 rounded-full border border-ink/15 bg-white/60 px-4 text-sm font-semibold"
                onClick={() => {
                  void navigator.clipboard
                    ?.writeText(`${location.origin}/?link=${code}`)
                    .then(() => setCopied(true));
                }}
              >
                {copied ? "Link copied" : "Copy a link instead"}
              </button>
            </>
          )}
        </section>

        <section
          className="flex flex-col gap-2 border-t border-ink/10 pt-4"
          aria-label="Enter a code"
        >
          <h3 className="font-semibold">I have a code from another device</h3>
          <input
            inputMode="numeric"
            autoComplete="one-time-code"
            aria-label="Code from the other device"
            maxLength={7}
            value={typed}
            placeholder="123 456"
            onChange={(e) => setTyped(e.target.value)}
            className="min-h-12 rounded-xl border border-grid bg-white/80 px-3 text-center font-mono text-2xl tracking-widest"
          />
          <button
            type="button"
            disabled={busy || typed.replace(/\D/g, "").length !== 6}
            className="min-h-11 rounded-full bg-pen px-4 font-semibold text-white hover:bg-pen-dark disabled:opacity-40"
            onClick={() => void join(typed)}
          >
            Join
          </button>
          <p className="text-xs text-ink-soft">
            Pages you checked on this device move across. Nothing is deleted.
          </p>
        </section>
      </div>
    </div>
  );
}
