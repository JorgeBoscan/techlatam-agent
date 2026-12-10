"""The daily report: Markdown the user reads and marks for triage (specs/001-agent-v1/contracts/cli.md)."""

import re
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from techlatam_agent.budget import Budget
from techlatam_agent.servers import Job

if TYPE_CHECKING:
    from techlatam_agent.flows.review import Reviewed, ReviewResult

JOB_ID = r"[0-9A-Za-z-]{1,64}"  # what triage reads back from a report; a job with any other id is skipped
JOB_MARK = "<!-- job: {id} -->"
TRIAGE_LINE = "Triage: "
STATUS_TEXT = {
    "unusable": "Not reviewed: the model's answer was unusable.",
    "limit": "Not reviewed: the spending limit was reached.",
}


def one_line(text: str, limit: int = 300) -> str:
    """Third-party or model text as one inert line: no line breaks (so it can't fake a triage line), no HTML at all
    (`<` escaped, which also breaks comment markers) and no Markdown images, which a previewer could load from a
    remote server with report data in the URL."""
    flat = " ".join(text.split()).replace("<", "&lt;").replace("![", "!\\[")
    return re.sub(r"^#+\s*", "", flat)[:limit]


def hint(reasons: list[str]) -> str:
    return (
        "TechLatam's score and the agent's view are separate. To triage, write `save` or "
        f"`discard <reason>` ({', '.join(reasons)}) after `Triage:` under a job, then run "
        "`techlatam-agent triage <this file>`."
    )


def render(result: "ReviewResult", model: str, budget: Budget, day: date) -> str:
    close = [r for r in result.jobs if r.status != "listed"]
    rest = [r for r in result.jobs if r.status == "listed"]
    lines = [
        f"# Daily review — {day.isoformat()}",
        "",
        f"Model: {model} · Jobs listed: {len(result.jobs)} · Reviewed closely: "
        f"{sum(r.status == 'reviewed' for r in close)} · Skipped: {result.skipped} · "
        f"Est. cost: US${budget.spent_usd:.4f}",
        "",
        hint(result.discard_reasons),
    ]
    if result.stopped_by_limit:
        lines += ["", f"**Stopped early:** {result.limit_message}"]
    if close:
        lines += ["", "## Reviewed closely"]
        for n, item in enumerate(close, 1):
            lines += _job(n, item.job) + _view(item) + [TRIAGE_LINE.rstrip()]
    if rest:
        lines += ["", "## Also new today"]
        for n, item in enumerate(rest, len(close) + 1):
            lines += [*_job(n, item.job), TRIAGE_LINE.rstrip()]
    return "\n".join(lines) + "\n"


def write(directory: Path, day: date, text: str) -> Path:
    """Writes the report as <dir>/<date>.md, or <date>-2.md and so on when that exists. Never overwrites."""
    directory.mkdir(parents=True, exist_ok=True)
    for n in range(1, 1000):
        path = directory / (f"{day.isoformat()}.md" if n == 1 else f"{day.isoformat()}-{n}.md")
        try:
            with path.open("x", encoding="utf-8") as f:
                f.write(text)
        except FileExistsError:
            continue
        return path
    raise FileExistsError(f"Too many reports for {day.isoformat()} in {directory}.")


def _job(n: int, job: Job) -> list[str]:
    where = f" ({one_line(job.location, 100)})" if job.location else ""
    score = ""
    if job.analysis:
        why = f" — why: {one_line(job.analysis.why)}" if job.analysis.why else ""
        score = f"TechLatam score: {job.analysis.score}/100 (confidence: {one_line(job.analysis.confidence, 20)}){why}"
    src = job.source
    return [
        "",
        f"### {n}. {one_line(job.title, 200)} — {one_line(job.company, 200)}{where}",
        JOB_MARK.format(id=job.id),
        score or "TechLatam score: not given",
        f"Source: {one_line(src.name, 100)} ({one_line(src.type, 20)}) · {one_line(src.attribution, 100)} · "
        f"{one_line(src.url, 2000)}",
    ]


def _view(item: "Reviewed") -> list[str]:
    if item.note is None:
        return [STATUS_TEXT.get(item.status, "")]
    note = item.note
    out = [f"**Agent's view:** {one_line(note.fit)}"]
    out += [f"- Met: {one_line(req, 200)} — “{one_line(ev, 200)}”" for req, ev in note.met]
    out += [f"- [confirm] {one_line(req, 200)}" for req in note.confirm]
    out += [f"- Missing: {one_line(m, 200)}" for m in note.missing]
    out += [f"- Check: {one_line(q, 200)}" for q in note.questions]
    return out
