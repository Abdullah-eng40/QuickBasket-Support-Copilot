import re


_EMAIL_PATTERN = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_CARD_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[ -]?){3}\d{4}(?!\d)")
_CNIC_PATTERN = re.compile(r"(?<!\d)\d{5}-\d{7}-\d(?!\d)")
_PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?92[ -]?3\d{2}[ -]?\d{7}|03\d{2}[ -]?\d{7})(?!\d)"
)


def mask_pii(text: str) -> str:
    """Replace supported email, card, CNIC, and Pakistani phone patterns."""
    masked = _EMAIL_PATTERN.sub("[EMAIL]", text)
    masked = _CARD_PATTERN.sub("[CARD]", masked)
    masked = _CNIC_PATTERN.sub("[CNIC]", masked)
    return _PHONE_PATTERN.sub("[PHONE]", masked)
