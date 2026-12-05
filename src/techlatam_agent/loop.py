"""The model loop: one output tool, a budget check before every call, a few turns to get a valid answer.

The model is offered exactly one tool, whose schema the code supplies. It is never given a job-server tool, so
it cannot change anything on the server (docs/ARCHITECTURE.md §3)."""

import json
from dataclasses import dataclass, field
from typing import Any

import jsonschema

from techlatam_agent.budget import Budget
from techlatam_agent.config import Config
from techlatam_agent.model import Message, Model, ToolCall, ToolSpec


@dataclass
class Outcome:
    arguments: dict[str, Any] | None  # None: no valid answer within max_turns
    turns: int
    problems: list[str] = field(default_factory=list)

    @property
    def first_try(self) -> bool:
        return self.arguments is not None and self.turns == 1


async def run(model: Model, budget: Budget, system: str, user: str, tool: ToolSpec, cfg: Config) -> Outcome:
    """Asks until the model calls `tool` with valid arguments, for up to `cfg.max_turns` turns.
    Raises LimitReachedError before a call that could pass the spending limit."""
    max_turns, max_tokens = cfg.max_turns, cfg.max_tokens
    messages = [Message("user", user)]
    validator = jsonschema.Draft202012Validator(tool.input_schema)
    problems: list[str] = []
    fixed_chars = len(system) + len(json.dumps(tool.input_schema)) + len(tool.description)
    for turn in range(1, max_turns + 1):
        budget.check(fixed_chars + sum(_chars(m) for m in messages), max_tokens, model.tool_overhead_tokens)
        reply = await model.complete(system, messages, [tool], max_tokens)
        budget.add(reply.usage)
        messages.append(reply.message)
        problem, arguments = _check(reply.message, tool, validator)
        if problem is None:
            return Outcome(arguments, turn, problems)
        problems.append(problem)
        messages += _feedback(reply.message.tool_calls, tool, problem)
    return Outcome(None, max_turns, problems)


def _check(
    message: Message, tool: ToolSpec, validator: jsonschema.Draft202012Validator
) -> tuple[str | None, dict[str, Any]]:
    if not message.tool_calls:
        return "answered without calling a tool", {}
    for call in message.tool_calls:
        if call.name != tool.name:
            return f"called a tool it was not given: {call.name[:60]}", {}
    arguments = message.tool_calls[0].arguments
    error = jsonschema.exceptions.best_match(validator.iter_errors(arguments))
    if error is not None:
        where = "/".join(str(p) for p in error.absolute_path) or "(root)"
        return f"invalid {tool.name} arguments at {where}: {error.message[:200]}", {}
    return None, arguments


def _feedback(calls: tuple[ToolCall, ...], tool: ToolSpec, problem: str) -> list[Message]:
    text = f"That answer was not accepted: {problem}. Answer only by calling the {tool.name} tool with valid arguments."
    if not calls:
        return [Message("user", text)]
    return [Message("tool", text, tool_call_id=c.id, tool_name=c.name, is_error=True) for c in calls]


def _chars(m: Message) -> int:
    return len(m.text) + sum(len(json.dumps(c.arguments)) for c in m.tool_calls) + len(json.dumps(m.raw or ""))
