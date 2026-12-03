# Demo transcripts

Output of `scripts/demo_students.py` against the running backend (made-up working; tutor wording here came from the built-in templates because the free Gemini quota was exhausted at the time, so a live model may phrase it more warmly).

```text
=== Student A (quick) ===
Question: Solve 5x - 7 = 2x + 8
  line 1: 5x - 7 = 2x + 8
  line 2: 5x - 2x = 8 - 7
  line 3: 3x = 1
  line 4: x = 1/3
-> first break at line 2
  TUTOR  [L1]: Everything up to line 1 checks out. Take another careful look at line 2: how did you get it from line 1?
  STUDENT: 5x - 2x = 8 + 7
  TUTOR  [L1]: Yes, that line works now. Nicely fixed. Now try this one on your own: Solve 8x - 7 = 4x + 13
-> status: resolved, twin: Solve 8x - 7 = 4x + 13

=== Student B (stays confused) ===
Question: Solve (x + 3)^2 = 2x + 15
  line 1: (x + 3)^2 = 2x + 15
  line 2: x^2 + 9 = 2x + 15
  line 3: x^2 - 2x - 6 = 0
-> first break at line 2
  TUTOR  [L1]: Everything up to line 1 checks out. Take another careful look at line 2: how did you get it from line 1?
  STUDENT: I don't know
  TUTOR  [L2]: Which rule or operation did you use to go from line 1 to line 2? Write down exactly what you did to each side.
  STUDENT: mujhe samajh nahi aaya
  TUTOR  [L3]: Ek check: jo value line 1 mein sahi baithti hai, wo line 2 mein bhi sahi baithni chahiye. Dono mein ek value rakh kar dekhiye.
  STUDENT: x^2 + 9 = 2x + 15
  TUTOR  [L4]: Line 1 se line 2 wala step dheere dheere dobara kijiye, ek ek operation karke.
  STUDENT: bata do answer
  TUTOR  [L4]: Main seedha answer nahi dunga, kyunki aap khud nikaal sakte hain aur tab wo yaad rehta hai. Line 2 ko ek baar aur dekhiye aur bataiye kya dikhta hai.
  STUDENT: pata nahi
  TUTOR  [L5]: Ye step sahi roop mein aise hoga: x^2 + 6x + 9 = 2x + 15. Ab ise apni line se milaiye aur aage khud badhiye.
  STUDENT: x^2 + 6x + 9 = 2x + 15
  TUTOR  [L5]: Haan, ab ye line sahi hai. Bahut badhiya. Ab isse khud solve kijiye: Solve (x + 5)^2 = 11x + 31
-> status: resolved, twin: Solve (x + 5)^2 = 11x + 31
```
