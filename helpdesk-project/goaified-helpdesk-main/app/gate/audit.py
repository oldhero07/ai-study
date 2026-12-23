import json
import logging
from typing import Any

import psycopg

from app.config import get_settings

logger = logging.getLogger(__name__)


def log_audit_row(
    *,
    request_id: str,
    employee_id: str | None,
    channel: str,
    stage: str,
    decision: str,
    code: str,
    reason: str,
    tool_name: str | None = None,
    tool_args: dict[str, Any] | None = None,
    latency_ms: int = 0,
    db_url: str | None = None,
) -> None:
    settings = get_settings()
    conn_url = db_url or settings.database_url
    try:
        with psycopg.connect(conn_url) as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit_log
                    (request_id, employee_id, channel, stage, tool_name, tool_args, decision, code, reason, latency_ms)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s)
                """,
                (
                    request_id,
                    employee_id,
                    channel,
                    stage,
                    tool_name,
                    json.dumps(tool_args) if tool_args is not None else None,
                    decision,
                    code,
                    reason,
                    int(latency_ms),
                ),
            )
            conn.commit()
    except Exception:
        logger.exception("Failed to write audit_log row (request_id=%s, stage=%s)", request_id, stage)
        raise


def fetch_audit_rows(request_id: str, db_url: str | None = None) -> list[dict[str, Any]]:
    settings = get_settings()
    conn_url = db_url or settings.database_url
    with psycopg.connect(conn_url) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT ts, stage, tool_name, tool_args, decision, code, reason, latency_ms
            FROM audit_log
            WHERE request_id = %s
            ORDER BY id ASC
            """,
            (request_id,),
        )
        rows = cur.fetchall()

    return [
        {
            "ts": r[0].isoformat(),
            "stage": r[1],
            "tool_name": r[2],
            "tool_args": r[3],
            "decision": r[4],
            "code": r[5],
            "reason": r[6],
            "latency_ms": r[7],
        }
        for r in rows
    ]
