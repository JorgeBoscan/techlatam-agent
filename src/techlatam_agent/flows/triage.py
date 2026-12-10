"""`triage REPORT`: apply the save/discard marks from a report, after one confirmation for the batch (A4)."""

import re
from dataclasses import dataclass
from pathlib import Path

from techlatam_agent.flows import EXIT_ERROR, EXIT_OK, Context
from techlatam_agent.flows.report import JOB_ID, TRIAGE_LINE

STATUS = {"save": "saved", "discard": "discarded"}
_JOB = re.compile(rf"^<!-- job: ({JOB_ID}) -->$")
_TITLE = re.compile(r"^### \d+\. (.*)$")


@dataclass(frozen=True)
class Change:
    job_id: str
    title: str
    status: str
    reason: str | None


def parse(text: str, reasons: list[str]) -> tuple[list[Change], list[str]]:
    """The changes marked in a report, and a message for every mark that can't be used. A discard takes one of
    `reasons`, matched ignoring case, spaces, hyphens and underscores."""
    changes: list[Change] = []
    problems: list[str] = []
    job_id, title, seen = "", "", set()
    for n, line in enumerate(text.splitlines(), 1):
        if m := _TITLE.match(line):
            job_id, title = "", m.group(1)
        elif m := _JOB.match(line):
            job_id = m.group(1)
        elif line.startswith(TRIAGE_LINE.rstrip()):
            mark = line[len(TRIAGE_LINE.rstrip()) :].strip()
            if not mark:
                continue
            read = _read(mark, reasons)
            if not job_id:
                problems.append(f"line {n}: a triage mark outside a job; skipped")
            elif isinstance(read, str):
                problems.append(f"line {n}: {read}; skipped")
            elif job_id in seen:
                problems.append(f"line {n}: a second mark for the same job; skipped")
            else:
                seen.add(job_id)
                changes.append(Change(job_id, title, *read))
    return changes, problems


def _key(text: str) -> str:
    return re.sub(r"[\s_-]+", "_", text.strip().lower())


def _read(mark: str, reasons: list[str]) -> tuple[str, str | None] | str:
    """A mark as (status, reason), or why it can't be used."""
    word, written = [*mark.split(None, 1), ""][:2]
    status = STATUS.get(word.lower())
    if status is None:
        return f"unknown mark {word[:40]!r} (use save or discard <reason>)"
    if status != "discarded":
        return status, None
    one_of = "one of: " + ", ".join(reasons)
    if not written.strip():
        return f"discard needs a reason, {one_of}"
    if reason := next((r for r in reasons if _key(r) == _key(written)), None):
        return status, reason
    return f"unknown discard reason {written.strip()[:40]!r} (use {one_of})"


async def run(ctx: Context, report_path: Path) -> int:
    if not report_path.is_file():
        ctx.say(f"No report at {report_path}.")
        return EXIT_ERROR
    changes, problems = parse(report_path.read_text("utf-8"), await ctx.server.discard_reasons())
    for p in problems:
        ctx.say(p)
    if not changes:
        ctx.say("Nothing to triage: no job is marked save or discard.")
        return EXIT_OK
    ctx.say(f"These {len(changes)} changes will be sent to the job server:")
    for c in changes:
        ctx.say(f"  {c.status:<9} {c.title}" + (f" — reason: {c.reason}" if c.reason else ""))
    if not ctx.ask(f"Apply these {len(changes)} changes?"):
        ctx.say("Nothing changed.")
        return EXIT_OK
    failed = 0
    for c in changes:
        result = await ctx.server.set_status(c.job_id, c.status, c.reason)
        failed += not result.ok
        ctx.say(
            f"  {'ok' if result.ok else 'FAILED'}  {c.status:<9} {c.title}"
            + (f" — {result.message}" if not result.ok else "")
        )
    return EXIT_ERROR if failed else EXIT_OK
