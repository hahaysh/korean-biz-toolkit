"""Shared helpers for the test suite."""

from __future__ import annotations

import socket
import time
from contextlib import asynccontextmanager

import anyio
import pytest
from mcp.client._memory import create_client_server_memory_streams
from mcp.client.session import ClientSession

from korean_biz_toolkit.server import mcp


@asynccontextmanager
async def connected_client():
    """An MCP client session wired to the real server object, in memory."""
    async with create_client_server_memory_streams() as (client_streams, server_streams):
        low = mcp._lowlevel_server
        async with ClientSession(*client_streams) as client, anyio.create_task_group() as tg:
            tg.start_soon(
                low.run,
                server_streams[0],
                server_streams[1],
                low.create_initialization_options(),
            )
            try:
                await client.initialize()
                yield client
            finally:
                tg.cancel_scope.cancel()


@pytest.fixture
def anyio_backend():
    return "asyncio"


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_port(port: int, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        with socket.socket() as sock:
            sock.settimeout(0.25)
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.1)
    return False
