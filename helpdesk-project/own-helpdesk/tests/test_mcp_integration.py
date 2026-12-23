"""Opt-in live tests: run setup_db first and set RUN_MCP_INTEGRATION=1."""

import os

import psycopg
import pytest

from helpdesk.mcp_tools.client import get_leave_balance
from helpdesk.mcp_tools.settings import MCPSettings

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_MCP_INTEGRATION") != "1",
    reason="Requires the initialized local demo database and MCP subprocesses",
)


@pytest.mark.asyncio
@pytest.mark.parametrize("caller,target,expected_days", [
    ("E202", "E202", 12.0),
    ("E202", "E203", None),
    ("E201", "E203", 5.0),
    ("E301", "E203", None),
    ("E202", "E999", None),
])
async def test_real_mcp_authorization(caller, target, expected_days):
    result = await get_leave_balance(caller, target)
    if expected_days is None:
        assert result["status"] == "not_available"
        assert "balances" not in result
    else:
        assert result["status"] == "ok"
        assert result["balances"][0]["days_left"] == expected_days


def test_runtime_role_cannot_select_employee_table():
    settings = MCPSettings()
    with psycopg.connect(settings.mcp_database_url.get_secret_value()) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM public.employees")
        conn.rollback()


def test_policy_reader_cannot_access_employee_records_or_modify_policies():
    settings = MCPSettings()
    with psycopg.connect(settings.rag_database_url.get_secret_value()) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.policy_chunks")
            assert cur.fetchone()[0] >= 8
        for statement in ["SELECT * FROM public.employees", "UPDATE public.policy_chunks SET content=content"]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with conn.cursor() as cur:
                    cur.execute(statement)
            conn.rollback()
