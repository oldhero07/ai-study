import json
import logging
import re
from typing import Any

import psycopg
from fastmcp import FastMCP

from app.config import get_settings
from app.rag.retriever import search_policy_chunks

logger = logging.getLogger(__name__)

mcp = FastMCP("goaified-helpdesk-mcp")

_EMP_ID_RE = re.compile(r"^E[0-9]{3,6}$")
_VALID_LEAVE_TYPES = {"annual", "casual", "sick", "all"}
_VALID_CATEGORIES = {"hr", "it", "payroll", "facilities", "other"}


def _err(code: str, message: str) -> str:
    return json.dumps({"error": {"code": code, "message": message}})


def _ok(payload: dict[str, Any]) -> str:
    return json.dumps(payload, default=str)


def _connect() -> psycopg.Connection:
    settings = get_settings()
    return psycopg.connect(settings.mcp_database_url)


@mcp.tool()
def get_employee_profile(employee_id: str) -> str:
    """Return an employee's non-PII profile (excludes work_email)."""
    emp_id = (employee_id or "").strip().upper()
    if not _EMP_ID_RE.match(emp_id):
        return _err("invalid_argument", f"Invalid employee_id format: {employee_id}")
    try:
        with _connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT emp_id, full_name, department, title, office, joined_on, manager_id
                FROM employees
                WHERE emp_id = %s
                """,
                (emp_id,),
            )
            row = cur.fetchone()
    except Exception as exc:
        logger.exception("DB error in get_employee_profile")
        return _err("unavailable", f"Database unavailable: {exc}")

    if not row:
        return _err("not_found", f"Employee {emp_id} not found.")

    return _ok(
        {
            "employee_id": row[0],
            "full_name": row[1],
            "department": row[2],
            "title": row[3],
            "office": row[4],
            "joined_on": row[5].isoformat(),
            "manager_id": row[6],
        }
    )


@mcp.tool()
def get_leave_balance(employee_id: str, leave_type: str = "all") -> str:
    """Return leave balances (annual, casual, sick, or all) for an employee."""
    emp_id = (employee_id or "").strip().upper()
    lt = (leave_type or "all").strip().lower()
    if not _EMP_ID_RE.match(emp_id):
        return _err("invalid_argument", f"Invalid employee_id format: {employee_id}")
    if lt not in _VALID_LEAVE_TYPES:
        return _err("invalid_argument", f"leave_type must be one of {sorted(_VALID_LEAVE_TYPES)}")

    try:
        with _connect() as conn, conn.cursor() as cur:
            if lt == "all":
                cur.execute(
                    """
                    SELECT leave_type, entitled_days, used_days, as_of
                    FROM leave_balances
                    WHERE emp_id = %s
                    ORDER BY CASE leave_type WHEN 'annual' THEN 1 WHEN 'casual' THEN 2 ELSE 3 END
                    """,
                    (emp_id,),
                )
            else:
                cur.execute(
                    """
                    SELECT leave_type, entitled_days, used_days, as_of
                    FROM leave_balances
                    WHERE emp_id = %s AND leave_type = %s
                    """,
                    (emp_id, lt),
                )
            rows = cur.fetchall()
    except Exception as exc:
        logger.exception("DB error in get_leave_balance")
        return _err("unavailable", f"Database unavailable: {exc}")

    if not rows:
        return _err("not_found", f"No leave balances found for {emp_id}.")

    as_of = rows[0][3].isoformat()
    balances = []
    for r_type, entitled, used, _ in rows:
        ent_f = float(entitled)
        used_f = float(used)
        left_f = round(ent_f - used_f, 1)
        balances.append(
            {
                "leave_type": r_type,
                "entitled_days": int(ent_f) if ent_f.is_integer() else ent_f,
                "used_days": int(used_f) if used_f.is_integer() else used_f,
                "days_left": int(left_f) if left_f.is_integer() else left_f,
            }
        )
    return _ok({"employee_id": emp_id, "as_of": as_of, "balances": balances})


@mcp.tool()
def get_ticket_status(ticket_id: str, caller_id: str = "") -> str:
    """Return status of a support ticket owned by caller_id."""
    try:
        tid = int(str(ticket_id).strip().lstrip("#"))
    except ValueError:
        return _err("invalid_argument", f"Invalid ticket_id: {ticket_id}")

    try:
        with _connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT ticket_id, emp_id, category, status, subject, created_at
                FROM tickets
                WHERE ticket_id = %s
                """,
                (tid,),
            )
            row = cur.fetchone()
    except Exception as exc:
        logger.exception("DB error in get_ticket_status")
        return _err("unavailable", f"Database unavailable: {exc}")

    if not row:
        return _err("not_found", f"Ticket {tid} not found.")

    owner = row[1]
    if caller_id and owner != caller_id.strip().upper():
        return _err("identity_mismatch", "Ticket belongs to another employee.")

    return _ok(
        {
            "ticket_id": row[0],
            "category": row[2],
            "status": row[3],
            "subject": row[4],
            "created_at": row[5].isoformat(),
        }
    )


@mcp.tool()
def create_ticket(
    category: str,
    subject: str,
    body: str,
    caller_id: str = "",
    idempotency_key: str = "",
) -> str:
    """Create a support ticket for caller_id. Idempotent on idempotency_key."""
    cat = (category or "").strip().lower()
    subj = (subject or "").strip()
    bdy = (body or "").strip()
    emp_id = (caller_id or "").strip().upper()
    idem = (idempotency_key or "").strip() or None

    if not _EMP_ID_RE.match(emp_id):
        return _err("invalid_argument", "Missing or invalid caller_id.")
    if cat not in _VALID_CATEGORIES:
        return _err("invalid_argument", f"category must be one of {sorted(_VALID_CATEGORIES)}")
    if not (3 <= len(subj) <= 120):
        return _err("invalid_argument", "subject must be between 3 and 120 characters.")
    if not (3 <= len(bdy) <= 2000):
        return _err("invalid_argument", "body must be between 3 and 2000 characters.")

    try:
        with _connect() as conn, conn.cursor() as cur:
            if idem:
                cur.execute(
                    """
                    SELECT ticket_id, status, created_at
                    FROM tickets
                    WHERE idempotency_key = %s
                    """,
                    (idem,),
                )
                existing = cur.fetchone()
                if existing:
                    return _ok(
                        {
                            "ticket_id": existing[0],
                            "status": existing[1],
                            "created_at": existing[2].isoformat(),
                            "message": f"Ticket #{existing[0]} already created for this request.",
                        }
                    )

            cur.execute(
                """
                INSERT INTO tickets (emp_id, category, subject, body, idempotency_key)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING ticket_id, status, created_at
                """,
                (emp_id, cat, subj, bdy, idem),
            )
            created = cur.fetchone()
            conn.commit()
    except Exception as exc:
        logger.exception("DB error in create_ticket")
        return _err("unavailable", f"Database unavailable: {exc}")

    return _ok(
        {
            "ticket_id": created[0],
            "status": created[1],
            "created_at": created[2].isoformat(),
            "message": f"Ticket #{created[0]} created successfully.",
        }
    )


@mcp.tool()
def search_policy(query: str, top_k: int = 4) -> str:
    """Vector search over HR/IT policy chunks in Postgres pgvector."""
    q = (query or "").strip()
    if not q:
        return _err("invalid_argument", "query must not be empty.")
    k = max(1, min(int(top_k), 8))
    try:
        results = search_policy_chunks(query=q, top_k=k)
    except Exception as exc:
        logger.exception("Search error in search_policy")
        return _err("unavailable", f"Policy search unavailable: {exc}")

    return _ok({"results": results, "count": len(results)})


if __name__ == "__main__":
    mcp.run(transport="stdio")
