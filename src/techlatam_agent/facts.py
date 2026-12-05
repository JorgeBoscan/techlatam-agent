"""Facts-only check: a claim that the candidate meets a requirement needs a quote found in the CV or profile."""

import json
import re
from typing import Any

MIN_EVIDENCE_CHARS = 2  # "C1", "Go"; whole words only, so a fragment never matches
# Evidence this short ("Go", "IT", "C1") must match in the same case too, or "go" in "go-live" would count as Go.
CASE_SENSITIVE_MAX_CHARS = 2


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", text).split())


def corpus(cv_text: str, profile: dict[str, Any]) -> str:
    """Everything the agent may state about the candidate, normalized for matching (case kept)."""
    return normalize(cv_text + " " + " ".join(_values(profile)))


def supported(evidence: str, known: str) -> bool:
    quote = normalize(evidence)
    if len(quote) < MIN_EVIDENCE_CHARS:
        return False
    if len(quote) <= CASE_SENSITIVE_MAX_CHARS:
        return f" {quote} " in f" {known} "
    return f" {quote.casefold()} " in f" {known.casefold()} "


def _values(data: Any) -> list[str]:
    if isinstance(data, dict):
        return [v for x in data.values() for v in _values(x)]
    if isinstance(data, list):
        return [v for x in data for v in _values(x)]
    return [json.dumps(data) if not isinstance(data, str) else data]
