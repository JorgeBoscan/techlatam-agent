"""Synthetic model responses shaped to each provider's documented API (Anthropic Messages, OpenAI Chat Completions)."""

import json
from typing import Any


def anthropic_reply(
    tool: str | None = None, args: dict[str, Any] | None = None, text: str = "", usage: tuple[int, int] = (1000, 100)
) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"type": "text", "text": text}] if text else []
    if tool:
        content.append({"type": "tool_use", "id": "toolu_01", "name": tool, "input": args or {}})
    return {
        "id": "msg_01",
        "type": "message",
        "role": "assistant",
        "model": "claude-sonnet-5-5",
        "content": content,
        "stop_reason": "tool_use" if tool else "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": usage[0], "output_tokens": usage[1]},
    }


def openai_reply(
    tool: str | None = None, args: dict[str, Any] | None = None, text: str = "", usage: tuple[int, int] = (1000, 100)
) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": text or None}
    if tool:
        call = {"id": "call_01", "type": "function", "function": {"name": tool, "arguments": json.dumps(args or {})}}
        message["tool_calls"] = [call]
    return {
        "id": "chatcmpl-01",
        "object": "chat.completion",
        "created": 1764936000,
        "model": "qwen3:4b",
        "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if tool else "stop"}],
        "usage": {"prompt_tokens": usage[0], "completion_tokens": usage[1], "total_tokens": sum(usage)},
    }


# A fit note with one claim quoted from the test CV and one that isn't (shown as [confirm]).
FIT: dict[str, Any] = {
    "fit": "Good match for the Python backend work.",
    "met": [
        {"requirement": "Python experience", "evidence": "Python (7 years)"},
        {"requirement": "Event-driven systems", "evidence": "Kafka streaming at scale"},
    ],
    "missing": ["Kubernetes"],
    "questions": ["Is the on-call rotation paid?"],
}
PROFILE: dict[str, Any] = {
    "schema": "profile.v1",
    "target_titles": ["Backend Engineer"],
    "seniority": "senior",
    "years_experience": 7,
    "skills": [{"name": "Python", "years": 7}, {"name": "PostgreSQL", "years": 6}, {"name": "AWS", "years": 4}],
    "languages": [{"code": "es", "level": "native"}, {"code": "en", "level": "C1"}],
}

REPLY = {"anthropic": anthropic_reply, "openai": openai_reply}


def body(request: Any) -> Any:
    return json.loads(request.content)
