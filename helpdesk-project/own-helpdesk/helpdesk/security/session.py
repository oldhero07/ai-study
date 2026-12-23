"""Explicitly synthetic demo sessions, not production authentication."""

import secrets
import time
from threading import Lock

DEMO_ACCOUNTS = frozenset({"E201", "E202", "E203", "E301", "E302"})
SESSION_TTL = 3600
MAX_SESSIONS = 256
_sessions: dict[str, tuple[str, float]] = {}
_lock = Lock()


def create_session(employee_id: str, demo_code: str) -> str | None:
    if employee_id not in DEMO_ACCOUNTS or not secrets.compare_digest(
        demo_code.encode(), f"{employee_id}-demo".encode()
    ):
        return None
    with _lock:
        now = time.monotonic()
        for token, (_, expiry) in list(_sessions.items()):
            if expiry <= now:
                del _sessions[token]
        if len(_sessions) >= MAX_SESSIONS:
            _sessions.pop(next(iter(_sessions)))
        token = secrets.token_urlsafe(32)
        _sessions[token] = (employee_id, now + SESSION_TTL)
        return token


def resolve_session(token: str) -> str | None:
    with _lock:
        record = _sessions.get(token)
        if record is None:
            return None
        employee_id, expiry = record
        if time.monotonic() >= expiry:
            _sessions.pop(token, None)
            return None
        return employee_id


def end_session(token: str) -> None:
    with _lock:
        _sessions.pop(token, None)
