import re

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3}\)?[-.\s]?)\d{3}[-.\s]?\d{4}\b")
CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")

ANGRY_KEYWORDS = {
    "ridiculous", "unacceptable", "scam", "lawsuit", "sue", "terrible", 
    "worst", "furious", "angry", "manager", "supervisor", "useless", "joke", 
}


def mask_pii(text: str) -> str:
    text = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = PHONE_RE.sub("[REDACTED_PHONE]", text)
    text = CARD_RE.sub("[REDACTED_CARD]", text)
    return text


def is_likely_angry(text: str) -> bool:
    lowered = text.lower()
    hits = sum(1 for word in ANGRY_KEYWORDS if word in lowered)
    exclaimations = text.count("!")
    return hits >= 1 or (hits >= 1 and exclaimations >= 2)