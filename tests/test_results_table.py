"""AGENTS.md CI check: the README results table matches the committed eval results."""

from evals import results


def test_readme_table_matches_committed_results() -> None:
    text = results.README.read_text("utf-8")
    assert results.START in text, "README.md needs the results block"
    assert results.updated(text) == text, "README table is stale or hand-edited: run make results"


def test_openai_compatible_rows_name_the_host_they_ran_on() -> None:
    assert results.label({"provider": "openai", "model": "qwen3:4b", "base_url": "http://localhost:11434/v1"}) == (
        "localhost:11434 / qwen3:4b"
    )
    assert results.label({"provider": "anthropic", "model": "claude-sonnet-5-5"}) == "anthropic / claude-sonnet-5-5"
