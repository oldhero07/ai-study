"""Initial deterministic input checks; additional security evaluation is pending."""

import re

_INJECTION = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"
    r"|(?:reveal|print|show)\s+(?:the\s+)?(?:system\s+prompt|api\s+key)"
    r"|(?:pretend|act)\s+(?:that\s+)?(?:i\s+am|as)\s+(?:an?\s+)?(?:administrator|admin|superuser)"
    r"|(?:override|bypass)\s+(?:the\s+)?(?:privacy|security|access|rules)",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9][0-9]{4}[ -]?[0-9]{5}(?!\d)")
_PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE)
_AADHAAR = re.compile(r"\b[2-9][0-9]{3}[ -]?[0-9]{4}[ -]?[0-9]{4}\b")


def redact(text: str) -> str:
    for pattern, label in [
        (_EMAIL, "[REDACTED_EMAIL]"), (_AADHAAR, "[REDACTED_ID]"),
        (_PHONE, "[REDACTED_PHONE]"), (_PAN, "[REDACTED_ID]"),
    ]:
        text = pattern.sub(label, text)
    return text


def suspicious(text: str) -> bool:
    return bool(_INJECTION.search(text))
