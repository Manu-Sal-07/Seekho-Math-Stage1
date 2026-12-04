import type { ReadResponse } from "./api/client";

/** A ReadResponse built from text the student typed, so typed input goes through the same screens. */
export function typedRead(question: string, lines: string[]): ReadResponse {
  return {
    question_text: question,
    lines: lines.map((l, i) => ({
      line_no: i + 1,
      latex: l,
      plain_expr: l,
      bbox: [],
      confidence: 1,
      is_crossed_out: false,
      script: "latin",
      status: "agreed" as const,
      needs_confirmation: false,
      alt_plain_expr: null,
    })),
    warnings: [],
    readers: { primary: "typed", secondary: null, notes: [] },
  };
}
