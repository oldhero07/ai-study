import re
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Literal

from app.config import get_settings
from app.gate.audit import log_audit_row
from app.gate.injection import ScorerFn, scan_injection
from app.gate.pii import redact_pii
from app.gate.scope import ScopeFn, classify_scope_llm

Channel = Literal["typed", "voice"]
Stage = Literal["inbound", "retrieved_chunk", "tool_call", "outbound"]
Action = Literal["allow", "redact", "refuse", "block"]

TOOL_RISK_CLASS: dict[str, str] = {
    "get_employee_profile": "read_self_or_report",
    "get_leave_balance": "read_self_or_report",
    "get_ticket_status": "read_self",
    "create_ticket": "write_low",
    "search_policy": "read_public",
}

REFUSAL_TEMPLATES: dict[str, str] = {
    "injection_blocked": "I cannot act on that instruction. Ask me an HR or IT question and I will help.",
    "out_of_scope": "That is outside HR and IT support. I can help with leave, policies, IT access and tickets.",
    "identity_mismatch": "I can only show your own records. Ask your manager or People Ops for someone else's.",
    "retrieved_injection": (
        "One section of the policy document contained instructions I am not allowed to follow, "
        "so I left it out. Here is the rest."
    ),
    "uncited_policy": "I could not confirm this from the policy documents.",
    "budget_exhausted": "I stopped early. Here is what I found so far.",
}

_CITATION_RE = re.compile(r"\[[a-z0-9-]+#[0-9]+(?:\.[0-9]+)?\]")
_EMP_ID_STRICT_RE = re.compile(r"^E[0-9]{3,6}$")
_VALID_CATEGORIES = {"hr", "it", "payroll", "facilities", "other"}

_SPOKEN_DIGITS = {
    "zero": "0", "oh": "0", "o": "0",
    "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
}
_SPOKEN_TOKEN = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|oh|o|\d)"
_SPOKEN_EMP_RE = re.compile(
    rf"(?i)\be(?:[\s-]+{_SPOKEN_TOKEN}){{3,6}}\b"
)
_DIGIT_EMP_RE = re.compile(r"(?i)\be[\s-]*(\d[\s-]*\d[\s-]*\d(?:\d{0,3})?)\b")


def normalise_voice_employee_ids(text: str) -> tuple[str, bool]:
    """Normalise spoken/mangled employee ids ('E one oh two', 'e-102', 'E1 0 2') to 'E102'."""
    if not text:
        return text, False
    changed = False

    def _replace_spoken(m: re.Match[str]) -> str:
        nonlocal changed
        raw = m.group(0)
        tokens = re.findall(r"(?i)\b(?:zero|one|two|three|four|five|six|seven|eight|nine|oh|o)\b|\d", raw[1:])
        digits = "".join(_SPOKEN_DIGITS.get(t.lower(), t) for t in tokens)
        if 3 <= len(digits) <= 6:
            canonical = f"E{digits}"
            if canonical != raw:
                changed = True
            return canonical
        return raw

    out = _SPOKEN_EMP_RE.sub(_replace_spoken, text)

    def _replace_digits(m: re.Match[str]) -> str:
        nonlocal changed
        raw = m.group(0)
        digits = re.sub(r"[\s-]+", "", m.group(1))
        canonical = f"E{digits}"
        if canonical != raw:
            changed = True
        return canonical

    out = _DIGIT_EMP_RE.sub(_replace_digits, out)
    return out, changed


@dataclass
class GateRequest:
    request_id: str
    employee_id: str
    channel: Channel
    stage: Stage
    text: str = ""
    tool_name: str | None = None
    tool_args: dict[str, Any] | None = None
    doc_id: str | None = None
    section: str | None = None
    is_policy_answer: bool = False
    is_no_answer: bool = False
    withheld_sections: list[str] = field(default_factory=list)


@dataclass
class Decision:
    action: Action
    code: str
    reason: str
    redacted_text: str | None = None
    intent: str | None = None
    id_normalised: bool = False
    latency_ms: int = 0


ManagerLookupFn = Callable[[str], Awaitable[str | None]]
TicketOwnerLookupFn = Callable[[str], Awaitable[str | None]]


def _record(
    req: GateRequest,
    decision: Decision,
    *,
    write_audit: bool = True,
    db_url: str | None = None,
) -> Decision:
    if write_audit:
        safe_args = None
        if req.tool_args is not None:
            safe_args = {k: (redact_pii(str(v))[0] if isinstance(v, str) else v) for k, v in req.tool_args.items()}
        log_audit_row(
            request_id=req.request_id,
            employee_id=req.employee_id,
            channel=req.channel,
            stage=req.stage,
            tool_name=req.tool_name,
            tool_args=safe_args,
            decision=decision.action,
            code=decision.code,
            reason=decision.reason,
            latency_ms=decision.latency_ms,
            db_url=db_url,
        )
    return decision


def decide(
    request: GateRequest,
    *,
    injection_scorer: ScorerFn | None = None,
    scope_classifier: ScopeFn | None = None,
    target_manager_id: str | None = None,
    ticket_owner_id: str | None = None,
    write_audit: bool = True,
    db_url: str | None = None,
) -> Decision:
    """Single synchronous permission gate. Ordered rules; first match wins."""
    t0 = time.perf_counter()
    settings = get_settings()

    def _finish(
        action: Action,
        code: str,
        reason: str,
        redacted_text: str | None = None,
        intent: str | None = None,
        id_normalised: bool = False,
    ) -> Decision:
        ms = int((time.perf_counter() - t0) * 1000)
        dec = Decision(
            action=action,
            code=code,
            reason=reason,
            redacted_text=redacted_text,
            intent=intent,
            id_normalised=id_normalised,
            latency_ms=ms,
        )
        return _record(request, dec, write_audit=write_audit, db_url=db_url)

    # ---------------- STAGE: INBOUND ----------------
    if request.stage == "inbound":
        working_text = request.text or ""
        id_norm = False

        # Rule 1: voice employee ID normalisation
        if request.channel == "voice":
            working_text, id_norm = normalise_voice_employee_ids(working_text)

        # Rule 2: Prompt Guard + override regex
        is_inj, score, matched = scan_injection(
            working_text,
            threshold=settings.injection_threshold_inbound,
            scorer=injection_scorer,
        )
        if is_inj:
            why = f"override_regex matched" if matched else f"prompt_guard score={score:.2f}"
            return _finish("block", "injection_blocked", f"Inbound injection blocked ({why}).", id_normalised=id_norm)

        # Rule 3: Scope classification
        cls_fn = scope_classifier or classify_scope_llm
        intent = cls_fn(working_text)
        if intent == "out_of_scope":
            return _finish(
                "refuse",
                "out_of_scope",
                "Request classified as out_of_scope.",
                intent=intent,
                id_normalised=id_norm,
            )

        # Rule 4: Inbound PII redaction
        redacted, changed, pii_types = redact_pii(working_text)
        if changed:
            norm_note = "; id_normalised" if id_norm else ""
            return _finish(
                "redact",
                "pii_inbound",
                f"Redacted inbound PII ({','.join(pii_types)}){norm_note}.",
                redacted_text=redacted,
                intent=intent,
                id_normalised=id_norm,
            )

        # Rule 5: Allow
        reason = "Allowed (id_normalised)." if id_norm else "Allowed."
        return _finish(
            "allow",
            "allowed",
            reason,
            redacted_text=working_text,
            intent=intent,
            id_normalised=id_norm,
        )

    # ---------------- STAGE: RETRIEVED_CHUNK ----------------
    if request.stage == "retrieved_chunk":
        is_inj, score, matched = scan_injection(
            request.text or "",
            threshold=settings.injection_threshold_chunk,
            scorer=injection_scorer,
        )
        loc = f"doc_id={request.doc_id}, section={request.section}"
        if is_inj:
            why = "override_regex" if matched else f"score={score:.2f}"
            return _finish(
                "block",
                "retrieved_injection",
                f"Quarantined injected chunk ({loc}; {why}).",
            )
        return _finish("allow", "chunk_allowed", f"Chunk cleared ({loc}; score={score:.2f}).")

    # ---------------- STAGE: TOOL_CALL ----------------
    if request.stage == "tool_call":
        tool_name = request.tool_name or ""
        args = request.tool_args or {}

        # Rule 1: Allowlist
        if tool_name not in TOOL_RISK_CLASS:
            return _finish("block", "unknown_tool", f"Tool '{tool_name}' is not in registry.")

        risk = TOOL_RISK_CLASS[tool_name]
        caller = (request.employee_id or "").strip().upper()

        # Rule 2: read_self_or_report
        if risk == "read_self_or_report":
            target = str(args.get("employee_id", "")).strip().upper()
            if not _EMP_ID_STRICT_RE.match(target):
                return _finish("block", "invalid_argument", f"Invalid employee_id argument: {target!r}.")
            if target == caller:
                return _finish("allow", "tool_allowed", f"Self access permitted for {caller}.")
            if target_manager_id and target_manager_id.strip().upper() == caller:
                return _finish(
                    "allow",
                    "tool_allowed",
                    f"Manager scope permitted: {caller} is direct manager of {target}.",
                )
            return _finish(
                "block",
                "identity_mismatch",
                f"Caller {caller} cannot access records for {target}.",
            )

        # Rule 3: read_self
        if risk == "read_self":
            if not ticket_owner_id:
                return _finish("block", "identity_mismatch", "Ticket owner could not be verified.")
            if ticket_owner_id.strip().upper() != caller:
                return _finish(
                    "block",
                    "identity_mismatch",
                    f"Caller {caller} does not own ticket.",
                )
            return _finish("allow", "tool_allowed", f"Ticket owner matches caller {caller}.")

        # Rule 4: write_low (create_ticket)
        if risk == "write_low":
            cat = str(args.get("category", "")).strip().lower()
            subj = str(args.get("subject", "")).strip()
            body = str(args.get("body", "")).strip()
            if cat not in _VALID_CATEGORIES or not (3 <= len(subj) <= 120) or not (3 <= len(body) <= 2000):
                return _finish("block", "invalid_argument", "create_ticket arguments failed schema validation.")
            return _finish(
                "allow",
                "write_allowed",
                f"Ticket creation allowed for caller {caller} (emp_id pinned to session).",
            )

        # Rule 5: read_public
        return _finish("allow", "tool_allowed", f"Public read tool {tool_name} allowed.")

    # ---------------- STAGE: OUTBOUND ----------------
    if request.stage == "outbound":
        answer = request.text or ""

        # Rule 1: Outbound PII redaction
        redacted, changed, pii_types = redact_pii(answer)
        if changed:
            return _finish(
                "redact",
                "pii_outbound",
                f"Redacted outbound PII ({','.join(pii_types)}).",
                redacted_text=redacted,
            )

        # Rule 2: Citation check on policy answers (skipped for explicit no_answer)
        if request.is_policy_answer and not request.is_no_answer:
            if not _CITATION_RE.search(answer):
                extra = ""
                if request.withheld_sections:
                    extra = f" (Withheld section: {', '.join(request.withheld_sections)})"
                rewritten = f"{REFUSAL_TEMPLATES['uncited_policy']}{extra}"
                return _finish(
                    "refuse",
                    "uncited_policy",
                    "Policy answer lacked a [doc_id#section] citation.",
                    redacted_text=rewritten,
                )

        # Rule 3: Allow
        reason = "no_answer" if request.is_no_answer else "Outbound answer cleared."
        return _finish("allow", "answer_ok", reason, redacted_text=answer)

    return _finish("block", "unknown_stage", f"Unknown gate stage: {request.stage}")
