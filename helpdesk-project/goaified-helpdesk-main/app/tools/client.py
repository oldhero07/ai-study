import asyncio
import json
import logging
import os
import sys
from contextlib import AsyncExitStack
from typing import Any

from langchain_mcp_adapters.tools import load_mcp_tools
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger(__name__)


class MCPClientManager:
    """Manages a persistent stdio connection to app.tools.mcp_server."""

    def __init__(self) -> None:
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None
        self._tools_by_name: dict[str, Any] = {}
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        async with self._lock:
            if self._session is not None:
                return
            env = dict(os.environ)
            server_params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "app.tools.mcp_server"],
                env=env,
            )
            stack = AsyncExitStack()
            read_stream, write_stream = await stack.enter_async_context(stdio_client(server_params))
            session = await stack.enter_async_context(ClientSession(read_stream, write_stream))
            await session.initialize()
            lc_tools = await load_mcp_tools(session)
            self._stack = stack
            self._session = session
            self._tools_by_name = {t.name: t for t in lc_tools}
            logger.info("MCP stdio client connected; loaded tools: %s", sorted(self._tools_by_name))

    async def stop(self) -> None:
        async with self._lock:
            if self._stack is not None:
                await self._stack.aclose()
            self._stack = None
            self._session = None
            self._tools_by_name = {}

    async def call_tool(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if self._session is None:
            await self.start()
        assert self._session is not None
        tool = self._tools_by_name.get(tool_name)
        if tool is None:
            return {"error": {"code": "unknown_tool", "message": f"Unknown tool: {tool_name}"}}

        raw = await tool.ainvoke(arguments)
        return self._parse_result(raw)

    @staticmethod
    def _parse_result(raw: Any) -> dict[str, Any]:
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, list) and raw:
            first = raw[0]
            if isinstance(first, dict) and "text" in first:
                raw = first["text"]
            else:
                raw = str(first)
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
                return {"result": parsed}
            except json.JSONDecodeError:
                return {"result": raw}
        return {"result": raw}


_mcp_manager: MCPClientManager | None = None


def get_mcp_manager() -> MCPClientManager:
    global _mcp_manager
    if _mcp_manager is None:
        _mcp_manager = MCPClientManager()
    return _mcp_manager
