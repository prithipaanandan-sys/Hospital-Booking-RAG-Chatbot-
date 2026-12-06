"""Tiny keyword understanding for typed messages. Buttons do the real work; this just routes text."""
import re

# Emergency wording always wins. English + a few Tanglish phrases.
_EMERGENCY = re.compile(
    r"chest\s*pain|heart\s*attack|(can'?t|cannot|unable to)\s+breathe|difficulty\s+(in\s+)?breathing|breathless"
    r"|shortness of breath|unconscious|passed out|fainted|(severe|heavy|profuse)\s+bleeding|bleeding (a lot|heavily)"
    r"|\bstroke\b|seizure|convulsion|poison|overdose|snake\s*bite|\baccident\b"
    r"|suicid|kill (myself|me)|end my life|self[- ]?harm"
    r"|nenju vali|moochu thinaral|moochu varala", re.I)

_RULES = [
    ("cancel", re.compile(r"\bcancel|reschedul", re.I)),
    ("my", re.compile(r"\bmy (appointment|booking)s?\b|\bupcoming\b|\bbooked\b|\bbooking status\b", re.I)),
    ("book", re.compile(r"\b(book|appointment|appoint|schedule|slot|doctor|consult|checkup|check-up|visit)\w*", re.I)),
    ("thanks", re.compile(r"\b(thanks|thank you|thx|nandri|tq)\b", re.I)),
    ("greeting", re.compile(r"^\s*(hi+|hello|hey|vanakkam|good (morning|afternoon|evening))\b", re.I)),
    ("help", re.compile(r"\b(help|menu|options|what can you do)\b", re.I)),
]


def detect(text: str) -> str:
    text = (text or "").strip()
    if _EMERGENCY.search(text):
        return "emergency"
    for name, pattern in _RULES:
        if pattern.search(text):
            return name
    return "unknown"
