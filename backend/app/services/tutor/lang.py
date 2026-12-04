"""Language of the student's reply (English, Hindi in Devanagari, or Roman-script Hinglish)
and the built-in hint templates for each. Maths lines carry no language, so the last
language seen is kept."""

from __future__ import annotations

import re

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_HINGLISH = re.compile(
    r"\b(nahi|nahin|samajh|samjh|mujhe|mujhko|kya|kyun|kaise|hai|hain|bata|batao|dijiye|"
    r"pata|aap|mera|meri|karna|kiya|kar|raha|rahi|toh|abhi|thoda|madad|"
    r"hal|kijiye|kijie|karein|nikalo|nikaliye|sawal|prashn|samikaran|dikhaiye|likhiye)\b",
    re.IGNORECASE,
)


def detect_lang(text: str, previous: str = "en") -> str:
    letters = [c for c in text if c.isalpha()]
    if letters and len(_DEVANAGARI.findall(text)) / len(letters) > 0.3:
        return "hi"
    if len(_HINGLISH.findall(text)) >= 1:
        return "hinglish"
    # A real English sentence switches back; a bare maths line says nothing about language.
    return "en" if len(letters) >= 8 else previous


def _ref(lang: str, prev_line: int) -> str:
    if lang == "hi":
        return f"पंक्ति {prev_line}" if prev_line else "प्रश्न"
    return f"line {prev_line}" if prev_line else "question"


_T = {
    "hi": {
        1: "{p} तक सब ठीक है। पंक्ति {n} को ध्यान से फिर देखिए: आपने इसे {p} से कैसे पाया?",
        2: "{p} से पंक्ति {n} तक आपने कौन-सा नियम या क्रिया लगाई? हर तरफ़ क्या किया, लिखिए।",
        3: "एक जाँच: जो मान {p} में सही बैठता है, वह पंक्ति {n} में भी सही बैठना चाहिए। "
        "दोनों में कोई मान रखकर देखिए।",
        4: "{p} से पंक्ति {n} वाला कदम धीरे-धीरे दोबारा कीजिए, एक-एक क्रिया करके।",
        5: "यह कदम सही रूप में ऐसा होगा: {step}। अब इसे अपनी पंक्ति से मिलाइए और आगे खुद बढ़िए।",
        "5b": "पंक्ति {n} को साथ में दोबारा करते हैं: {p} से एक-एक क्रिया लिखिए।",
        "decline": "मैं सीधा उत्तर नहीं दूँगा, क्योंकि आप खुद निकाल सकते हैं और तब वह याद रहता है। "
        "पंक्ति {n} को एक बार और देखिए और बताइए आपको क्या दिखता है।",
        "handover": "इसके लिए शिक्षक की मदद चाहिए। अपनी कॉपी में पंक्ति {n} शिक्षक को दिखाइए; "
        "गलती कहाँ से शुरू होती है, यह आप ढूँढ चुके हैं।",
        "resolve": "हाँ, अब यह पंक्ति सही है। बहुत बढ़िया।",
        "twin": " अब इसे अपने आप हल कीजिए:",
        "all_ok": "सब कुछ सही है। मैंने हर कदम जाँचा और हर कदम पिछले कदम से सही निकलता है। कोई गलती नहीं। शाबाश!",
        "partly": "जितनी पंक्तियाँ मैं जाँच सका, उनमें कोई गलती नहीं मिली, पर सारी पंक्तियाँ नहीं जाँच सका। बाकी शिक्षक से दिखवा लीजिए।",
        "cannot": "मैं इस हल को जाँच नहीं सका, इसलिए नहीं बता सकता कि गलती कहाँ है।",
    },
    "hinglish": {
        1: "{p} tak sab theek hai. Line {n} ko dhyan se dobara dekhiye: "
        "aapne ise {p} se kaise nikala?",
        2: "{p} se line {n} tak aapne kaunsa rule ya operation lagaya? Dono taraf kya kiya, "
        "likh kar dikhaiye.",
        3: "Ek check: jo value {p} mein sahi baithti hai, wo line {n} mein bhi sahi baithni "
        "chahiye. Dono mein ek value rakh kar dekhiye.",
        4: "{p} se line {n} wala step dheere dheere dobara kijiye, ek ek operation karke.",
        5: "Ye step sahi roop mein aise hoga: {step}. Ab ise apni line se milaiye aur aage "
        "khud badhiye.",
        "5b": "Line {n} ko saath mein dobara karte hain: {p} se ek ek operation likhiye.",
        "decline": "Main seedha answer nahi dunga, kyunki aap khud nikaal sakte hain aur tab wo "
        "yaad rehta hai. Line {n} ko ek baar aur dekhiye aur bataiye kya dikhta hai.",
        "handover": "Isme teacher ki madad chahiye. Apni copy mein line {n} teacher ko dikhaiye; "
        "galti kahan se shuru hoti hai ye aap dhoondh chuke hain.",
        "resolve": "Haan, ab ye line sahi hai. Bahut badhiya.",
        "twin": " Ab isse khud solve kijiye:",
        "all_ok": "Sab kuch sahi hai. Maine har step check kiya aur har step pichhle step se sahi nikalta hai. Koi galti nahi. Shabaash!",
        "partly": "Jitni lines main check kar saka, unmein koi galti nahi mili, par saari lines check nahi ho payin. Baaki teacher se dikhwa lijiye.",
        "cannot": "Main is solution ko check nahi kar saka, isliye nahi bata sakta ki galti kahan hai.",
    },
}


def local_draft(
    lang: str, action: str, level: int, n: int, prev_line: int, step: str | None
) -> str | None:
    """Template in Hindi/Hinglish, or None for English (handled in wording.draft)."""
    t = _T.get(lang)
    if t is None:
        return None
    p = _ref(lang, prev_line)
    if action in ("decline", "handover", "resolve"):
        key: int | str = action
    elif level == 5:
        key = 5 if step else "5b"
    else:
        key = level
    return t[key].format(n=n, p=p, step=step or "")


def twin_intro(lang: str) -> str:
    return _T.get(lang, {}).get("twin", " Now try this one on your own:")


_OUTCOME_EN = {
    "all_ok": "Everything is correct. I checked every step and each one follows from the one before. "
    "No mistakes. Well done!",
    "partly": "I found no mistake in the lines I could check, but I could not check all of them. "
    "Ask your teacher to look at the rest.",
    "cannot": "I could not check this working, so I can't say where it goes wrong.",
}


def outcome_message(lang: str, key: str) -> str:
    """The closing message when no broken line was found, in the student's language."""
    return _T.get(lang, {}).get(key) or _OUTCOME_EN[key]


def detect_question_lang(question: str | None, lines: list[str]) -> str:
    """Language of the question (the student's own words), used from the very first message."""
    return detect_lang(f"{question or ''} {' '.join(lines)}", "en")
