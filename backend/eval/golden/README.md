# Golden set: handwritten Class 10 attempts with known errors

This is our ground truth. Every reader, verifier and tutor change is measured against it.
The photos stay **local** (git-ignored) unless the writer has agreed to publish them.
`labels.json` is committed.

## What to write (mini-set for P1: 10 photos)

Write on an ordinary **ruled notebook page** with a normal pen, the way a student would.
Photograph it with a phone in normal room light. Don't scan, and don't make it neat on purpose.

| # | File name | Chapter | Question (write it at the top) | Planted error (first break) | Error type |
|---|---|---|---|---|---|
| 1 | `01_quad_square_of_sum.jpg` | Quadratic | Solve (x+3)² = 2x + 15 | Line 2 writes (x+3)² as x² + 9 | misconception |
| 2 | `02_linear_sign_transpose.jpg` | Linear eq. | Solve 5x − 7 = 2x + 8 | Moves −7 across as −7 (sign not flipped) | procedural |
| 3 | `03_quad_formula_minus_b.jpg` | Quadratic | Solve 2x² − 7x + 3 = 0 by formula | Uses −b = −7 instead of +7 | procedural |
| 4 | `04_ap_nth_term.jpg` | AP | Find the 20th term of 3, 8, 13, … | Uses aₙ = a + n·d (not (n−1)d) | misconception |
| 5 | `05_arith_slip.jpg` | Linear pair | Solve x + y = 14, x − y = 4 | Correct method, but writes 2x = 18 → x = 8 (arithmetic slip) | slip |
| 6 | `06_trig_value.jpg` | Trigonometry | Evaluate 2 sin 30° + 3 cos 60° | Uses sin 30° = √3/2 | slip / recall |
| 7 | `07_factorise_split.jpg` | Quadratic | Solve x² − 5x + 6 = 0 by splitting | Splits as −2x − 3x but writes (x+2)(x+3) | procedural |
| 8 | `08_messy_crossed_out.jpg` | Any of the above | Same as #2 | Same error, plus a crossed-out line and slanted writing | procedural |
| 9 | `09_hindi_notes.jpg` | Linear eq. | Same as #2 | Same error, with Hindi words ("इसलिए", "दोनों तरफ़") between lines | procedural |
| 10 | `10_correct_solution.jpg` | Quadratic | Solve x² − 5x + 6 = 0 | **No error**: must NOT be flagged | none |

Tips:
- Number nothing. The reader must find the lines itself.
- Keep everything after the error **consistent with the error** (carry it forward like a real student). That lets us test "lines after the break follow correctly".
- #10 is the most important photo: it measures false accusations.
- Later (P5) extend to 25–40 photos: different handwriting (ask 2–3 friends), lighting, a photo at an angle, a blue-ink page, and at least one using a different valid method.

## Labelling

Add an entry to `labels.json` per photo (schema: `labels.schema.json`):
- `lines`: the exact text of each line **as written, including the mistake**, in plain maths (`x^2 + 9 = 2x + 15`).
- `first_break_line`: 1-based index of the first wrong line (or `null` if there is no error).
- `error_type`: `slip | procedural | misconception | prerequisite | none`.
- `misconception_id`: optional, from `app/knowledge/misconceptions.json` (for example `SQ_OF_SUM`).

Writing the line-by-line text yourself is what lets us measure **over-correction**: any reader output that "improves" your wrong line counts as a failure.

## Current set (draft)

`images/` holds 12 tiles cut from one contact sheet (`image.png`, 1408x768, upscaled 2x). The pages look AI-generated, so this is a **synthetic stand-in**, not real student handwriting; replace or extend it with real notebook photos (see the table above).
`labels.json` has **draft** labels for the 6 pages that read unambiguously (01, 02, 04, 05a, 06, 10), written by Claude and marked in `label_source`. They need checking by a person. Pages 03, 05b, 07, 08a, 08b and 09 are unlabelled on purpose: two-column layouts, a crossed-out line, or a Devanagari line whose intended reading is unclear.
