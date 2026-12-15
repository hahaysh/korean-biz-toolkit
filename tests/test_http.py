"""Streamable HTTP transport plus the /health endpoint."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

from .conftest import free_port, wait_for_port

PROJECT = Path(__file__).resolve().parents[1]


@pytest.fixture
def http_server():
    port = free_port()
    env = {
        **os.environ,
        "PYTHONPATH": str(PROJECT / "src"),
        "MCP_TRANSPORT": "http",
        "PORT": str(port),
        "HOST": "127.0.0.1",
        "LOG_LEVEL": "WARNING",
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "korean_biz_toolkit.server"],
        cwd=str(PROJECT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        assert wait_for_port(port, timeout=30), proc.stderr.read().decode() if proc.stderr else ""
        yield port
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover
            proc.kill()


def test_health_endpoint(http_server: int) -> None:
    for _ in range(50):
        try:
            response = httpx.get(f"http://127.0.0.1:{http_server}/health", timeout=2)
            break
        except httpx.HTTPError:  # pragma: no cover - startup race
            time.sleep(0.2)
    else:  # pragma: no cover
        pytest.fail("health endpoint never answered")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["endpoint"] == "/mcp"
    assert body["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_http_roundtrip(http_server: int) -> None:
    url = f"http://127.0.0.1:{http_server}/mcp"
    async with streamable_http_client(url) as (read, write), ClientSession(read, write) as client:
        await client.initialize()
        tools = await client.list_tools()
        assert len(tools.tools) == 7

        holidays = await client.call_tool("kr_holidays", {"year": 2027})
        assert not holidays.is_error
        payload = json.loads(holidays.content[0].text)
        assert payload["count"] == 24

        amount = await client.call_tool("kr_format_amount", {"amount": 12345678})
        assert json.loads(amount.content[0].text)["korean_check"].startswith("일금 일천이백삼십사만")

        for _ in range(2):  # stateless HTTP: repeated calls must each work
            again = await client.call_tool("kr_vat", {"amount": 1100000, "mode": "from_total"})
            assert json.loads(again.content[0].text)["supply_amount"] == 1000000
