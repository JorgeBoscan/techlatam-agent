"""Connects to an MCP server over Streamable HTTP with a bearer token. The only network code outside model/*."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from techlatam_agent.servers import ServerError

TIMEOUT_S = 30


@asynccontextmanager
async def connect(url: str, token: str) -> AsyncIterator[Client]:
    """An MCP client session for `url`. Connection and auth failures become a ServerError that names the cause."""
    headers = {"Authorization": f"Bearer {token}"}
    async with httpx2.AsyncClient(headers=headers, timeout=TIMEOUT_S) as http:
        client = Client(streamable_http_client(url, http_client=http))
        try:
            await client.__aenter__()
        except Exception as err:
            raise ServerError(_describe(url, err)) from None
        try:
            yield client
        finally:
            await client.__aexit__(None, None, None)


def _describe(url: str, err: BaseException) -> str:
    status = _status(err)
    if status in (401, 403):
        return f"The job server at {url} refused the token (HTTP {status}). Check TECHLATAM_TOKEN."
    if status is not None:
        return f"The job server at {url} answered with HTTP {status}."
    return f"Can't connect to the job server at {url}. Check server.url and your connection."


def _status(err: BaseException) -> int | None:
    """Finds an HTTP status anywhere in an exception, its causes, or an exception group."""
    seen: list[BaseException] = [err]
    while seen:
        e = seen.pop()
        response: Any = getattr(e, "response", None)
        if isinstance(getattr(response, "status_code", None), int):
            return int(response.status_code)
        seen += [x for x in (e.__cause__, e.__context__) if x is not None]
        seen += list(getattr(e, "exceptions", ()))
    return None
