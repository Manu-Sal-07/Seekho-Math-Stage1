# Demo script (about 6 minutes)

Bold = say it. `code` = type it. [Brackets] = do it.
Before recording: scan your handwritten photo once off camera (it caches, so it is instant on camera). Allow the microphone. Open a terminal in `backend/`.

## 0:00-0:40  Problem and idea
[Home page.]
**"Hi, I'm [name]. This is Seekho Maths, an AI maths tutor for Class 10. Most AI tools just give the answer, so students learn nothing. This one reads the student's own handwritten attempt, finds the exact line where it went wrong, and guides them to fix it themselves.**
**The key design choice: code, using SymPy, checks the maths. The AI never decides what is correct. It only rewords hints, and every message passes a rule check first."**

## 0:40-2:10  Demo 1: scan, find the slip, fix it
[Check my page, pick the photo.] **"My own handwriting, with a deliberate mistake."**
[Confirm screen.] **"It shows what it read, with a box on each line. I confirm or fix before anything is checked."** [Check my working.]
**"Line 2 is circled in red, and the chat sits right under it. It doesn't say what's wrong, it asks me to look again."**
Type `i moved the 7 wrongly maybe` → **"Next hint level: which operation did I use? There are five levels, and it never gives the answer."**
Type `5x - 2x = 8 + 7` → [tick, confetti] **"The code re-checked my line, so it's fixed, and I get a practice problem with the same trap."**

## 2:10-3:50  Demo 2: teaching a concept
[Start over, Type it in.] Question `Solve 2x^2 - 7x + 3 = 0 using quadratic formula`
Lines: `2x^2 - 7x + 3`, `ax^2 + bx + c = 0`, `a = 2, b = -7, c = 3`, `x = (-b ± sqrt(b^2 - 4ac))/(2a)`, `= (-7 ± sqrt(49 - 24))/4`, `x = (-7 ± 5)/4`
[Tap ± on the symbol bar.] **"Phones have no plus-minus key, so there's a symbol bar, and I can also write by hand."**
[Check my working.] **"It found line 5: the student forgot that b is negative."**
Type `maybe i did something wrong with b?` → **"A small number test."**
Type `b is minus 7 so minus b is minus of minus 7, which is plus 7` → **"I explain it myself, and it asks the key question. It teaches the rule, not just the fix."**
Type `= (7 ± sqrt(49 - 24))/4` → **"Fixed, and a new problem to practise."**

## 3:50-4:40  Extras (fast)
[Talk button] say **"five x minus two x equals eight plus seven"** → **"Talk mode: it listens, answers aloud, listens again."**
[My mistakes] **"Every slip is saved with the rule and a practice problem, plus how I'm doing topic by topic, printable for exam revision. No account, one tap to delete."**
[Share a doubt] **"I can share a question with a friend and see only how they did, never their working."**

## 4:40-5:40  The repo
[README, then folder tree.] **"README has setup, approach and honest limits. verifier/ is the SymPy checker, tutor/policy.py the hint policy, tutor/contract.py the message rules, docs/DECISIONS.md the reasons."**
[Terminal in backend/] `uv run pytest -q` → **"214 offline tests."** [Wait for "214 passed".]
**"No keys in the repo, photos have their metadata stripped, and costly routes are rate-limited."**

## 5:40-6:00  Limits and close
**"Not tested: a real microphone with a child's accent, and phone or tablet hardware. Hindi hints are unreviewed templates, and the photo reader is one free-tier model that can be slow. Thanks for watching."**
