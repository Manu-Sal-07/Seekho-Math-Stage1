import { studentId } from "../student";
export type Health = {
  status: string;
  providers_configured: Record<string, boolean>;
  models: Record<string, string>;
};

export type ReadLine = {
  line_no: number;
  latex: string;
  plain_expr: string;
  bbox: number[]; // [ymin, xmin, ymax, xmax], 0-1000
  confidence: number;
  is_crossed_out: boolean;
  script: string;
  status: "agreed" | "disputed" | "single_reader";
  needs_confirmation: boolean;
  alt_plain_expr: string | null;
};

export type ReadResponse = {
  question_text: string;
  lines: ReadLine[];
  warnings: string[];
  readers: { primary: string; secondary: string | null; notes: string[] };
};

export type MistakeExample = {
  question: string | null;
  wrote: string | null;
  fixed: string | null;
  outcome: "alone" | "hints" | "teacher" | "open";
  outcome_label: string;
  when: string;
};

export type MistakeGroup = {
  id: string;
  name: string;
  belief: string | null;
  rule: string;
  check: string | null;
  tip: string;
  count: number;
  last_seen: string | null;
  examples: MistakeExample[];
  practice: string | null;
};

export type Notebook = {
  sessions: number;
  mistakes: number;
  fixed_alone: number;
  groups: MistakeGroup[];
  checklist: string[];
};

export type Message = {
  role: "student" | "tutor";
  text: string;
  level: number | null;
};

export type SessionView = {
  id: string;
  status: "tutoring" | "resolved" | "needs_teacher";
  break_line: number | null;
  level: number | null;
  messages: Message[];
  twin_problem: string | null;
  lang: string;
};

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep the generic message */
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

const json = (
  body: unknown,
  headers: Record<string, string> = {},
): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json", ...headers },
  body: JSON.stringify(body),
});

const who = () => ({ "X-Student-Id": studentId() });

export const api = {
  health: () => fetch("/api/health").then((r) => handle<Health>(r)),
  read: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return fetch("/api/read", { method: "POST", body: form }).then((r) =>
      handle<ReadResponse>(r),
    );
  },
  startSession: (question: string | null, lines: string[]) =>
    fetch("/api/session", json({ question, lines }, who())).then((r) =>
      handle<SessionView>(r),
    ),
  reply: (id: string, text: string, key: string) =>
    fetch(
      `/api/session/${id}/reply`,
      json({ text }, { "Idempotency-Key": key }),
    ).then((r) => handle<SessionView>(r)),
  mistakes: () =>
    fetch("/api/me/mistakes", { headers: who() }).then((r) =>
      handle<Notebook>(r),
    ),
  forgetMe: () =>
    fetch("/api/me", { method: "DELETE", headers: who() }).then((r) =>
      handle<{ deleted: number }>(r),
    ),
  transcribe: (audio: Blob) => {
    const form = new FormData();
    form.append("file", audio, "speech.webm");
    return fetch("/api/voice/transcribe", { method: "POST", body: form }).then(
      (r) => handle<{ text: string }>(r),
    );
  },
  speak: async (text: string, lang: string) => {
    const res = await fetch("/api/voice/speak", json({ text, lang }));
    if (!res.ok) throw new ApiError("speech unavailable", res.status);
    return res.blob();
  },
};
