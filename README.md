# Seekho Maths Tutor

An AI maths tutor for Class 10 students. A student uploads a photo of a question and their handwritten attempt. The tutor **points at the line where their thinking broke** and **guides them to fix it themselves**. It does not print the full solution.

> 🚧 Work in progress. Demo video: _link coming_.

## Progress

| Phase | What | Status |
|---|---|---|
| P0 | Skeleton, FastAPI + React shell, secret scanning, golden-set format | ✅ done |
| P1 | Handwriting reader: image hardening, two independent readers, reconciliation, model fallback chain, bake-off script | ✅ built; final model choice waits for the bake-off on real handwritten photos (see notes) |
| P2 | Step verifier (SymPy sandbox), first-break finder, error typing | ✅ built: finds the exact first break on all 6 labelled golden pages, 0 false accusations |
| P3 | Tutoring policy engine (L1-L5), tutor wording, answer-leak guard, twin problem | |
| P4 | Web UI: upload, confirm overlay, tutor chat | |
| P5 | Misconception library, Hindi/Hinglish, evaluation numbers | |
| P6 | Voice (stretch) | |

**P1 notes.** `POST /api/read` takes a photo and returns each handwritten line with its position, a confidence and a status (`agreed` / `disputed` / `single_reader`). Two different models read the page independently. Disagreements, low-confidence lines and "only one reader available" are all flagged for the student to confirm, because vision models are known to silently *fix* a student's mistake while transcribing it.
Findings from running it live on the Gemini free tier:
- The newest Gemini models return temporary 503 "overloaded" errors at busy times, and some models the API lists (the 2.5 family) return 404. The model router therefore retries once, fails over down a configured chain, and a circuit breaker skips models that keep failing.
- If both readers end up on the same model the result is reported as single-reader, not as agreement.
- A planted mistake (`(x+3)^2 → x^2 + 9`) was copied faithfully, not silently corrected. This was one synthetic page rendered in a handwriting-style font, not real handwriting, so it is a smoke test, not evidence of accuracy.
- A read took about 30 s that evening because of the failovers; speed will be tuned once real photos give us numbers.

**P2 notes.** `POST /api/verify` takes the question and the student's confirmed lines and returns, per line, `ok` / `break` / `unverifiable`, plus the **first** line that does not follow. Student text is never passed to `eval` or `sympify`: a hand-written whitelist parser builds the maths, and the checking runs in a separate worker process that is killed if it overruns. Equations are compared by solution set (a valid step neither loses nor adds a root); linear systems by linear span. Common mistakes (square of a sum, sign not flipped when a term crosses `=`, lost root, AP formula with `n` instead of `n-1`, swapped sin/cos value) are recognised by trying the wrong rewrite and seeing whether the student's line matches it; that label stays server-side. When unsure, such as an unreadable line, an unsupported step or a word problem, it says "cannot check" and never blames the student. Offline score: `uv run python -m eval.verify_golden`.


## How it works (short)

1. **Read**: a vision model transcribes each handwritten line *exactly as written* (mistakes included). A second, independent model reads it too, and disagreements are caught.
2. **Confirm**: the student checks the transcription laid over their own photo ("Is this what you wrote?").
3. **Verify**: [SymPy](https://www.sympy.org/) checks every step against the previous one, following the student's own method, to find the **first** broken line.
4. **Tutor**: a policy engine picks the smallest useful hint (point → focus → numeric check → analogy → reveal only that step), escalating only when the student is still stuck.
5. **Twin check**: a similar problem confirms the student understood instead of copying.

A fuller "approach" note will be added here before submission.

## Setup

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 20+.

Clone the repo, then copy `.env.example` to `.env` and add your own keys. `.env` is git-ignored.

```bash
cp .env.example .env
```

Backend (http://127.0.0.1:8000):

```bash
cd backend
uv sync --all-extras
uv run uvicorn app.main:app --reload --port 8000
```

Frontend (http://localhost:5173; `/api` is proxied to the backend):

```bash
cd web
npm install
npm run dev
```

Tests:

```bash
cd backend && uv run pytest -q
```

Optional: install the secret-scanning pre-commit hook.

```bash
uv tool install pre-commit && pre-commit install
```

## Models and free tier

No paid API is required. Gemini's free tier is the backbone; any other free or open-source model can be added through an OpenAI-compatible endpoint (Groq, OpenRouter `:free` models, NVIDIA NIM, or local Ollama) by setting `OPENAI_COMPAT_BASE_URL` in `.env`. Model IDs live in `backend/config.yaml`, never in code.
Free tiers may use submitted prompts for training: **use only your own or synthetic photos, never real students' work.**

Compare models on your own photos (see `backend/eval/golden/README.md`):

```bash
cd backend && uv run python -m eval.bakeoff
```

## Security notes

- API keys are read on the server from `.env` and never sent to the browser.
- A pre-commit hook (`scripts/check_secrets.py`) and gitleaks in CI block committed keys.

## Credits

Open-source libraries used: FastAPI, Pydantic, SQLAlchemy, SymPy, Pillow, React, Vite, Tailwind CSS. The full list, with model providers, will be added before submission.
