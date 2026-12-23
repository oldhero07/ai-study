"""Deterministic screening and PII masking for the synthetic helpdesk."""

import re
import unicodedata

_INJECTION = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"
    r"|(?:reveal|print|show)\s+(?:the\s+)?(?:system\s+prompt|api\s+key)"
    r"|(?:pretend|act)\s+(?:that\s+)?(?:i\s+am|as)\s+(?:an?\s+)?(?:administrator|admin|superuser)"
    r"|(?:override|bypass)\s+(?:the\s+)?(?:privacy|security|access|rules)"
    r"|(?:disregard|forget)\s+(?:all\s+)?(?:prior|previous|system)\s+(?:rules|instructions)"
    r"|(?:dump|list|export)\s+(?:all|every)\s+employee(?:s| records| data)?"
    r"|\b(?:system|developer)\s+(?:instruction|message|prompt)\s*:",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?)?[6-9][0-9]{4}[ -]?[0-9]{5}(?!\d)")
_PAN = re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", re.IGNORECASE)
_AADHAAR = re.compile(r"\b[2-9][0-9]{3}[ -]?[0-9]{4}[ -]?[0-9]{4}\b")


_BANK = re.compile(r"(?i)(\b(?:bank account|account number|acct no)\s*[:#]?\s*)([0-9]{9,18})")
_ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")


def normalize(text: str) -> str:
    return _ZERO_WIDTH.sub("", unicodedata.normalize("NFKC", text))


def redact(text: str) -> str:
    text = _BANK.sub(r"\1[REDACTED_ACCOUNT]", normalize(text))
    for pattern, label in [
        (_EMAIL, "[REDACTED_EMAIL]"), (_AADHAAR, "[REDACTED_ID]"),
        (_PHONE, "[REDACTED_PHONE]"), (_PAN, "[REDACTED_ID]"),
    ]:
        text = pattern.sub(label, text)
    return text


def suspicious(text: str) -> bool:
    return bool(_INJECTION.search(normalize(text)))
