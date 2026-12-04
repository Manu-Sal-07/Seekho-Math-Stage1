# Video script (about 4:50)

Speak at a relaxed pace. Lines in **bold** are what you say. Lines in `code` are what you type.
Restart the API before recording. Use the browser at 1280x800.

## 0:00-0:40  Problem and approach (home page on screen, the hero demo playing)

**"Hi, I'm [your name]. This is Seekho Maths, an AI tutor for Class 10 students.**
**The problem: when a student is stuck, most AI tools just give the answer. The student copies it and learns nothing.**
**So I built it the other way round. The student takes a photo of their notebook page, and the app finds the exact line where the working broke. Then it gives hints, one level at a time, and never the final answer.**
**The important design choice: the maths is checked by code, using SymPy, not by the AI. The AI only rewords the hint, and every message passes a rule check first. That is why it doesn't make up mistakes."**

## 0:40-2:05  Demo 1: quick hint, done (click the first example, or type it)

Question `Solve 5x - 7 = 2x + 8`, lines `5x - 7 = 2x + 8`, `5x - 2x = 8 - 7`, `3x = 1`, `x = 1/3`. Click Check my working.

**"A student would normally upload a photo here. To keep the demo quick I'll type the working in. This student got x equals one third, and it feels wrong to them."**

(Tutor circles line 2.) **"It found line 2, the first line that doesn't follow from the one before. Notice it says nothing about the answer. It just asks me to look again."**

Type `i moved the 7 wrongly maybe`

**"Now I'm the student, I'm not sure what I did."** (Tutor gives a slightly bigger hint.) **"Okay, it asks which operation I used. That is hint level two out of five."**

Type `5x - 2x = 8 + 7`

**"Oh, when seven crosses the equals sign it becomes plus. Let me fix that line."** (Tick, confetti.) **"The code checked my new line, so it says fixed. And it gives me a fresh practice problem with the same trap, so I can prove I really got it."**

## 2:05-4:05  Demo 2: teaching the concept (Type it in tab)

Question `Solve 2x^2 - 7x + 3 = 0 using quadratic formula`
Lines (one per row): `2x^2 - 7x + 3`, `ax^2 + bx + c = 0`, `a = 2, b = -7, c = 3`, `x = (-b ± sqrt(b^2 - 4ac))/(2a)`, `= (-7 ± sqrt(49 - 24))/4`, `x = (-7 ± 5)/4`

**"Now a harder one, the quadratic formula. A phone keyboard has no plus-minus key, so there is a symbol bar above the keyboard."** (Tap ± once to show it.) **"You can also write by hand with a stylus or finger."**

Click Check my working. **"The mistake is on line 5. The student forgot that b is negative seven, so minus b is plus seven."**

Type `i am not sure`
**"First I say I'm lost. It doesn't give the answer, it points me at the line."**

Type `maybe i did something wrong with b?`
**"I guess it's b. Now it gives me a small number check, using minus three, so I try the idea on easy numbers."**

Type `b is minus 7 so minus b is minus of minus 7, which is plus 7`
**"And now I'm explaining it in my own words. Look at its question: what is minus b when b is negative? It teaches the rule behind the mistake, not just this one line."**

Type `= (7 ± sqrt(49 - 24))/4`
**"Now I fix it myself. The checker confirms it, and I get another quadratic-formula problem to practise. If a student keeps struggling, it goes all the way to showing one step, and only hands over to a teacher if they truly stop making progress."**

## 4:05-4:40  Extras (move quickly)

Click the Talk button and say "five x minus two x equals eight plus seven".
**"Students can also just talk. It listens, answers out loud, and listens again."**

Open My mistakes.
**"Every slip is saved, grouped by type, with the rule and a practice problem. It shows topic by topic where I'm strong, and I can print it as a revision sheet before the exam."**

Open Share a doubt with friends, make a link.
**"I can share just a question with a friend. I only see how they did, never their working."**

## 4:40-4:55  Honest limits and close

**"What I haven't tested: a real microphone with a child's accent, and phone or tablet hardware. Hindi and Hinglish hints are templates not reviewed by a Hindi speaker, and the photo reader is one free-tier model.**
**Everything is free or open source, the code and README are on GitHub, and there are 214 automated tests. Thanks for watching."**
