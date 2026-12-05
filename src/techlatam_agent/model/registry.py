"""Builds the configured model. The one place that knows which adapters exist."""

import httpx2

from techlatam_agent.config import Config
from techlatam_agent.model import Model
from techlatam_agent.model.recording import Cassette


def build(cfg: Config, cassette: Cassette | None = None) -> Model:
    """The model `cfg` names. With a cassette, its HTTP calls are replayed or recorded instead of sent as is."""
    transport = cassette.transport(httpx2) if cassette else None
    # Replaying, or recording from synthetic responses: nothing reaches a provider, so no key is read.
    offline = cassette is not None and (not cassette.record or cassette.real is not None)
    if cfg.provider == "anthropic":
        from techlatam_agent.model.anthropic import AnthropicModel  # noqa: PLC0415 - load only the chosen SDK

        key = "offline" if offline else cfg.model_key()
        return AnthropicModel(cfg.model, key or "", effort=cfg.effort, transport=transport)
    from techlatam_agent.model.openai import OpenAICompatibleModel  # noqa: PLC0415 - load only the chosen SDK

    key = None if offline else cfg.model_key()
    return OpenAICompatibleModel(
        cfg.model, cfg.base_url, key, max_tokens_param=cfg.max_tokens_param, effort=cfg.effort, transport=transport
    )
