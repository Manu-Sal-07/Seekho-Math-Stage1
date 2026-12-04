// Voice helpers. Prefer the server (Sarvam: good for Hindi/Hinglish, key stays server-side);
// fall back to the browser's own speech features when the server has no key.
import { api } from "./api/client";

const BCP47: Record<string, string> = {
  en: "en-IN",
  hi: "hi-IN",
  hinglish: "hi-IN",
};

let serverVoice: boolean | null = null;
export async function serverVoiceAvailable(): Promise<boolean> {
  if (serverVoice === null) {
    try {
      serverVoice = !!(await api.health()).providers_configured.sarvam;
    } catch {
      serverVoice = false;
    }
  }
  return serverVoice;
}

// ---- reading hints aloud
let current: HTMLAudioElement | null = null;

export function stopSpeaking() {
  current?.pause();
  current = null;
  window.speechSynthesis?.cancel();
}

export async function speak(text: string, lang: string): Promise<void> {
  stopSpeaking();
  if (await serverVoiceAvailable()) {
    try {
      const url = URL.createObjectURL(await api.speak(text, lang));
      const audio = new Audio(url);
      current = audio;
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
      return;
    } catch {
      /* fall through to the browser voice */
    }
  }
  if ("speechSynthesis" in window) {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = BCP47[lang] ?? "en-IN";
    window.speechSynthesis.speak(u);
  }
}

export const canSpeak = () => "speechSynthesis" in window;

// ---- listening
type Recognition = {
  lang: string;
  interimResults: boolean;
  onresult:
    ((e: { results: { 0: { 0: { transcript: string } } } }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};
type RecognitionCtor = new () => Recognition;

function browserRecognition(): RecognitionCtor | null {
  const w = window as unknown as {
    SpeechRecognition?: RecognitionCtor;
    webkitSpeechRecognition?: RecognitionCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export async function canListen(): Promise<boolean> {
  if (await serverVoiceAvailable())
    return !!navigator.mediaDevices?.getUserMedia;
  return browserRecognition() !== null;
}

export type Listener = { stop: () => void };

/** Start listening. `onText` gets the transcript; `onDone` always fires once at the end. */
export async function listen(
  lang: string,
  onText: (t: string) => void,
  onDone: (error?: string) => void,
): Promise<Listener> {
  if (await serverVoiceAvailable()) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop()); // release the microphone
      try {
        const { text } = await api.transcribe(
          new Blob(chunks, { type: rec.mimeType }),
        );
        onText(text);
        onDone();
      } catch (e) {
        onDone((e as Error).message);
      }
    };
    rec.start();
    setTimeout(() => rec.state === "recording" && rec.stop(), 30_000); // hard cap
    return { stop: () => rec.state === "recording" && rec.stop() };
  }
  const Ctor = browserRecognition();
  if (!Ctor) {
    onDone("Voice is not supported in this browser.");
    return { stop: () => {} };
  }
  const r = new Ctor();
  r.lang = BCP47[lang] ?? "en-IN";
  r.interimResults = false;
  r.onresult = (e) => onText(e.results[0][0].transcript);
  r.onerror = () => onDone("I could not hear that. Please try again or type.");
  r.onend = () => onDone();
  r.start();
  return { stop: () => r.stop() };
}
