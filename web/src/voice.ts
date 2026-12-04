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
// One voice at a time. `ticket` makes a slow request that was superseded (or stopped) drop its audio,
// and pressing the same button again while it is playing stops it instead of stacking a second voice.
let current: HTMLAudioElement | null = null;
let ticket = 0;
let playing: string | null = null;
const listeners = new Set<() => void>();
const notify = () => listeners.forEach((f) => f());

export const speakingText = () => playing;
export function onSpeakingChange(f: () => void) {
  listeners.add(f);
  return () => void listeners.delete(f);
}

/** Resolves when nothing is being spoken any more (finished, stopped or failed). */
export function speechEnded(): Promise<void> {
  return new Promise((resolve) => {
    if (playing === null) return resolve();
    const off = onSpeakingChange(() => {
      if (playing === null) {
        off();
        resolve();
      }
    });
  });
}

export function stopSpeaking() {
  ticket++;
  current?.pause();
  current = null;
  window.speechSynthesis?.cancel();
  playing = null;
  notify();
}

export async function speak(text: string, lang: string): Promise<void> {
  if (playing === text) {
    stopSpeaking(); // second press on the same message = stop
    return;
  }
  stopSpeaking();
  const mine = ++ticket;
  playing = text;
  notify();
  const done = () => {
    if (ticket === mine) {
      playing = null;
      notify();
    }
  };
  if (await serverVoiceAvailable()) {
    try {
      const blob = await api.speak(text, lang);
      if (ticket !== mine) return; // stopped or replaced while the audio was being made
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      current = audio;
      audio.onended = () => {
        URL.revokeObjectURL(url);
        done();
      };
      await audio.play();
      return;
    } catch {
      if (ticket !== mine) return;
      /* fall through to the browser voice */
    }
  }
  if ("speechSynthesis" in window) {
    const u = new SpeechSynthesisUtterance(text);
    u.lang = BCP47[lang] ?? "en-IN";
    u.onend = done;
    u.onerror = done;
    window.speechSynthesis.speak(u);
  } else {
    done();
  }
}

export const canSpeak = () => "speechSynthesis" in window;

// ---- listening
type Recognition = {
  lang: string;
  interimResults: boolean;
  onresult:
    ((e: { results: { 0: { 0: { transcript: string } } } }) => void) | null;
  onerror: ((e?: { error?: string }) => void) | null;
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

/** onDone's error when nobody said anything. */
export const SILENCE = "__silence__";

/**
 * Watch the microphone and call `onEnd` once the student has spoken and then gone quiet. The
 * threshold follows the room: it is set from the first moments of background noise.
 */
function watchSilence(
  stream: MediaStream,
  onEnd: () => void,
  onHeard: () => void,
): () => void {
  const Ctx =
    window.AudioContext ??
    (window as unknown as { webkitAudioContext: typeof AudioContext })
      .webkitAudioContext;
  const ctx = new Ctx();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 1024;
  ctx.createMediaStreamSource(stream).connect(analyser);
  const buf = new Uint8Array(analyser.fftSize);
  const started = performance.now();
  let floor = 1;
  let lastLoud = 0;
  let heard = false;
  const timer = setInterval(() => {
    analyser.getByteTimeDomainData(buf);
    let sum = 0;
    for (const v of buf) sum += ((v - 128) / 128) ** 2;
    const rms = Math.sqrt(sum / buf.length);
    const now = performance.now();
    if (now - started < 400) floor = Math.min(floor, rms);
    const loud = rms > Math.max(0.02, floor * 3);
    if (loud) {
      lastLoud = now;
      if (!heard) {
        heard = true;
        onHeard();
      }
    }
    const quietFor = now - (lastLoud || started);
    if (
      (heard && quietFor > 1300) ||
      (!heard && now - started > 8000) ||
      now - started > 25_000
    )
      onEnd();
  }, 80);
  return () => {
    clearInterval(timer);
    void ctx.close();
  };
}

/** Start listening. `onText` gets the transcript; `onDone` always fires once at the end. */
export async function listen(
  lang: string,
  onText: (t: string) => void,
  onDone: (error?: string) => void,
  opts: { auto?: boolean } = {},
): Promise<Listener> {
  if (await serverVoiceAvailable()) {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    let heard = false;
    let stopWatching = () => {};
    rec.onstop = async () => {
      stopWatching();
      stream.getTracks().forEach((t) => t.stop()); // release the microphone
      if (opts.auto && !heard) {
        onDone(SILENCE); // nobody spoke: do not pay to transcribe quiet
        return;
      }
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
    if (opts.auto)
      stopWatching = watchSilence(
        stream,
        () => rec.state === "recording" && rec.stop(),
        () => (heard = true),
      );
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
  r.onerror = (e) => {
    const code = e?.error;
    onDone(
      opts.auto && code === "no-speech"
        ? SILENCE
        : "I could not hear that. Please try again or type.",
    );
  };
  r.onend = () => onDone();
  r.start();
  return { stop: () => r.stop() };
}
