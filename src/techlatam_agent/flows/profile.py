"""`profile CV`: build a profile from the CV, show the differences, send it only after a yes (A2)."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from techlatam_agent import cv, loop, prompts
from techlatam_agent.flows import EXIT_ERROR, EXIT_OK, Context
from techlatam_agent.model import ToolSpec

PROPOSE = "propose_profile"


async def run(ctx: Context, cv_path: Path) -> int:
    state = await ctx.server.profile()
    if state.exists and state.next_cv_upload_at > datetime.now(UTC):
        ctx.say(
            f"Your CV part can change again from {state.next_cv_upload_at:%Y-%m-%d %H:%M} UTC (the job server's "
            "limit). Nothing was sent."
        )
        return EXIT_OK
    cv_text = cv.read(cv_path, ctx.cfg.cv_max_mb)
    schema = await ctx.server.profile_schema()
    _, system = prompts.load("profile")
    if guidance := await ctx.server.profile_prompt():
        system += f"\n\nGuidance from the job server ({guidance.name}):\n{guidance.text}"
    user = prompts.cv_block(cv_text) + "\n\n" + prompts.profile_block(state.profile, "The current profile")
    tool = ToolSpec(PROPOSE, "Propose the candidate's whole profile, built only from the CV.", schema)
    outcome = await loop.run(ctx.build_model(), ctx.budget, system, user, tool, ctx.cfg)
    if outcome.arguments is None:
        ctx.say(
            "The model could not produce a valid profile; nothing was sent. Problems: " + "; ".join(outcome.problems)
        )
        ctx.say(ctx.budget.summary())
        return EXIT_ERROR
    proposal = outcome.arguments
    ctx.say("Proposed profile:\n" + json.dumps(proposal, ensure_ascii=False, indent=2))
    ctx.say("Changes from the current profile:\n" + ("\n".join(diff(state.profile, proposal)) or "  (none)"))
    ctx.say(ctx.budget.summary())
    if not ctx.ask("Send this profile to the job server?"):
        ctx.say("Nothing was sent.")
        return EXIT_OK
    saved = await ctx.server.set_profile(proposal)
    ctx.say(f"Profile sent. The CV part can change again from {saved.next_cv_upload_at:%Y-%m-%d}.")
    return EXIT_OK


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
