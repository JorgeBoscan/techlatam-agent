"""Both adapters, through their real SDKs, against responses shaped like each provider's API."""

from pathlib import Path
from typing import Any

import httpx2
import pytest

from techlatam_agent.model import Message, ModelError, ToolCall, ToolSpec
from techlatam_agent.model.anthropic import AnthropicModel
from techlatam_agent.model.openai import OpenAICompatibleModel
from techlatam_agent.model.recording import Cassette
from tests.conftest import FAKE_KEY
from tests.synthetic import REPLY, body

TOOL = ToolSpec("record_fit", "Record the fit note.", {"type": "object", "properties": {"fit": {"type": "string"}}})


def make(provider: str, transport: Any) -> AnthropicModel | OpenAICompatibleModel:
    if provider == "anthropic":
        return AnthropicModel("claude-sonnet-5-5", FAKE_KEY, effort="low", transport=transport)
    return OpenAICompatibleModel("qwen3:4b", "http://localhost:11434/v1", FAKE_KEY, transport=transport)


def serving(provider: str, payloads: list[dict[str, Any]], status: int = 200, seen: list[Any] | None = None) -> Any:
    answers = iter(payloads)

    def handler(request: Any) -> Any:
        if seen is not None:
            seen.append(request)
        return httpx2.Response(status, json=next(answers, {}))

    return httpx2.MockTransport(handler)


@pytest.mark.anyio
@pytest.mark.parametrize("provider", ["anthropic", "openai"])
async def test_tool_call_and_usage_are_parsed(provider: str) -> None:
    seen: list[Any] = []
    reply_json = REPLY[provider]("record_fit", {"fit": "good"}, usage=(1200, 80))
    model = make(provider, serving(provider, [reply_json], seen=seen))
    reply = await model.complete("system text", [Message("user", "job data")], [TOOL], 512)
    assert reply.message.tool_calls[0].name == "record_fit"
    assert reply.message.tool_calls[0].arguments == {"fit": "good"}
    assert (reply.usage.input_tokens, reply.usage.output_tokens) == (1200, 80)
    sent = body(seen[0])
    assert "system text" in str(sent)
    assert "record_fit" in str(sent)


@pytest.mark.anyio
async def test_anthropic_request_shape() -> None:
    seen: list[Any] = []
    model = make("anthropic", serving("anthropic", [REPLY["anthropic"](text="OK")], seen=seen))
    history = [
        Message("user", "u"),
        Message("assistant", tool_calls=(ToolCall("toolu_01", "record_fit", {}),)),
        Message("tool", "bad arguments", tool_call_id="toolu_01", tool_name="record_fit", is_error=True),
    ]
    await model.complete("sys", history, [TOOL], 256)
    sent = body(seen[0])
    assert sent["system"] == "sys"
    assert sent["tool_choice"] == {"type": "auto"}
    assert sent["output_config"] == {"effort": "low"}
    assert sent["messages"][2]["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "toolu_01",
        "content": "bad arguments",
        "is_error": True,
    }
    assert FAKE_KEY in (seen[0].headers.get("x-api-key", "") + seen[0].headers.get("authorization", ""))


@pytest.mark.anyio
async def test_openai_request_shape() -> None:
    seen: list[Any] = []
    model = make("openai", serving("openai", [REPLY["openai"](text="OK")], seen=seen))
    history = [
        Message("user", "u"),
        Message("assistant", tool_calls=(ToolCall("call_01", "record_fit", {"fit": 1}),)),
        Message("tool", "bad arguments", tool_call_id="call_01", tool_name="record_fit", is_error=True),
    ]
    await model.complete("sys", history, [TOOL], 256)
    sent = body(seen[0])
    assert str(seen[0].url).startswith("http://localhost:11434/v1/chat/completions")
    assert sent["messages"][0] == {"role": "system", "content": "sys"}
    assert sent["max_tokens"] == 256 and sent["tool_choice"] == "auto"
    assert sent["tools"][0]["function"]["name"] == "record_fit"
    assert sent["messages"][2]["tool_calls"][0]["function"]["arguments"] == '{"fit": 1}'
    assert sent["messages"][3] == {"role": "tool", "tool_call_id": "call_01", "content": "bad arguments"}


@pytest.mark.anyio
async def test_openai_unparseable_arguments_are_kept_for_the_loop() -> None:
    reply = REPLY["openai"]("record_fit")
    reply["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = "{not json"
    model = make("openai", serving("openai", [reply]))
    got = await model.complete("s", [Message("user", "u")], [TOOL], 16)
    assert got.message.tool_calls[0].arguments == {"_unparsed_arguments": "{not json"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("provider", "status", "message"),
    [
        ("anthropic", 401, "refused the API key"),
        ("anthropic", 404, "no model named"),
        ("anthropic", 500, "HTTP 500"),
        ("openai", 401, "refused the API key"),
        ("openai", 404, "no model named"),
    ],
)
async def test_errors_name_the_problem_without_the_key(provider: str, status: int, message: str) -> None:
    model = make(provider, serving(provider, [{"error": {"type": "x", "message": "x"}}], status=status))
    with pytest.raises(ModelError, match=message) as err:
        await model.complete("s", [Message("user", "u")], [], 16)
    assert FAKE_KEY not in str(err.value)


@pytest.mark.anyio
@pytest.mark.parametrize("provider", ["anthropic", "openai"])
async def test_record_then_replay(provider: str, tmp_path: Path) -> None:
    path = tmp_path / "c.json"
    lib = httpx2
    recorder = Cassette(path, record=True, real=serving(provider, [REPLY[provider](text="OK")]))
    model = make(provider, recorder.transport(lib))
    first = await model.complete("s", [Message("user", "u")], [], 16)
    recorder.save()
    assert FAKE_KEY not in path.read_text()

    replay = Cassette(path)
    again = await make(provider, replay.transport(lib)).complete("s", [Message("user", "u")], [], 16)
    assert again.message.text == first.message.text == "OK"

    changed = Cassette(path)
    with pytest.raises(ModelError):  # the SDK wraps transport errors; the cassette keeps the real cause
        await make(provider, changed.transport(lib)).complete("s", [Message("user", "CHANGED")], [], 16)
    assert changed.failure is not None
    assert "differs from the recording" in changed.failure


@pytest.mark.anyio
@pytest.mark.parametrize("effort", ["low", None])
async def test_openai_compatible_sends_reasoning_effort_only_when_set(effort: str | None) -> None:
    sent: list[dict[str, Any]] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(body(request))
        return httpx2.Response(200, json=REPLY["openai"](text="OK"))

    model = OpenAICompatibleModel(
        "m", "http://localhost:1/v1", None, effort=effort, transport=httpx2.MockTransport(handler)
    )
    await model.complete("sys", [], [], 16)
    assert sent[0].get("reasoning_effort") == effort
