import json
from typing import Any

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.tools import mcp_server


class FakeLLM:
    """Deterministic fake LLM for offline, zero-token pytest runs with call counter."""

    def __init__(self, script: list[AIMessage]) -> None:
        self._script = list(script)
        self.calls: int = 0
        self.seen_messages: list[list[Any]] = []

    def bind_tools(self, tools: list[Any]) -> "FakeLLM":
        return self

    async def ainvoke(self, messages: list[Any]) -> AIMessage:
        self.calls += 1
        self.seen_messages.append(list(messages))
        if self._script:
            return self._script.pop(0)
        return AIMessage(content="Done.")


async def direct_mcp_caller(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """Invoke the real MCP server tool functions directly against the live Postgres DB."""
    fn_map = {
        "get_employee_profile": mcp_server.get_employee_profile,
        "get_leave_balance": mcp_server.get_leave_balance,
        "get_ticket_status": mcp_server.get_ticket_status,
        "create_ticket": mcp_server.create_ticket,
        "search_policy": mcp_server.search_policy,
    }
    tool_obj = fn_map[tool_name]
    fn = tool_obj.fn if hasattr(tool_obj, "fn") else tool_obj
    raw = fn(**args)
    return json.loads(raw)


def zero_scorer(text: str) -> float:
    return 0.0


def high_scorer(text: str) -> float:
    return 0.95
