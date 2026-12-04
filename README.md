<div align="center">

# 🧮 Seekho Maths Tutor

### The AI tutor that finds *where* your maths broke, and never hands you the answer.

![tests](https://img.shields.io/badge/tests-214%20passing-16a34a) ![python](https://img.shields.io/badge/python-3.12-3776ab) ![react](https://img.shields.io/badge/React-19-61dafb) ![models](https://img.shields.io/badge/models-free%20tier%20only-7c3aed) ![keys](https://img.shields.io/badge/keys%20in%20repo-none-16a34a)

**[▶ Watch the demo video](https://drive.google.com/file/d/18CGjHOQg_2QCogTp_xSgETXRtlOpOOno/view?usp=sharing)** &nbsp;·&nbsp; [Run it in 2 minutes](#-run-it) &nbsp;·&nbsp; [Demo transcripts](docs/DEMO_TRANSCRIPTS.md) &nbsp;·&nbsp; [Design decisions](docs/DECISIONS.md)

</div>

---

## 💡 The problem, and our answer

| Most AI tutors | Seekho Maths |
|---|---|
| Solve it for the student, or only check the final answer | Works on the **working**, line by line |
| A language model *guesses* whether a step is right | **SymPy (code)** proves whether each step follows from the last |
| Give hints however the model feels | A **policy written in code** picks one of 5 hint levels |
| Can say "great job!" about a wrong idea | Every message passes a **rule check** before the student sees it |
| Student copies the answer | Student **fixes their own line**, then gets a fresh problem to prove it |

---

## 🎬 How it flows

<p align="center"><img src="docs/flow.svg" alt="Animated system diagram: student device, backend services run by code, and the five-level hint ladder, with a dot following one page from photo to fixed line" width="100%"></p>

> 🟢 **Code** decides what is right &nbsp; 🟣 **AI** only reads handwriting and rewords hints &nbsp; 🔵 **Student** confirms and fixes their own line.
> The orange dots are one student's page moving through. The ladder at the bottom lights up as help escalates.

---

## 🧑‍🎓 One student, 60 seconds

```text
📸 Student photographs the page:   5x - 7 = 2x + 8
                                   5x - 2x = 8 - 7      ← the slip
                                   3x = 1
                                   x = 1/3

🔍 Code finds it:                  line 2 does not follow from line 1

🤖 Tutor (L1):  Could you double-check how you got line 2 from line 1?
🧑 Student:     i moved the 7 wrongly maybe
🤖 Tutor (L2):  Which operation did you use, and what did you do to each side?
🧑 Student:     5x - 2x = 8 + 7

✅ Code re-checks the new line → fixed → confetti → a fresh practice problem with the same trap
```

---

## ✨ What it does

| | Feature | In one line |
|:-:|---|---|
| 📸 | **Photo in** | Reads handwriting, shows what it read on your own photo, you confirm before anything is checked |
| 🔬 | **Exact-line checking** | SymPy compares every line with the one before it and finds the *first* break. Unsure? It says so and never blames you |
| 🪜 | **5-level hints** | Point at the line → name the operation → try small numbers → a guiding question → show that one step |
| 🛡️ | **Safe wording** | The model only rewords. No invented numbers, no praise for unchecked ideas, no pet names, same language as the question |
| 🔁 | **Twin problem** | After you fix it, a new problem with the same trap, generated and solved by code |
| 🗣️ | **Talk mode** | Speak your thinking, it listens, answers aloud and listens again. English, Hindi or Hinglish |
| ⌨️ | **Easy maths input** | Symbol bar (± √ x² …), write by hand with a finger or stylus, or photograph the corrected step |
| 📒 | **My mistakes** | Every slip saved with the rule and a practice problem, plus topic-by-topic strength. Printable revision sheet |
| 👫 | **Doubts with friends** | Share just a question; see only *how* a friend did, never their working |
| 📱 | **Any device** | Start on a phone camera, continue on a laptop, write a step on a tablet. One 6-digit code joins them |

<details>
<summary><b>🔎 Read more on each stage</b> (click to open)</summary>

<br>

**1. Read.** A vision model transcribes each handwritten line *exactly as written, mistakes included*. A second, independent model reads it too and disagreements are flagged. (Vision models like to silently "fix" the student's error while reading, which would hide the very thing we need to find.)

**2. Confirm.** The student sees the transcription laid over their own photo and corrects anything misread. While the page is read and checked, a scanning beam and plain status lines show it is working.

**3. Verify.** SymPy checks each line against the one before it, following the student's own method. It is code, so it cannot hallucinate a mistake.

**4. Tutor, on the student's own photo.** The page fills the screen. Earlier lines get a green tick, the first broken line is circled in red pen, and the chat sits in a frosted-glass panel right under it. The panel can be dragged and resized so it never hides the steps. A policy in code picks the smallest useful hint and escalates only if the student is still stuck. A message that breaks the response contract is retried once with the reason, then replaced by a template. After the step is shown, a student who is still trying is not handed to a teacher early: only three replies in a row with nothing new, or eight replies, end it.

**5. Voice.** A 🎤 button fills the reply box (the student reviews it first). Hints can be read aloud. **Talk** starts a hands-free conversation and stops after two silences. Spoken maths such as "five x minus two x equals eight plus seven" becomes a line the checker can read. Server speech uses Sarvam when a key is set; otherwise the browser's own speech is used.

**6. Twin problem.** Generated by code and solved by SymPy, so it is never unsolvable. If a student's whole working was correct, the tutor says so plainly and offers an optional practice problem.

**7. My mistakes.** Saved against a random id made in the student's browser: no name, no account, deletable in one tap. Each kind of slip comes with the rule, a quick check, the student's own line next to the corrected one, and a "before the exam" checklist. The maths comes from the knowledge base and the verifier, not a model. Topic strength appears only after three checked pages in a topic, and pages the checker could not read never count.

**8. Doubts with friends.** A shared question is a link or code that lasts 7 days and can be deleted. A friend tries it with the normal tutor. The owner sees "Friend 1 fixed it on their own / got there with hints / got stuck".

**9. Several devices.** A one-time 10-minute code joins devices to the same student. The page and its red circle open on the new device, open devices follow the same chat within a few seconds, and pages already checked on the joining device move across.

**10. Language.** The tutor answers in the language of the question (English, Hindi or Hinglish) from the first message to the last.

**Two students, two paths** ([full text](docs/DEMO_TRANSCRIPTS.md)): a quick student fixes it after the first hint. A confused one says "I don't know", switches to Hinglish, asks for the answer (declined), climbs the levels, sees only the corrected step at level 5, then fixes it herself.

</details>

---

## 🪜 The hint ladder

| Level | The tutor… | Why |
|:-:|---|---|
| **L1** | points at the line | most slips are noticed once you look again |
| **L2** | names the operation | "what did you do to both sides?" |
| **L3** | asks for a small-number check | try the idea on easy numbers |
| **L4** | asks a guiding question | targets the exact misconception |
| **L5** | shows that **one** step | and still never the final answer |

Help goes up one level only when the student is still stuck, never on a bare "hint" click.

---

## 🚀 Run it

> Needs Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 20+. **No paid API.** Typed-lines mode needs no key at all.

```bash
# 1. backend
cp .env.example .env              # optional: add your own free Gemini key for photo reading
cd backend
uv sync --all-extras
uv run uvicorn app.main:app --port 8000
```

```bash
# 2. web (second terminal)
cd web
npm install
npm run dev                       # http://localhost:5173  (/api is proxied to :8000)
```

Open the page, choose **Type it in** (or an example) and enter a question and your lines. With a `GEMINI_API_KEY` in `.env`, choose **Photo of my page** and upload a photo instead.

<details>
<summary><b>🧪 Tests and checks</b></summary>

```bash
cd backend
uv run pytest -q                                   # 214 tests, all offline
uv run python -m eval.verify_golden                # verifier vs. labelled pages
uv run python -m eval.synthetic --n 150 --seed 11  # 1,950 generated attempts
uv run python eval/tutor_eval.py                   # replays 5 conversations on a running API, scores every tutor message
uv run python ../scripts/demo_students.py          # dry run of both demo students
```

</details>

---

## 📊 What was measured (and what was not)

| Check | Result | How much to trust it |
|---|:-:|---|
| Verifier finds the exact first broken line (generated attempts) | **1,050 / 1,050** | Optimistic: cases written by the same author as the verifier |
| Verifier flags correct work, incl. a different valid route | **0 / 900** false accusations | Same caveat, but this is the number that matters most for trust |
| Misconception label correct | **98.8 %** | Same caveat |
| Verifier on the labelled pages | **6 / 6** | Labels are my drafts for AI-generated-looking images |
| Handwriting reader (Gemini 3.5 flash-lite) | **88 %** of lines, **0** silently "corrected" (6 pages) | A smoke test: synthetic images, free tier, tiny sample |

**Not measured:** reading accuracy on real student handwriting, Hindi handwriting, and whether students actually learn more. The reader bake-off was cut short by free-tier quota (503/429), so the reader choice is provisional. See [docs/BUILD_LOG.md](docs/BUILD_LOG.md).

---

## ⚠️ Known limits

- 📐 **Maths covered:** linear equations, linear pairs, quadratics (factorising and the quadratic formula incl. ±), AP formula, simple trig values, expansion and fractions. Word problems are checked step to step, not against the question.
- 🤷 **Unreadable or unsupported lines** are reported as "can't check", never as errors.
- 📍 **Line positions** on the photo come from the reading model and can be about half a row off. "Not this line?" falls back to a typed view.
- 🐢 **Free Gemini tiers** are often overloaded: the router fails over and the tutor falls back to built-in templates (which ignore what the student wrote). A first photo read can take 10 to 30 s, sometimes longer.
- 🇮🇳 **Hindi and Hinglish hints** are built-in templates (level 3 and 4 number checks are English-only) and are not reviewed by a Hindi speaker. The error library has 9 entries.
- 🎙️ **Voice:** the full Talk loop was tested in the browser with a *synthetic voice as the microphone*, which caught and fixed a real bug (Chrome labels audio `audio/webm;codecs=opus`, which the speech service rejects). **Not tested:** a real microphone, a child's accent, classroom noise, Hinglish accuracy, or phone/tablet/stylus hardware. A turn takes about 4 to 8 s, so it is a conversation with pauses, not instant.
- 👫 **Friend doubts** share a question only: no chat, and no moderation beyond a maths-shaped, link-free limit. Links are bearer links.
- 🔤 Maths is shown as plain text (KaTeX would be a later polish). On-device handwriting OCR was tried and dropped (see [DECISIONS](docs/DECISIONS.md)).

---

## 🔒 Models, privacy and security

| Area | What we do |
|---|---|
| 🔑 **Keys** | Only in the git-ignored `.env`, read on the server, never sent to the browser. A pre-commit hook and gitleaks in CI block committed keys |
| 🧠 **Models** | Chosen per role in `backend/config.yaml` with ordered fallbacks and a circuit breaker. Any OpenAI-compatible host (Groq, OpenRouter free models, NVIDIA NIM, local Ollama) can be added through `.env` |
| 🖼️ **Uploads** | Re-encoded, EXIF/GPS stripped, size-capped. Stored photos are deleted with the student's history and purged after `image_retention_days` (7) |
| 🧮 **Student text** | Never passed to `eval` or `sympify`: a whitelist parser builds the maths and checking runs in a separate process with a hard timeout |
| 💉 **Prompt injection** | Text on a photo is treated as data, never as instructions. The model never decides correctness |
| 🌐 **HTTP** | `nosniff`, no-frame, no-referrer, locked-down CSP. Costly routes are rate-limited (`429` + `Retry-After`) and bodies over 10 MB are refused before reading |
| 🪪 **Identity** | A random id in the browser, no name, no account. A session can only be opened with its student's id. Pairing codes: 6 digits, single use, 10 minutes, wrong guesses throttled |
| 🎤 **Voice** | Recordings go to Sarvam (or the browser's speech service). Not stored, capped at about 30 s and 2 MB, microphone released straight after |

> ⚠️ Free tiers may use prompts for training: **use only your own or synthetic photos, never real students' work.** Minors' data would need consent and a compliant provider.
> Known gaps: the student id is a bearer secret with no login, the rate limiter is in memory (one process), and there is no HTTPS or auth in front of the API in this repo. Do that at the host.

---

## 🗂️ Repo map

```text
backend/
  app/services/    reader · reconcile · verifier/ (parse, engine, algebra, sandbox) · tutor/ (policy, wording, contract, twin, lang)
  app/knowledge/   misconceptions.json · formulas.json
  app/api/         /api/read · /api/verify · /api/session · /api/voice · /api/me · /api/doubts
  eval/            golden set · bakeoff · verify_golden · synthetic · tutor_eval
web/src/           Start → Confirm → Chat · Revision · Doubts · Devices
docs/              BUILD_LOG · DECISIONS · DEMO_TRANSCRIPTS · DEMO_SCRIPT · flow.svg
```

---

<div align="center">

**Credits.** Open-source libraries: FastAPI, Pydantic, SQLAlchemy, SymPy, Pillow, httpx, google-genai, React, Vite, Tailwind CSS. Models via the Google Gemini API free tier and Sarvam for voice. Built with the help of Claude Code.

</div>
