"""Real stdio transport: launch the server the way an MCP client does."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

PROJECT = Path(__file__).resolve().parents[1]


@pytest.mark.asyncio
async def test_stdio_roundtrip() -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "korean_biz_toolkit.server"],
        cwd=str(PROJECT),
        env={**os.environ, "PYTHONPATH": str(PROJECT / "src")},
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert len(tools.tools) == 7

        vat = await client.call_tool(
            "kr_vat", {"amount": 1000000, "mode": "from_supply"}
        )
        assert not vat.is_error
        payload = json.loads(vat.content[0].text)
        assert payload["total"] == 1100000

        bad = await client.call_tool("kr_vat", {"amount": -5})
        assert bad.is_error
