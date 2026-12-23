"""Private stdio MCP server. One subprocess per trusted demo principal."""

import os
import re
from typing import Literal

import psycopg
from fastmcp import FastMCP

mcp = FastMCP("employee-records")
EmployeeID = re.compile(r"^E[0-9]{3}$")
LeaveType = Literal["annual", "sick", "all"]


def lookup_leave(principal: str, employee_id: str, leave_type: LeaveType, dsn: str) -> dict:
    """Only approved, fixed SQL; DB computes remaining leave."""
    if not EmployeeID.fullmatch(principal) or not EmployeeID.fullmatch(employee_id):
        return {"status": "invalid_argument"}
    if leave_type not in ("annual", "sick", "all"):
        return {"status": "invalid_argument"}

    with psycopg.connect(dsn, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM public.read_leave_for_principal(%s, %s, %s)",
                (principal, employee_id, leave_type),
            )
            rows = cur.fetchall()

    if not rows:
        # Don't reveal whether an unauthorized target exists.
        return {"status": "not_available", "message": "No authorized leave record is available."}

    return {
        "status": "ok",
        "employee_id": employee_id,
        "balances": [
            {"leave_type": kind, "allocation": float(allocation), "used": float(used),
             "days_left": float(left), "as_of": as_of.isoformat()}
            for kind, allocation, used, left, as_of in rows
        ],
    }


@mcp.tool
def get_leave_balance(employee_id: str, leave_type: LeaveType = "annual") -> dict:
    """Retrieve the requested employee's authorized leave balance."""
    # No caller_id argument exists in the tool schema. The trusted host binds
    # it when it starts this private, non-network-exposed subprocess.
    principal = os.environ["HELPDESK_MCP_PRINCIPAL"]
    dsn = os.environ["HELPDESK_MCP_DSN"]
    try:
        return lookup_leave(principal, employee_id.strip().upper(), leave_type, dsn)
    except psycopg.Error:
        return {"status": "unavailable", "message": "Employee database temporarily unavailable."}


if __name__ == "__main__":
    # Never write debugging prints to stdout with stdio MCP.
    mcp.run(transport="stdio", show_banner=False)
