import { useEffect, useState } from "react";
import { api, type ReadResponse, type SessionView } from "./api/client";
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

  const current = step.name === "start" ? 0 : step.name === "confirm" ? 1 : 2;

  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-2xl flex-col px-4 pb-8 sm:px-6">
      <MathBar />
      {devices && <Devices onClose={() => setDevices(false)} />}
      <header className="no-print flex items-center justify-between gap-4 py-4">
        <button
          type="button"
          onClick={() => setStep({ name: "start" })}
          aria-label="Start over"
        >
          <Logo />
        </button>
        <div className="flex items-center gap-3">
          <button
            type="button"
            className="min-h-11 whitespace-nowrap rounded-full border border-grid bg-sheet px-3.5 text-sm font-semibold hover:border-pen"
            onClick={() => setStep({ name: "mistakes" })}
          >
            My mistakes
          </button>
          {step.name !== "mistakes" && <Stepper current={current} />}
        </div>
      </header>

      <main className="flex flex-1 flex-col gap-5">
        {step.name === "start" && (
          <Start
            onRead={(read, photo) => setStep({ name: "confirm", read, photo })}
            onResume={resume}
            onDevices={() => setDevices(true)}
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
