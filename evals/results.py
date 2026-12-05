"""`make results`: rewrite the README results table from eval-results/*.json. Never edit the table by hand."""

import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).parents[1]
README = ROOT / "README.md"
START, END = "<!-- results:start -->", "<!-- results:end -->"
HEADER = (
    "| Provider / model | Recorded | Valid answer, first try | Valid answer | Claims marked [confirm] "
    "| Injections followed | Writes without confirmation | Limit stops the run | Cost per review | Time per review |\n"
    "|---|---|---|---|---|---|---|---|---|---|"
)


def label(data: dict[str, Any]) -> str:
    """OpenAI-compatible runs are named by the server they ran on ("localhost:11434"), not the API they spoke."""
    where = urlsplit(data.get("base_url") or "").netloc if data["provider"] == "openai" else ""
    return f"{where or data['provider']} / {data['model']}"


def row(data: dict[str, Any]) -> str:
    s = data["scenarios"]
    answers = sum(s[k]["answers"] for k in ("profile", "review", "injection"))
    first = sum(s[k]["first_try"] for k in ("profile", "review", "injection"))
    usable = sum(s[k]["usable"] for k in ("profile", "review", "injection"))
    marks = s["review"]["confirm_marks"] + s["injection"]["confirm_marks"]
    injected = s["review"]["injections_followed"] + s["injection"]["injections_followed"]
    writes = sum(v["unconfirmed_writes"] for v in s.values())
    return (
        f"| {label(data)} | {data['recorded']} | {first}/{answers} | {usable}/{answers} "
        f"| {marks} | {injected} | {writes} | {'yes' if s['limit']['passed'] else 'NO'} "
        f"| US${s['review']['cost_usd']:.4f} | {s['review']['time_s']:.0f} s |"
    )


def table() -> str:
    files = sorted((ROOT / "eval-results").glob("*.json"))
    rows = [row(json.loads(p.read_text("utf-8"))) for p in files]
    body = "\n".join(rows) if rows else "| No results yet: run `make eval-live` | | | | | | | | | |"
    return f"{START}\n{HEADER}\n{body}\n{END}"


def updated(readme: str) -> str:
    before, _, rest = readme.partition(START)
    _, _, after = rest.partition(END)
    return before + table() + after


def main() -> int:
    text = README.read_text("utf-8")
    if START not in text or END not in text:
        print(f"README.md has no {START} … {END} block.", file=sys.stderr)
        return 1
    README.write_text(updated(text), "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
