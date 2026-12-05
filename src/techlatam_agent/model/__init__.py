"""The provider-neutral model interface. The agent's core depends only on this module (constitution VIII)."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol


class ModelError(Exception):
    """A model call failed. The message is safe to show: it never holds a key or a prompt."""


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    # For role "tool": which call this answers, and whether it reports an error.
    tool_call_id: str = ""
    tool_name: str = ""
    is_error: bool = False
    # The provider's own content for an assistant turn, sent back unchanged on the next turn (e.g. thinking blocks).
    raw: Any = field(default=None, compare=False)


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Reply:
    message: Message
    usage: Usage


class Model(Protocol):
    provider: str
    name: str
    # Input tokens the provider adds to every call that offers tools (its own tool-use system prompt).
    tool_overhead_tokens: int

    async def complete(
        self, system: str, messages: Sequence[Message], tools: Sequence[ToolSpec], max_tokens: int
    ) -> Reply: ...
