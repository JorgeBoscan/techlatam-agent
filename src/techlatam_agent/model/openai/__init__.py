"""Adapter for any OpenAI-compatible Chat Completions API: OpenAI, OpenRouter, Gemini, Groq, Mistral, LM Studio,
Ollama and others, chosen by base URL. The only module that imports the openai SDK."""

import json
from collections.abc import Sequence
from typing import Any

import httpx2
import openai

from techlatam_agent.model import Message, ModelError, Reply, ToolCall, ToolSpec, Usage

# Local servers accept any key; the SDK needs a non-empty one.
NO_KEY = "not-needed"


class OpenAICompatibleModel:
    provider = "openai"
    tool_overhead_tokens = 0  # not published for OpenAI-compatible servers

    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str | None,
        *,
        max_tokens_param: str = "max_tokens",
        effort: str | None = None,
        transport: Any = None,
    ) -> None:
        self.name = name
        self._effort = effort
        self._base_url = base_url
        self._api_key = api_key
        self._max_tokens_param = max_tokens_param
        http = httpx2.AsyncClient(transport=transport, timeout=600) if transport is not None else None
        self._client = openai.AsyncOpenAI(
            api_key=api_key or NO_KEY, base_url=base_url, http_client=http, max_retries=0 if http else 2
        )

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec], max_tokens: int
    ) -> Reply:
        kwargs: dict[str, Any] = {
            "model": self.name,
            "messages": [{"role": "system", "content": system}, *(_to_wire(m) for m in messages)],
            self._max_tokens_param: max_tokens,
        }
        if self._effort:
            kwargs["reasoning_effort"] = self._effort
        if tools:
            kwargs["tools"] = [
                {
                    "type": "function",
                    "function": {"name": t.name, "description": t.description, "parameters": t.input_schema},
                }
                for t in tools
            ]
            kwargs["tool_choice"] = "auto"
        try:
            resp = await self._client.chat.completions.create(**kwargs)
        except openai.AuthenticationError:
            raise ModelError(f"The model API at {self._base_url} refused the API key.") from None
        except openai.NotFoundError:
            raise ModelError(f"The model API at {self._base_url} has no model named {self.name!r}.") from None
        except openai.APIStatusError as err:
            detail = " ".join(str(err.message).split())[:200]  # the provider's own reason
            if self._api_key:
                detail = detail.replace(self._api_key, "[key]")  # in case a server echoes the request back
            raise ModelError(f"{self._base_url} answered with HTTP {err.status_code}: {detail}") from None
        except openai.APIConnectionError:
            raise ModelError(f"Can't reach the model API at {self._base_url}. Is it running?") from None
        return _from_wire(resp)


def _to_wire(m: Message) -> dict[str, Any]:
    if m.role == "tool":
        return {"role": "tool", "tool_call_id": m.tool_call_id, "content": m.text}
    if m.role == "assistant":
        out: dict[str, Any] = {"role": "assistant", "content": m.text}  # Ollama refuses null content
        if m.tool_calls:
            out["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": json.dumps(c.arguments)}}
                for c in m.tool_calls
            ]
        return out
    return {"role": "user", "content": m.text}


def _arguments(raw: str | None) -> dict[str, Any]:
    """Tool arguments arrive as a JSON string. Anything else becomes an argument the loop reports as invalid."""
    try:
        parsed = json.loads(raw or "{}")
    except ValueError:
        return {"_unparsed_arguments": (raw or "")[:200]}
    return parsed if isinstance(parsed, dict) else {"_unparsed_arguments": str(parsed)[:200]}


def _from_wire(resp: Any) -> Reply:
    if not resp.choices:
        raise ModelError("The model API answered with no choices.")
    msg = resp.choices[0].message
    calls = tuple(
        ToolCall(c.id or f"call_{i}", c.function.name, _arguments(c.function.arguments))
        for i, c in enumerate(msg.tool_calls or ())
        if getattr(c, "function", None) is not None
    )
    usage = Usage(
        getattr(resp.usage, "prompt_tokens", 0) or 0,
        getattr(resp.usage, "completion_tokens", 0) or 0,
    )
    return Reply(Message("assistant", text=msg.content or "", tool_calls=calls), usage)
