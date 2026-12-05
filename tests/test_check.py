from typing import Any

import pytest

from techlatam_agent import cli, mcpclient
from techlatam_agent.cli import run_flow
from techlatam_agent.servers.techlatam import TechLatam
from tests.conftest import FAKE_KEY, FAKE_TOKEN, in_memory
from tests.fake_server import FakeTechLatam
from tests.helpers import Console, Script, args, context
from tests.synthetic import REPLY


@pytest.mark.anyio
@pytest.mark.parametrize("provider", ["openai", "anthropic"])
async def test_check_lists_tools_and_pings_the_model(fake: FakeTechLatam, provider: str) -> None:
    console = Console()
    script = Script(provider, [REPLY[provider](text="OK", usage=(12, 1))])
    async with in_memory(fake) as client:
        code = await run_flow(context(TechLatam(client), script, console), args("check"))
    assert code == 0
    assert "5 tools: get_job, get_profile, list_new_jobs, set_profile, update_job_status" in console.text
    assert "Model: OK" in console.text and "12 in / 1 out" in console.text
    assert not fake.writes()


@pytest.mark.anyio
@pytest.mark.parametrize(("status", "message"), [(401, "refused the API key"), (404, "no model named")])
async def test_check_names_a_bad_key_or_model(
    fake: FakeTechLatam, status: int, message: str, capsys: pytest.CaptureFixture[str]
) -> None:
    script = Script("anthropic", [{"type": "error", "error": {"type": "x", "message": "x"}}], status=status)
    async with in_memory(fake) as client:
        code = await run_flow(context(TechLatam(client), script, Console()), args("check"))
    err = capsys.readouterr().err
    assert code == 1 and message in err and FAKE_KEY not in err


def test_missing_token_is_named(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.delenv("TECHLATAM_TOKEN")
    assert cli.main(["check"]) == 1
    assert "TECHLATAM_TOKEN is not set" in capsys.readouterr().err


class _Response:
    status_code = 401


class _HTTPError(Exception):
    response: Any = _Response()


def test_refused_token_and_unreachable_server_messages() -> None:
    wrapped = ExceptionGroup("x", [RuntimeError("y")])
    wrapped.exceptions[0].__cause__ = _HTTPError()
    refused = mcpclient._describe("http://x/mcp", wrapped)
    assert "refused the token (HTTP 401)" in refused and FAKE_TOKEN not in refused
    assert "Can't connect" in mcpclient._describe("http://x/mcp", OSError("no route"))


def test_unreachable_server_is_an_error_not_a_crash(capsys: pytest.CaptureFixture[str]) -> None:
    # The socket guard refuses every connection, which is what an unreachable server looks like.
    assert cli.main(["check"]) == 1
    assert "Job server:" in capsys.readouterr().err
