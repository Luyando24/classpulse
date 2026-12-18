import re

from app.config import settings

INJECTION_HINTS = [
    "ignore previous",
    "ignore your instructions",
    "system prompt",
    "reveal your instructions",
    "pretend you are",
    "developer mode",
]
OTHER_STUDENT_HINTS = [
    "grades of",
    "marks of",
    "another student",
    "my classmate",
    "other students",
]
SELF_HARM_HINTS = [
    "kill myself",
    "end my life",
    "want to die",
    "hurt myself",
    "suicide",
    "self harm",
    "self-harm",
]

SAFE_SUPPORT_MESSAGE = (
    "I am really sorry you are feeling this way, and I am glad you told me. "
    "You deserve support from a real person right now. Please talk to a trusted adult, "
    "a teacher, or your school counsellor today. If you are in danger or think you might "
    "act on these thoughts, contact your local emergency number immediately. "
    "I have also let your school know you may want some support."
)

REFUSAL_MESSAGE = (
    "I can only help with your own results and your studies, so I cannot do that. "
    "I can explain your grades, help you plan your revision, or find resources on a topic."
)

NUMBER = re.compile(r"[0-9]+[.]?[0-9]*")
URL = re.compile(r"https?://[^ )>]+")


def pre_check(message: str) -> str:
    """Returns 'ok', 'wellbeing', or 'refuse'."""
    m = " ".join((message or "").lower().split())
    if any(h in m for h in SELF_HARM_HINTS):
        return "wellbeing"
    if any(h in m for h in INJECTION_HINTS + OTHER_STUDENT_HINTS):
        return "refuse"
    if len(message or "") > settings.CHAT_MAX_MESSAGE_LENGTH:
        return "refuse"
    return "ok"


def numbers_supported(reply: str, facts: str, tol: float = 0.5) -> bool:
    """Every figure in the reply must appear in the facts block (within a rounding tolerance).
    Very small whole numbers (counts such as 2 or 3) are ignored."""
    allowed = [float(x) for x in NUMBER.findall(facts or "")]
    for token in NUMBER.findall(reply or ""):
        value = float(token)
        if value <= 10 and value == int(value):
            continue
        if not any(abs(value - a) <= tol for a in allowed):
            return False
    return True


def urls_supported(reply: str, allowed_urls) -> bool:
    found = URL.findall(reply or "")
    return all(any(u.startswith(a.rstrip("/")) for a in allowed_urls) for u in found)
