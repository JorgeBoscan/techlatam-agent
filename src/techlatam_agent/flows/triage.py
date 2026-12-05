"""`triage REPORT`: apply the save/discard marks from a report, after one confirmation for the batch (A4)."""

import re
from dataclasses import dataclass
from pathlib import Path

from techlatam_agent.flows import EXIT_ERROR, EXIT_OK, Context
from techlatam_agent.flows.report import TRIAGE_LINE

STATUS = {"save": "saved", "discard": "discarded"}
MAX_REASON = 500
_JOB = re.compile(r"^<!-- job: ([0-9A-Za-z-]{1,64}) -->$")
_TITLE = re.compile(r"^### \d+\. (.*)$")


@dataclass(frozen=True)
class Change:
    job_id: str
    title: str
    status: str
    reason: str | None


def parse(text: str) -> tuple[list[Change], list[str]]:
    """The changes marked in a report, and a message for every mark that can't be used."""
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
            word, _, reason = mark.partition(" ")
            if not job_id:
                problems.append(f"line {n}: a triage mark outside a job; skipped")
            elif word.lower() not in STATUS:
                problems.append(
                    f"line {n}: unknown mark {word[:40]!r} (use save, discard or discard <reason>); skipped"
                )
            elif job_id in seen:
                problems.append(f"line {n}: a second mark for the same job; skipped")
            elif len(reason) > MAX_REASON:
                problems.append(f"line {n}: the reason is longer than {MAX_REASON} characters; skipped")
            else:
                seen.add(job_id)
                status = STATUS[word.lower()]
                changes.append(Change(job_id, title, status, reason.strip() or None if status == "discarded" else None))
    return changes, problems


async def run(ctx: Context, report_path: Path) -> int:
    if not report_path.is_file():
        ctx.say(f"No report at {report_path}.")
        return EXIT_ERROR
    changes, problems = parse(report_path.read_text("utf-8"))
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
