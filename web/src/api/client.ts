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
  image_sha256?: string;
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

export type RecentSession = {
  id: string;
  question: string | null;
  status: "tutoring" | "resolved" | "needs_teacher";
  has_slip: boolean;
  photo: boolean;
  updated_at: string;
};

export type TopicStat = {
  topic: string;
  tries: number;
  clean: number;
  slips: number;
  status: "new" | "strong" | "building" | "practise";
  advice: string;
};

export type DoubtAttempt = { who: string; outcome: string; label: string };
export type Doubt = {
  code: string;
  question: string;
  expired: boolean;
  expires_at: string;
  friends: number;
  attempts: DoubtAttempt[];
};

let pendingDoubt: string | null = null;
/** The next page that is checked counts as an attempt at this friend's doubt. */
export const setPendingDoubt = (code: string | null) => {
  pendingDoubt = code;
};

export type Notebook = {
  topics: TopicStat[];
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
  question: string | null;
  lines: string[];
  boxes: (number[] | null)[] | null;
  photo_sha: string | null;
  updated_at: string | null;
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
  startSession: (
    question: string | null,
    lines: string[],
    photoSha?: string | null,
    boxes?: (number[] | null)[] | null,
  ) =>
    fetch(
      "/api/session",
      json(
        {
          question,
          lines,
          photo_sha: photoSha ?? null,
          boxes: boxes ?? null,
          doubt_code: pendingDoubt,
        },
        who(),
      ),
    ).then((r) => {
      pendingDoubt = null;
      return handle<SessionView>(r);
    }),
  shareDoubt: (question: string) =>
    fetch("/api/doubts", json({ question }, who())).then((r) =>
      handle<{ code: string; question: string }>(r),
    ),
  myDoubts: () =>
    fetch("/api/doubts/mine", { headers: who() }).then((r) =>
      handle<Doubt[]>(r),
    ),
  lookDoubt: (code: string) =>
    fetch(`/api/doubts/${encodeURIComponent(code)}`, { headers: who() }).then(
      (r) => handle<{ code: string; question: string; mine: boolean }>(r),
    ),
  deleteDoubt: (code: string) =>
    fetch(`/api/doubts/${encodeURIComponent(code)}`, {
      method: "DELETE",
      headers: who(),
    }).then((r) => handle<{ deleted: boolean }>(r)),
  getSession: (id: string) =>
    fetch(`/api/session/${id}`, { headers: who() }).then((r) =>
      handle<SessionView>(r),
    ),
  mySessions: () =>
    fetch("/api/me/sessions", { headers: who() }).then((r) =>
      handle<RecentSession[]>(r),
    ),
  photo: async (sha: string) => {
    const res = await fetch(`/api/me/photo/${sha}`, { headers: who() });
    if (!res.ok) throw new Error("The photo is not available.");
    return URL.createObjectURL(await res.blob());
  },
  makeCode: () =>
    fetch("/api/me/link", { method: "POST", headers: who() }).then((r) =>
      handle<{ code: string; expires_in: number }>(r),
    ),
  redeemCode: (code: string) =>
    fetch("/api/me/link/redeem", json({ code }, who())).then((r) =>
      handle<{ student_id: string }>(r),
    ),
  reply: (id: string, text: string, key: string) =>
    fetch(
      `/api/session/${id}/reply`,
      json({ text }, { "Idempotency-Key": key, ...who() }),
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
