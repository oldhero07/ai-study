"""Discover and invoke real MCP tools over a private stdio connection."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from helpdesk.mcp_tools.settings import MCPSettings

ROOT = Path(__file__).resolve().parents[2]


async def get_leave_balance(
    principal: str, employee_id: str, leave_type: str = "annual",
    settings: MCPSettings | None = None,
) -> dict:
    settings = settings or MCPSettings()
    # This principal is trusted application context, never a model argument.
    # The local CLI is only a synthetic demo identity simulator, not real auth.
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "helpdesk.mcp_tools.server"],
        cwd=str(ROOT),
        env={
            "HELPDESK_MCP_PRINCIPAL": principal,
            "HELPDESK_MCP_DSN": settings.mcp_database_url.get_secret_value(),
        },
        keep_alive=False,
    )
    async with Client(transport, timeout=15) as client:
        tools = await client.list_tools()
        if "get_leave_balance" not in {tool.name for tool in tools}:
            raise RuntimeError("Required MCP tool not exposed")
        result = await client.call_tool(
            "get_leave_balance", {"employee_id": employee_id, "leave_type": leave_type}
        )
        if not isinstance(result.data, dict):
            raise RuntimeError("Unexpected MCP response")
        return result.data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--caller", required=True, help="Synthetic demo principal, not real authentication")
    parser.add_argument("--employee", required=True)
    parser.add_argument("--leave-type", choices=["annual", "sick", "all"], default="annual")
    args = parser.parse_args()
    result = asyncio.run(get_leave_balance(args.caller, args.employee, args.leave_type))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
