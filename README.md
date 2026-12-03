# Seekho Maths Tutor

An AI maths tutor for Class 10 students. A student uploads a photo of a question and their handwritten attempt. The tutor **points at the line where their thinking broke** and **guides them to fix it themselves**. It does not print the full solution.

> 🚧 Work in progress. Demo video: _link coming_.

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

## Security notes

- API keys are read on the server from `.env` and never sent to the browser.
- A pre-commit hook (`scripts/check_secrets.py`) and gitleaks in CI block committed keys.

## Credits

Open-source libraries used: FastAPI, Pydantic, SQLAlchemy, SymPy, Pillow, React, Vite, Tailwind CSS. The full list, with model providers, will be added before submission.
