"""`profile CV`: build a profile from the CV, ask the user for what it can't give, show the differences, send it
only after a yes (A2)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from techlatam_agent import cv, loop, prompts
from techlatam_agent.flows import EXIT_ERROR, EXIT_OK, Context
from techlatam_agent.flows import profile_fields as fields
from techlatam_agent.model import ToolSpec
from techlatam_agent.servers import IncompleteProfileError

PROPOSE = "propose_profile"


async def run(ctx: Context, cv_path: Path) -> int:
    state = await ctx.server.profile()
    schema = await ctx.server.profile_schema()
    required = list(schema.get(fields.REQUIRED, []))
    complete = not fields.missing(state.profile, required)
    if state.exists and complete and state.next_cv_upload_at > datetime.now(UTC):
        ctx.say(
            f"Your CV part can change again from {state.next_cv_upload_at:%Y-%m-%d %H:%M} UTC (the job server's "
            "limit). Nothing was sent."
        )
        return EXIT_OK
    cv_text = cv.read(cv_path, ctx.cfg.cv_max_mb)
    _, system = prompts.load("profile")
    if guidance := await ctx.server.profile_prompt():
        system += f"\n\nGuidance from the job server ({guidance.name}):\n{guidance.text}"
    user = prompts.cv_block(cv_text) + "\n\n" + prompts.profile_block(state.profile, "The current profile")
    tool_schema = {k: v for k, v in schema.items() if k != fields.REQUIRED}  # not every provider takes x- keywords
    tool = ToolSpec(PROPOSE, "Propose the candidate's whole profile, built only from the CV.", tool_schema)
    outcome = await loop.run(ctx.build_model(), ctx.budget, system, user, tool, ctx.cfg)
    if outcome.arguments is None:
        ctx.say(
            "The model could not produce a valid profile; nothing was sent. Problems: " + "; ".join(outcome.problems)
        )
        ctx.say(ctx.budget.summary())
        return EXIT_ERROR
    proposal = outcome.arguments
    fields.keep_users_own(proposal, state.profile, ctx.cfg.profile_fields)
    ctx.say(ctx.budget.summary())
    if todo := fields.missing(proposal, required):
        ctx.say("The job server needs a few things your CV doesn't say. Press Enter on any to stop; nothing is sent.")
    if not _ask_all(ctx, schema, proposal, todo):
        return EXIT_OK
    _offer_optional(ctx, schema, proposal, state.profile)
    return await _confirm_and_send(ctx, schema, state.profile, proposal)


def _ask_all(ctx: Context, schema: dict[str, Any], doc: dict[str, Any], pointers: list[str]) -> bool:
    """Asks for each required field; one left blank stops the run with nothing sent."""
    for pointer in pointers:
        if not fields.ask(schema, doc, pointer, _how(ctx, pointer), ctx.ask_text, ctx.say):
            ctx.say(f"The job server needs {fields.name(pointer)}. Nothing was sent.")
            return False
    return True


def _offer_optional(ctx: Context, schema: dict[str, Any], doc: dict[str, Any], stored: dict[str, Any]) -> None:
    todo = [
        p for p, how in ctx.cfg.profile_fields.items() if how.get("optional") and fields.missing({**stored, **doc}, [p])
    ]
    if todo:
        ctx.say("Optional job preferences: recommended, they sharpen your matches. Press Enter to skip any.")
    for pointer in todo:
        fields.ask(schema, doc, pointer, _how(ctx, pointer), ctx.ask_text, ctx.say)


async def _confirm_and_send(ctx: Context, schema: dict[str, Any], stored: dict[str, Any], doc: dict[str, Any]) -> int:
    """Shows the whole profile and sends it on a yes. When the server names missing fields, asks for them and
    asks again: a new confirmation for the changed profile. Once only, so two disagreeing schemas can't loop."""
    for attempt in range(2):
        ctx.say("Proposed profile:\n" + json.dumps(doc, ensure_ascii=False, indent=2))
        ctx.say("Changes from the current profile:\n" + ("\n".join(diff(stored, doc)) or "  (none)"))
        if not ctx.ask("Send this profile to the job server?"):
            ctx.say("Nothing was sent.")
            return EXIT_OK
        try:
            saved = await ctx.server.set_profile(doc)
        except IncompleteProfileError as err:
            ctx.say(str(err))
            if attempt or not _ask_all(ctx, schema, doc, err.fields):
                return EXIT_ERROR if attempt else EXIT_OK
            continue
        ctx.say(f"Profile sent. The CV part can change again from {saved.next_cv_upload_at:%Y-%m-%d}.")
        return EXIT_OK
    return EXIT_ERROR


def _how(ctx: Context, pointer: str) -> dict[str, Any]:
    return ctx.cfg.profile_fields.get(pointer, {})


def diff(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """One line per top-level field that is added, changed or left out."""
    lines = []
    for key in sorted(old.keys() | new.keys()):
        before, after = old.get(key), new.get(key)
        if before == after:
            continue
        if key not in old:
            lines.append(f"  + {key}: {json.dumps(after, ensure_ascii=False)}")
        elif key not in new:
            lines.append(f"  - {key}: left out (the server keeps or clears it by its own rules)")
        else:
            lines.append(
                f"  ~ {key}: {json.dumps(before, ensure_ascii=False)} → {json.dumps(after, ensure_ascii=False)}"
            )
    return lines
