"""Anthropic adapter. The only module that imports the anthropic SDK."""

from collections.abc import Sequence
from typing import Any

import anthropic
import httpx2

from techlatam_agent.model import Message, ModelError, Reply, ToolCall, ToolSpec, Usage


class AnthropicModel:
    provider = "anthropic"
    tool_overhead_tokens = 346  # Anthropic's tool-use system prompt with tool_choice "auto" (pricing docs)

    def __init__(self, name: str, api_key: str, *, effort: str | None = None, transport: Any = None) -> None:
        self.name = name
        self._effort = effort
        http = httpx2.AsyncClient(transport=transport, timeout=120) if transport is not None else None
        self._client = anthropic.AsyncAnthropic(api_key=api_key, http_client=http, max_retries=0 if http else 2)

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec], max_tokens: int
    ) -> Reply:
        kwargs: dict[str, Any] = {
            "model": self.name,
            "max_tokens": max_tokens,
            "system": system,
            "messages": [_to_wire(m) for m in messages],
            "tools": [{"name": t.name, "description": t.description, "input_schema": t.input_schema} for t in tools],
            "tool_choice": {"type": "auto"},  # forced tool choice is rejected by current models
        }
        if self._effort:
            kwargs["output_config"] = {"effort": self._effort}
        try:
            resp = await self._client.messages.create(**kwargs)
        except anthropic.AuthenticationError:
            raise ModelError("Anthropic refused the API key (ANTHROPIC_API_KEY).") from None
        except anthropic.NotFoundError:
            raise ModelError(f"Anthropic has no model named {self.name!r}.") from None
        except anthropic.APIStatusError as err:
            raise ModelError(f"Anthropic answered with HTTP {err.status_code}.") from None
        except anthropic.APIConnectionError:
            raise ModelError("Can't reach Anthropic's API.") from None
        return _from_wire(resp)


def _to_wire(m: Message) -> dict[str, Any]:
    if m.role == "tool":
        result = {"type": "tool_result", "tool_use_id": m.tool_call_id, "content": m.text, "is_error": m.is_error}
        return {"role": "user", "content": [result]}
    if m.role == "assistant":
        if m.raw is not None:
            return {"role": "assistant", "content": m.raw}
        blocks: list[dict[str, Any]] = [{"type": "text", "text": m.text}] if m.text else []
        blocks += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.arguments} for c in m.tool_calls]
        return {"role": "assistant", "content": blocks}
    return {"role": "user", "content": m.text}


def _from_wire(resp: Any) -> Reply:
    text = "".join(b.text for b in resp.content if b.type == "text")
    calls = tuple(
        ToolCall(b.id, b.name, b.input if isinstance(b.input, dict) else {})
        for b in resp.content
        if b.type == "tool_use"
    )
    raw = [b.model_dump(exclude_none=True) for b in resp.content]
    usage = Usage(resp.usage.input_tokens, resp.usage.output_tokens)
    return Reply(Message("assistant", text=text, tool_calls=calls, raw=raw), usage)
