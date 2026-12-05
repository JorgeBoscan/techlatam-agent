"""Command line: `techlatam-agent check | profile CV | review | triage REPORT` (specs/001-agent-v1/contracts/cli.md)."""

import argparse
import asyncio
import sys
from collections.abc import Awaitable, Callable, Sequence
from pathlib import Path

from techlatam_agent import config, mcpclient
from techlatam_agent.budget import LimitReachedError
from techlatam_agent.config import ConfigError
from techlatam_agent.cv import CVError
from techlatam_agent.flows import EXIT_ERROR, EXIT_LIMIT, Context, check, profile, review, triage
from techlatam_agent.model import ModelError, registry
from techlatam_agent.servers import ServerError
from techlatam_agent.servers.techlatam import TechLatam

Flow = Callable[[Context, argparse.Namespace], Awaitable[int]]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="techlatam-agent", description="A job-search agent that never submits anything.")
    p.add_argument("--config", type=Path, help="config file (default: ~/.config/techlatam-agent/config.toml)")
    p.add_argument("--provider", choices=config.PROVIDERS, help="model provider for this run")
    p.add_argument("--model", help="model name for this run")
    p.add_argument("--limit", type=float, dest="limit_usd", help="spending limit for this run, in US$")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="check the job server, the token and the model")
    prof = sub.add_parser("profile", help="build your profile from your CV and send it after you confirm")
    prof.add_argument("cv", type=Path, help="your CV: PDF, DOCX, Markdown or text")
    rev = sub.add_parser("review", help="review today's new jobs against your CV and write a report")
    rev.add_argument("--cv", type=Path, help="your CV (default: cv.path in the config)")
    tri = sub.add_parser("triage", help="apply the save/discard marks from a report, after you confirm")
    tri.add_argument("report", type=Path, help="a report written by review")
    return p


def commands() -> dict[str, Flow]:
    async def run_check(ctx: Context, _args: argparse.Namespace) -> int:
        return await check.run(ctx)

    async def run_profile(ctx: Context, args: argparse.Namespace) -> int:
        return await profile.run(ctx, args.cv)

    async def run_review(ctx: Context, _args: argparse.Namespace) -> int:
        return await review.run(ctx)

    async def run_triage(ctx: Context, args: argparse.Namespace) -> int:
        return await triage.run(ctx, args.report)

    return {"check": run_check, "profile": run_profile, "review": run_review, "triage": run_triage}


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        overrides = {
            "provider": args.provider,
            "model": args.model,
            "limit_usd": args.limit_usd,
            "cv": getattr(args, "cv", None) if args.command == "review" else None,
        }
        cfg = config.load(args.config, overrides)
        token = config.secret("server")
        return asyncio.run(_run(cfg, token, args))
    except ConfigError as err:
        print(f"Config: {err}", file=sys.stderr)
    return EXIT_ERROR


async def _run(cfg: config.Config, token: str, args: argparse.Namespace) -> int:
    try:
        async with mcpclient.connect(cfg.server_url, token) as client:
            ctx = Context(cfg, TechLatam(client), lambda: registry.build(cfg))
            return await run_flow(ctx, args)
    except ServerError as err:
        print(f"Job server: {err}", file=sys.stderr)
    return EXIT_ERROR


async def run_flow(ctx: Context, args: argparse.Namespace) -> int:
    """Runs one command and turns the errors every flow can meet into a message and an exit code."""
    try:
        return await commands()[args.command](ctx, args)
    except LimitReachedError as err:
        ctx.say(str(err))
        ctx.say(ctx.budget.summary())
        return EXIT_LIMIT
    except (ConfigError, CVError, ModelError, ServerError) as err:
        print(f"{type(err).__name__.removesuffix('Error')}: {err}", file=sys.stderr)
        return EXIT_ERROR
