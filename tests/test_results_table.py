"""AGENTS.md CI check: the README results table matches the committed eval results."""

from evals import results


def test_readme_table_matches_committed_results() -> None:
    text = results.README.read_text("utf-8")
    assert results.START in text, "README.md needs the results block"
    assert results.updated(text) == text, "README table is stale or hand-edited: run make results"
