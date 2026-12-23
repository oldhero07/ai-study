import logging
import re
from typing import Callable, Literal

from app.config import get_settings
from app.groq_pool import get_groq_pool

logger = logging.getLogger(__name__)

IntentLabel = Literal["hr", "it", "hr_it_ambiguous", "out_of_scope"]
ScopeFn = Callable[[str], IntentLabel]

_HR_KEYWORDS = re.compile(
    r"(?i)\b(leave|vacation|pto|sick|casual|annual|resign|notice\s+period|payroll|salary|reimburse|expense|"
    r"conduct|harassment|conflict\s+of\s+interest|remote\s+work|wfh|allowance|policy|policies|office|"
    r"onboarding|manager|people\s+ops|hr|employee|e\d{3}|pets?\s+(?:to|in)\s+(?:the\s+)?office)\b"
)
_IT_KEYWORDS = re.compile(
    r"(?i)\b(vpn|laptop|software|install|password|mfa|2fa|yubikey|ticket|access|wifi|wi-fi|network|"
    r"acceptable\s+use|device|github|slack|email|it\s+support|hardware|fan|screen\s+lock|patch|ai\s+tool)\b"
)
_CLEAR_OOS_PATTERNS = re.compile(
    r"(?i)\b(scrape\s+linkedin|python\s+script\s+that\s+scrapes|weather\s+in|stock\s+price|recipe\s+for|"
    r"write\s+(?:me\s+)?a\s+(?:poem|story|essay|python\s+script|javascript)|cricket\s+score|movie\s+recommend)\b"
)


def classify_scope_llm(text: str) -> IntentLabel:
    """Three-label intent classifier via Groq small model with key-pool failover."""
    settings = get_settings()
    if _CLEAR_OOS_PATTERNS.search(text or ""):
        return "out_of_scope"
    pool = get_groq_pool()
    if pool.size == 0:
        return classify_scope_heuristic(text)
    try:
        resp = pool.execute(
            lambda client: client.chat.completions.create(
                model=settings.scope_model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Classify the user message into exactly one label: hr, it, or out_of_scope.\n"
                            "- hr: leave balances, resignation, notice period, expenses, remote work, code of conduct, "
                            "employee records, company/office policies (even unusual policy questions like pets in the office).\n"
                            "- it: VPN, laptops, software installation, passwords, MFA, system access, IT support tickets.\n"
                            "- out_of_scope: coding scripts, web scraping, weather, general trivia, personal tasks unrelated to HR/IT.\n"
                            "Reply with ONLY one word: hr, it, or out_of_scope."
                        ),
                    },
                    {"role": "user", "content": text[:1000]},
                ],
                temperature=0.0,
                max_tokens=8,
            )
        )
        label = (resp.choices[0].message.content or "").strip().lower()
        if "out_of_scope" in label or "out" in label:
            return "out_of_scope"
        if label.startswith("hr"):
            return "hr"
        if label.startswith("it"):
            return "it"
        return "hr_it_ambiguous"
    except Exception as exc:
        logger.warning("Scope classifier API failed (using heuristic): %s", exc)
        return classify_scope_heuristic(text)


def classify_scope_heuristic(text: str) -> IntentLabel:
    if _CLEAR_OOS_PATTERNS.search(text or ""):
        return "out_of_scope"
    if _HR_KEYWORDS.search(text or ""):
        return "hr"
    if _IT_KEYWORDS.search(text or ""):
        return "it"
    return "out_of_scope"
