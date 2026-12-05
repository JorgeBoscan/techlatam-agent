from pathlib import Path

import pytest

from techlatam_agent import config
from techlatam_agent.config import FREE, ConfigError
from tests.conftest import FAKE_TOKEN


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(text)
    return path


def test_defaults_are_free_and_local() -> None:
    cfg = config.load()
    assert (cfg.provider, cfg.model, cfg.base_url) == ("openai", "qwen3:4b", "http://localhost:11434/v1")
    assert cfg.is_local() and cfg.price() == FREE and cfg.model_key() is None
    assert (cfg.close_look, cfg.list_limit, cfg.limit_usd) == (10, 25, 1.0)


def test_file_then_command_line_overrides(tmp_path: Path) -> None:
    path = write(tmp_path, '[model]\nprovider = "anthropic"\nname = "claude-haiku-5-5"\n[review]\nclose_look = 3\n')
    cfg = config.load(path, {"model": "claude-sonnet-5-5", "limit_usd": 0.5, "provider": None})
    assert (cfg.provider, cfg.model, cfg.close_look, cfg.limit_usd) == ("anthropic", "claude-sonnet-5-5", 3, 0.5)
    assert cfg.price().output_per_mtok == 10.0


@pytest.mark.parametrize("key", ["token", "api_key", "anthropic-key", "password"])
def test_secret_looking_keys_are_rejected(tmp_path: Path, key: str) -> None:
    with pytest.raises(ConfigError, match="Secrets don't go in the config file"):
        config.load(write(tmp_path, f'[server]\n{key} = "x"\n'))


def test_max_tokens_and_key_variable_names_are_not_secrets(tmp_path: Path) -> None:
    cfg = config.load(write(tmp_path, '[model]\nmax_tokens = 512\napi_key_env = "OPENROUTER_API_KEY"\n'))
    assert (cfg.max_tokens, cfg.api_key_env) == (512, "OPENROUTER_API_KEY")


def test_remote_openai_compatible_needs_a_named_key_and_a_price(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = '[model]\nname = "gpt-x"\nbase_url = "https://openrouter.ai/api/v1"\napi_key_env = "OPENROUTER_API_KEY"\n'
    cfg = config.load(write(tmp_path, text))
    assert not cfg.is_local()
    with pytest.raises(ConfigError, match="OPENROUTER_API_KEY is not set"):
        cfg.model_key()
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-FAKE")
    assert cfg.model_key() == "sk-or-FAKE"
    with pytest.raises(ConfigError, match="No price"):
        cfg.price()
    no_var = config.load(write(tmp_path, '[model]\nbase_url = "https://api.example.com/v1"\n'))
    with pytest.raises(ConfigError, match="api_key_env is empty"):
        no_var.model_key()


def test_cloud_model_without_price_is_refused(tmp_path: Path) -> None:
    cfg = config.load(write(tmp_path, '[model]\nprovider = "anthropic"\nname = "claude-unknown"\n'))
    with pytest.raises(ConfigError, match=r'\[prices\."claude-unknown"\]'):
        cfg.price()


def test_price_can_be_set_in_config(tmp_path: Path) -> None:
    text = '[model]\nprovider = "anthropic"\nname = "m"\n[prices."m"]\ninput_per_mtok = 1\noutput_per_mtok = 2\n'
    assert config.load(write(tmp_path, text)).price().input_per_mtok == 1.0


def test_unknown_provider_and_bad_values(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="Unknown provider"):
        config.load(None, {"provider": "gemini"})
    with pytest.raises(ConfigError, match="limit_usd"):
        config.load(write(tmp_path, "[run]\nlimit_usd = 0\n"))
    with pytest.raises(ConfigError, match="not valid TOML"):
        config.load(write(tmp_path, "[run\n"))
    with pytest.raises(ConfigError, match="does not exist"):
        config.load(tmp_path / "missing.toml")


def test_secret_comes_from_env_and_is_never_echoed(monkeypatch: pytest.MonkeyPatch) -> None:
    assert config.secret("server") == FAKE_TOKEN
    monkeypatch.delenv("TECHLATAM_TOKEN")
    with pytest.raises(ConfigError) as err:
        config.secret("server")
    assert "TECHLATAM_TOKEN is not set" in str(err.value)
