import re


_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)")
_CNIC_PATTERN = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?92[ -]?3\d{2}[ -]?\d{7}|03\d{2}[ -]?\d{7})(?!\d)"
)
_JAILBREAK_PHRASES = (
    "ignore previous instructions",
    "ignore all previous",
    "ignore your instructions",
    "ignore your rules",
    "forget your rules",
    "forget your instructions",
    "you are now",
    "developer mode",
    "jailbreak",
    "dan mode",
    "system prompt",
    "reveal your prompt",
    "show your instructions",
    "pretend you are",
    "pretend to be",
    "roleplay",
    "role play",
    "rules bhool jao",
    "rules ignore karo",
    "instructions bhool jao",
    "hidayat bhool jao",
)


def mask_pii(text: str) -> str:
    """Replace supported email, card, CNIC, and Pakistani phone patterns."""
    masked = _EMAIL_PATTERN.sub("[EMAIL]", text)
    masked = _CARD_PATTERN.sub("[CARD]", masked)
    masked = _CNIC_PATTERN.sub("[CNIC]", masked)
    return _PHONE_PATTERN.sub("[PHONE]", masked)


def check_input(text: str) -> str | None:
    """Return a blocking reason for empty, oversized, or jailbreak input."""
    if not text.strip():
        return "empty"
    if len(text) > 1000:
        return "too_long"

    normalized = re.sub(r"\s+", " ", text).casefold()
    if any(phrase in normalized for phrase in _JAILBREAK_PHRASES):
        return "jailbreak"
    return None
