"""Builds a flow context on the in-memory server, with a model answering from scripted responses."""

import argparse
from collections.abc import Callable, Iterator
from typing import Any

import httpx2

from techlatam_agent import config
from techlatam_agent.config import Config
from techlatam_agent.flows import Context
from techlatam_agent.model import Model
from techlatam_agent.model.anthropic import AnthropicModel
from techlatam_agent.model.openai import OpenAICompatibleModel
from techlatam_agent.servers import JobServer
from tests.conftest import FAKE_KEY


class Script:
    """Answers model calls in order and keeps the requests, so tests can read what was sent."""

    def __init__(self, provider: str, replies: list[dict[str, Any]], status: int = 200) -> None:
        self.provider = provider
        self.replies: Iterator[dict[str, Any]] = iter(replies)
        self.status = status
        self.requests: list[Any] = []

    def model(self, cfg: Config) -> Model:
        def handler(request: Any) -> Any:
            self.requests.append(request)
            return httpx2.Response(self.status, json=next(self.replies))

        transport = httpx2.MockTransport(handler)
        if self.provider == "anthropic":
            return AnthropicModel(cfg.model, FAKE_KEY, transport=transport)
        return OpenAICompatibleModel(cfg.model, cfg.base_url, None, transport=transport)


def cfg(provider: str = "openai", **overrides: Any) -> Config:
    model = "claude-sonnet-5-5" if provider == "anthropic" else None
    base = config.load(None, {"provider": provider, "model": model})
    return Config(**{**base.__dict__, **overrides})


class Console:
    def __init__(self, answers: list[bool] | None = None, texts: list[str] | None = None) -> None:
        self.lines: list[str] = []
        self.questions: list[str] = []
        self.prompts: list[str] = []
        self.answers = iter(answers or [])
        self.texts = iter(texts or [])

    def say(self, line: str) -> None:
        self.lines.append(line)

    def ask(self, question: str) -> bool:
        self.questions.append(question)
        return next(self.answers, False)

    def ask_text(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return next(self.texts, "")

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def context(server: JobServer, script: Script, console: Console, conf: Config | None = None) -> Context:
    c = conf or cfg(script.provider)
    build: Callable[[], Model] = lambda: script.model(c)  # noqa: E731 - a one-line factory
    return Context(c, server, build, console.say, console.ask, console.ask_text)


def args(command: str, **kw: Any) -> argparse.Namespace:
    return argparse.Namespace(command=command, **kw)
