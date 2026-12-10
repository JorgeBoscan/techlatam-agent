"""Settings: defaults.toml, then the user's TOML config, then command-line overrides. Secrets only from env."""

import os
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PROVIDERS = ("openai", "anthropic")
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
# Environment variables that hold secrets. Nothing else is read from the environment for them.
SECRET_ENV = {"server": "TECHLATAM_TOKEN", "anthropic": "ANTHROPIC_API_KEY"}
_SECRET_WORDS = ("token", "key", "secret", "password")


class ConfigError(Exception):
    """A setting is missing or wrong. The message names the setting, never a secret value."""


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float


FREE = Price(0.0, 0.0)


@dataclass(frozen=True)
class Config:
    server_url: str
    provider: str
    model: str
    max_tokens: int
    max_turns: int
    effort: str | None
    base_url: str
    api_key_env: str
    max_tokens_param: str
    limit_usd: float
    close_look: int
    list_limit: int
    output_dir: Path
    cv_max_mb: float
    cv_path: Path | None
    prices: dict[str, Price] = field(default_factory=dict)
    # How `profile` asks for a field, by JSON pointer: label, choices, user (never from the model), optional.
    profile_fields: dict[str, dict[str, Any]] = field(default_factory=dict)

    def price(self) -> Price:
        """The price of the chosen model. A cloud model without one can't be run: the limit couldn't be enforced."""
        if self.is_local():
            return FREE
        if self.model not in self.prices:
            raise ConfigError(
                f'No price for model {self.model!r}. Add [prices."{self.model}"] with input_per_mtok and '
                "output_per_mtok to your config, so the spending limit can be enforced."
            )
        return self.prices[self.model]

    def is_local(self) -> bool:
        """A model served on this computer (Ollama, LM Studio): free, and the CV never leaves the machine."""
        return self.provider == "openai" and urlsplit(self.base_url).hostname in LOCAL_HOSTS

    def model_key(self) -> str | None:
        """The model API key, from the environment variable the config names (None for local servers)."""
        var = SECRET_ENV["anthropic"] if self.provider == "anthropic" else self.api_key_env
        if not var:
            if self.is_local():
                return None
            raise ConfigError("model.api_key_env is empty: name the environment variable that holds your API key.")
        value = os.environ.get(var, "").strip()
        if not value:
            raise ConfigError(f"{var} is not set. Export it in your shell; it is never read from the config file.")
        return value


def default_path() -> Path:
    if env := os.environ.get("TECHLATAM_AGENT_CONFIG"):
        return Path(env)
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "techlatam-agent" / "config.toml"


def load(path: Path | None = None, overrides: dict[str, Any] | None = None) -> Config:
    """Loads the config. `overrides` holds command-line values (provider, model, limit_usd); None means unset."""
    data = tomllib.loads(resources.files("techlatam_agent").joinpath("defaults.toml").read_text("utf-8"))
    user_path = path or default_path()
    if user_path.exists():
        try:
            user = tomllib.loads(user_path.read_text("utf-8"))
        except tomllib.TOMLDecodeError as err:
            raise ConfigError(f"The config file {user_path} is not valid TOML: {err}") from None
        _reject_secrets(user)
        _merge(data, user)
    elif path is not None:
        raise ConfigError(f"The config file {path} does not exist.")
    return _build(data, overrides or {})


def secret(name: str) -> str:
    """The secret for `name` (a key of SECRET_ENV), from the environment."""
    var = SECRET_ENV[name]
    value = os.environ.get(var, "").strip()
    if not value:
        raise ConfigError(f"{var} is not set. Export it in your shell; it is never read from the config file.")
    return value


def _reject_secrets(data: dict[str, Any], prefix: str = "") -> None:
    for key, value in data.items():
        if isinstance(value, dict):
            if prefix != "" or key != "prices":
                _reject_secrets(value, f"{prefix}{key}.")
        elif key.endswith("_env"):
            continue  # names an environment variable, not a secret
        elif any(part in _SECRET_WORDS for part in key.lower().replace("-", "_").split("_")):
            raise ConfigError(
                f"The config file has a key named {prefix}{key}. Secrets don't go in the config file: "
                f"use the environment variables {', '.join(SECRET_ENV.values())}."
            )


def _merge(base: dict[str, Any], extra: dict[str, Any]) -> None:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value


def _build(data: dict[str, Any], overrides: dict[str, Any]) -> Config:
    model = data["model"]
    provider = overrides.get("provider") or model["provider"]
    if provider not in PROVIDERS:
        raise ConfigError(f"Unknown provider {provider!r}. Use one of: {', '.join(PROVIDERS)}.")
    limit = overrides.get("limit_usd")
    try:
        cfg = Config(
            server_url=str(data["server"]["url"]),
            provider=provider,
            model=str(overrides.get("model") or model["name"]),
            max_tokens=int(model["max_tokens"]),
            max_turns=int(model["max_turns"]),
            effort=model.get("effort") or None,
            base_url=str(model["base_url"]),
            api_key_env=str(model.get("api_key_env") or ""),
            max_tokens_param=str(model["max_tokens_param"]),
            limit_usd=float(limit if limit is not None else data["run"]["limit_usd"]),
            close_look=int(data["review"]["close_look"]),
            list_limit=int(data["review"]["list_limit"]),
            output_dir=Path(data["output"]["dir"]),
            cv_max_mb=float(data["cv"]["max_mb"]),
            cv_path=_cv_path(overrides.get("cv") or data["cv"].get("path")),
            prices={
                name: Price(float(p["input_per_mtok"]), float(p["output_per_mtok"]))
                for name, p in data["prices"].items()
            },
            profile_fields=dict(data["profile"]["fields"]),
        )
    except (KeyError, TypeError, ValueError) as err:
        raise ConfigError(f"A config setting is missing or has the wrong type: {err}") from None
    if cfg.limit_usd <= 0 or cfg.close_look < 0 or not 1 <= cfg.list_limit <= 100 or cfg.max_turns < 1:
        raise ConfigError(
            "Check run.limit_usd (> 0), review.close_look (>= 0), review.list_limit (1-100), model.max_turns (>= 1)."
        )
    return cfg


def _cv_path(value: Any) -> Path | None:
    return Path(str(value)).expanduser() if value else None
