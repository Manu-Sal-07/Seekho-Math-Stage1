import { useEffect, useState } from "react";
import {
  api,
  setPendingDoubt,
  type ReadResponse,
  type SessionView,
} from "./api/client";
import { typedRead } from "./typed";
import { Doubts } from "./components/Doubts";
import { Backdrop } from "./components/Backdrop";
import { adoptStudent } from "./student";
import { Devices } from "./components/Devices";
import { Chat } from "./components/Chat";
import { Confirm } from "./components/Confirm";
import { MathBar } from "./components/MathBar";
import { Revision } from "./components/Revision";
import { Start } from "./components/Start";
import { Logo, Stepper } from "./components/ui";

type Step =
  | { name: "start" }
  | { name: "mistakes" }
  | { name: "doubts" }
  | { name: "confirm"; read: ReadResponse; photo: string | null }
  | {
      name: "chat";
      session: SessionView;
      question: string;
      lines: string[];
      photo: string | null;
      boxes: (number[] | null)[];
    };

export default function App() {
  const [step, setStep] = useState<Step>({ name: "start" });
  const [devices, setDevices] = useState(false);
  const [incoming, setIncoming] = useState<{
    code: string;
    question: string;
    mine: boolean;
  } | null>(null);

  // a link like /?doubt=ABCD2345 opens a question a friend shared
  useEffect(() => {
    const code = new URLSearchParams(location.search).get("doubt");
    if (!code) return;
    history.replaceState(null, "", "/");
    api
      .lookDoubt(code)
      .then((d) => {
        setIncoming(d);
        setStep({ name: "doubts" });
      })
      .catch(() => undefined);
  }, []);

  // a link like /?link=123456 joins this device to the one that made the code
  useEffect(() => {
    const code = new URLSearchParams(location.search).get("link");
    if (!code) return;
    history.replaceState(null, "", "/");
    api
      .redeemCode(code.replace(/\D/g, ""))
      .then((r) => {
        adoptStudent(r.student_id);
        location.reload();
      })
      .catch(() => setDevices(true));
  }, []);

  async function resume(id: string) {
    const s = await api.getSession(id);
    const photo = s.photo_sha
      ? await api.photo(s.photo_sha).catch(() => null)
      : null;
    setStep({
      name: "chat",
      session: s,
      question: s.question ?? "",
      lines: s.lines,
      photo,
      boxes: s.boxes ?? s.lines.map(() => null),
    });
  }

  const toStart = () => {
    setPendingDoubt(null);
    setStep({ name: "start" });
  };
  const current = step.name === "start" ? 0 : step.name === "confirm" ? 1 : 2;

  return (
    <div
      className={`mx-auto flex min-h-dvh w-full flex-col px-4 pb-8 sm:px-6 ${
        step.name === "start" ? "max-w-6xl" : "max-w-2xl"
      }`}
    >
      <Backdrop />
      <MathBar />
      {devices && <Devices onClose={() => setDevices(false)} />}
      <header className="nav no-print mt-3 mb-2 flex items-center justify-between gap-4 rounded-full py-2 pr-3 pl-4">
        <button type="button" onClick={toStart} aria-label="Start over">
          <Logo />
        </button>
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="min-h-11 whitespace-nowrap rounded-full border border-white/90 bg-white/70 px-3.5 text-sm font-semibold transition-colors hover:border-pen hover:bg-white"
            onClick={() => setStep({ name: "mistakes" })}
          >
            My mistakes
          </button>
          {step.name !== "mistakes" && step.name !== "doubts" && (
            <Stepper current={current} />
          )}
        </div>
      </header>

      <main key={step.name} className="step-in flex flex-1 flex-col gap-5">
        {step.name === "start" && (
          <Start
            onRead={(read, photo) => setStep({ name: "confirm", read, photo })}
            onResume={resume}
            onDevices={() => setDevices(true)}
            onDoubts={() => {
              setIncoming(null);
              setStep({ name: "doubts" });
            }}
          />
        )}
        {step.name === "doubts" && (
          <Doubts
            incoming={incoming}
            onBack={toStart}
            onTry={(q) =>
              setStep({
                name: "confirm",
                read: typedRead(q, [""]),
                photo: null,
              })
            }
          />
        )}
        {step.name === "mistakes" && (
          <Revision
            onBack={() => setStep({ name: "start" })}
            onPractice={(read, photo) =>
              setStep({ name: "confirm", read, photo })
            }
          />
        )}
        {step.name === "confirm" && (
          <Confirm
            read={step.read}
            photo={step.photo}
            onBack={() => setStep({ name: "start" })}
            onStarted={(session, question, lines, boxes) =>
              setStep({
                name: "chat",
                session,
                question,
                lines,
                photo: step.photo,
                boxes,
              })
            }
          />
        )}
        {step.name === "chat" && (
          <Chat
            initial={step.session}
            question={step.question}
            lines={step.lines}
            photo={step.photo}
            boxes={step.boxes}
            onRestart={() => setStep({ name: "start" })}
            onMistakes={() => setStep({ name: "mistakes" })}
            onPractice={(read, photo) =>
              setStep({ name: "confirm", read, photo })
            }
          />
        )}
      </main>

      <footer className="no-print pt-8 text-center text-xs text-ink-soft">
        Use your own notebook or made-up working. Photos and voice go to AI
        services.
      </footer>
    </div>
  );
}
