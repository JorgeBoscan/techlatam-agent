"""Facts-only check: a claim that the candidate meets a requirement needs a quote found in the CV or profile."""

import json
import re
from typing import Any

MIN_EVIDENCE_CHARS = 2  # "C1", "Go"; whole words only, so a fragment never matches


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", text.casefold()).split())


def corpus(cv_text: str, profile: dict[str, Any]) -> str:
    """Everything the agent may state about the candidate, normalized for matching."""
    return normalize(cv_text + " " + " ".join(_values(profile)))


def supported(evidence: str, known: str) -> bool:
    quote = normalize(evidence)
    return len(quote) >= MIN_EVIDENCE_CHARS and f" {quote} " in f" {known} "


def _values(data: Any) -> list[str]:
    if isinstance(data, dict):
        return [v for x in data.values() for v in _values(x)]
    if isinstance(data, list):
        return [v for x in data for v in _values(x)]
    return [json.dumps(data) if not isinstance(data, str) else data]
