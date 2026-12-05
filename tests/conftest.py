"""Shared test setup. Tests never touch the network: any socket connect fails the test (constitution I)."""

import socket
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from mcp import Client

from tests.fake_server import FakeTechLatam

FAKE_TOKEN = "tl-pat-FAKE-0123456789"
FAKE_KEY = "sk-ant-FAKE-0123456789"


class NetworkBlockedError(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise NetworkBlockedError("tests must not open network connections")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    yield


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Fake secrets only, and no user config file."""
    for var in ("TECHLATAM_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "TECHLATAM_AGENT_CONFIG", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("TECHLATAM_TOKEN", FAKE_TOKEN)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_KEY)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))


@pytest.fixture
def fake() -> FakeTechLatam:
    return FakeTechLatam(profile={"schema": "profile.v1", "skills": [{"name": "Python", "years": 7}]})


@asynccontextmanager
async def in_memory(fake: FakeTechLatam) -> AsyncIterator[Client]:
    async with Client(fake.server()) as client:
        yield client


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
