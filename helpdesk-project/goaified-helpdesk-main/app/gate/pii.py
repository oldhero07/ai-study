import re
from typing import Tuple

PII_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    (
        "email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (
        "pan",
        re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b"),
        "[REDACTED_PAN]",
    ),
    (
        "bank_account",
        re.compile(r"(?i)\b(account(?:\s*(?:no|number|#))?\s*[:\-]?\s*)([0-9]{9,18})\b"),
        r"\1[REDACTED_ACCOUNT]",
    ),
    (
        "aadhaar",
        re.compile(r"\b[2-9][0-9]{3}[\s-]?[0-9]{4}[\s-]?[0-9]{4}\b"),
        "[REDACTED_AADHAAR]",
    ),
    (
        "phone",
        re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9][0-9]{4}[\s-]?[0-9]{5}(?!\d)"),
        "[REDACTED_PHONE]",
    ),
]


def redact_pii(text: str) -> Tuple[str, bool, list[str]]:
    """Redact email, Indian mobile, PAN, Aadhaar, and bank account numbers."""
    if not text:
        return text, False, []

    redacted = text
    found: list[str] = []
    for label, pattern, replacement in PII_PATTERNS:
        new_text, count = pattern.subn(replacement, redacted)
        if count > 0:
            found.append(label)
            redacted = new_text

    return redacted, bool(found), found
