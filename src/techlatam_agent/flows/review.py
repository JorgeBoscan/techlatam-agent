"""`review`: today's new jobs, a closer look at the top ones against the CV, and a Markdown report (A3)."""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from techlatam_agent import cv, facts, loop, prompts
from techlatam_agent.budget import LimitReachedError
from techlatam_agent.flows import EXIT_ERROR, EXIT_LIMIT, EXIT_OK, Context, report
from techlatam_agent.model import ToolSpec
from techlatam_agent.servers import Job

_LIST = {"type": "array", "maxItems": 10, "items": {"type": "string", "maxLength": 200}}
RECORD_FIT = ToolSpec(
    "record_fit",
    "Record your assessment of one job posting against the candidate's CV and profile.",
    {
        "type": "object",
        "properties": {
            "fit": {"type": "string", "maxLength": 300},
            "met": {
                "type": "array",
                "maxItems": 10,
                "items": {
                    "type": "object",
                    "properties": {
                        "requirement": {"type": "string", "maxLength": 200},
                        "evidence": {"type": "string", "maxLength": 200},
                    },
                    "required": ["requirement", "evidence"],
                    "additionalProperties": False,
                },
            },
            "missing": _LIST,
            "questions": _LIST,
        },
        "required": ["fit", "met", "missing", "questions"],
        "additionalProperties": False,
    },
)


@dataclass
class FitNote:
    fit: str
    met: list[tuple[str, str]]  # (requirement, evidence) with the evidence found in the CV or profile
    confirm: list[str]  # requirements claimed as met whose evidence was not found
    missing: list[str]
    questions: list[str]


@dataclass
class Reviewed:
    job: Job
    status: str  # "reviewed" | "unusable" | "limit" | "listed"
    note: FitNote | None = None
    first_try: bool = False
    problems: list[str] = field(default_factory=list)


@dataclass
class ReviewResult:
    jobs: list[Reviewed]
    skipped: int = 0  # jobs whose id the report can't carry (report.JOB_ID), so triage could never name them
    stopped_by_limit: bool = False
    limit_message: str = ""
    discard_reasons: list[str] = field(default_factory=list)  # for the report's triage hint


async def run(ctx: Context) -> int:
    if ctx.cfg.cv_path is None:
        ctx.say("No CV: pass --cv PATH or set cv.path in your config.")
        return EXIT_ERROR
    cv_text = cv.read(ctx.cfg.cv_path, ctx.cfg.cv_max_mb)
    result = await review(ctx, cv_text)
    if not result.jobs and not result.skipped:
        ctx.say("No new jobs today.")
        return EXIT_OK
    model = f"{ctx.cfg.provider}/{ctx.cfg.model}"
    path = report.write(ctx.cfg.output_dir, date.today(), report.render(result, model, ctx.budget, date.today()))
    reviewed = sum(r.status == "reviewed" for r in result.jobs)
    ctx.say(
        f"Jobs listed: {len(result.jobs)} · reviewed closely: {reviewed} · skipped: {result.skipped} · report: {path}"
    )
    if result.stopped_by_limit:
        ctx.say(result.limit_message)
    ctx.say(ctx.budget.summary())
    return EXIT_LIMIT if result.stopped_by_limit else EXIT_OK


async def review(ctx: Context, cv_text: str) -> ReviewResult:
    """Lists today's jobs and assesses the top `close_look`. No model call when there are no jobs."""
    state = await ctx.server.profile()
    listed = await ctx.server.new_jobs(ctx.cfg.list_limit)
    jobs = [j for j in listed if re.fullmatch(report.JOB_ID, j.id)]
    result = ReviewResult(
        [Reviewed(j, "listed") for j in jobs],
        skipped=len(listed) - len(jobs),
        discard_reasons=await ctx.server.discard_reasons(),
    )
    if not jobs or ctx.cfg.close_look == 0:
        return result
    _, system = prompts.load("review")
    known = facts.corpus(cv_text, state.profile)
    context = prompts.cv_block(cv_text) + "\n\n" + prompts.profile_block(state.profile)
    model = ctx.build_model()
    for item in result.jobs[: ctx.cfg.close_look]:
        try:
            outcome = await loop.run(
                model, ctx.budget, system, f"{context}\n\n{prompts.job_block(item.job)}", RECORD_FIT, ctx.cfg
            )
        except LimitReachedError as err:
            result.stopped_by_limit, result.limit_message = True, str(err)
            for rest in result.jobs[result.jobs.index(item) : ctx.cfg.close_look]:
                rest.status = "limit"
            break
        item.problems, item.first_try = outcome.problems, outcome.first_try
        if outcome.arguments is None:
            item.status = "unusable"
        else:
            item.status, item.note = "reviewed", fit_note(outcome.arguments, known)
    return result


def fit_note(args: dict[str, Any], known: str) -> FitNote:
    met, confirm = [], []
    for item in args["met"]:
        if facts.supported(item["evidence"], known):
            met.append((item["requirement"], item["evidence"]))
        else:
            confirm.append(item["requirement"])
    return FitNote(args["fit"], met, confirm, list(args["missing"]), list(args["questions"]))
