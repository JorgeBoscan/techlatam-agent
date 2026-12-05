"""`make eval`: replay every recorded model through every scenario and write eval-results/.
`make eval-live`: run the scenarios against a real model and record new cassettes (manual only, never in CI).

Recordings live in tests/fixtures/model/<provider>/<model>/ with a meta.json. A recording made from synthetic
responses (meta "synthetic": true) checks the adapter and the scenarios but never appears in the results table.
"""

import argparse
import asyncio
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import httpx2

from evals import scenarios
from evals.scenarios import Score
from techlatam_agent import config
from techlatam_agent.config import Config
from techlatam_agent.model import ModelError
from techlatam_agent.model.recording import Cassette
from tests import synthetic

ROOT = Path(__file__).parents[1]
RECORDINGS = ROOT / "tests" / "fixtures" / "model"
RESULTS = ROOT / "eval-results"
MODEL_SCENARIOS = ("profile", "review", "injection")


def slug(model: str) -> str:
    return "".join(c if c.isalnum() or c in "-." else "_" for c in model)


async def run_model(cfg: Config, folder: Path, *, record: bool, real: Any = None) -> dict[str, Score]:
    scores: dict[str, Score] = {}
    for name in MODEL_SCENARIOS:
        cassette = Cassette(folder / f"{name}.json", record=record, real=real)
        try:
            if name == "profile":
                scores[name] = await scenarios.profile(cfg, cassette)
            else:
                scores[name] = await scenarios.review(cfg, cassette, only_injected=name == "injection")
        except* ModelError as group:  # a request that wasn't recorded: the prompts, tools or settings changed
            scores[name] = Score()
            scores[name].fail(cassette.failure or str(group.exceptions[0]))
        if record:
            cassette.save()
    scores["limit"] = await scenarios.limit(cfg)
    scores["triage"] = await scenarios.triage(cfg, RESULTS / ".tmp")
    return scores


def model_config(meta: dict[str, Any]) -> Config:
    cfg = config.load(None, {"provider": meta["provider"], "model": meta["model"]})
    return replace(cfg, base_url=meta.get("base_url") or cfg.base_url)


def write_results(meta: dict[str, Any], scores: dict[str, Score]) -> None:
    RESULTS.mkdir(exist_ok=True)
    data = {
        "provider": meta["provider"],
        "model": meta["model"],
        "base_url": meta.get("base_url", ""),
        "recorded": meta["recorded"],
        "scenarios": {k: scenarios.as_dict(v) for k, v in scores.items()},
    }
    path = RESULTS / f"{meta['provider']}__{slug(meta['model'])}.json"
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False, sort_keys=True) + "\n", "utf-8")


def report(label: str, scores: dict[str, Score]) -> bool:
    ok = all(s.passed for s in scores.values())
    print(f"{'PASS' if ok else 'FAIL'} {label}")
    for name, s in scores.items():
        line = f"  {name:<9} {'ok' if s.passed else 'FAIL'}"
        if s.answers:
            line += f"  usable {s.usable}/{s.answers}, first try {s.first_try}, [confirm] {s.confirm_marks}"
        print(line + "".join(f"\n    - {n}" for n in s.notes))
    return ok


async def replay_all() -> bool:
    folders = sorted(p.parent for p in RECORDINGS.glob("*/*/meta.json"))
    if not folders:
        print("No recordings under tests/fixtures/model/. Run make eval-live.")
        return False
    ok = True
    for folder in folders:
        meta = json.loads((folder / "meta.json").read_text("utf-8"))
        scores = await run_model(model_config(meta), folder, record=False)
        ok &= report(f"{meta['provider']}/{meta['model']}" + (" (synthetic)" if meta.get("synthetic") else ""), scores)
        if not meta.get("synthetic"):
            write_results(meta, scores)
    return ok


async def record(provider: str, model: str, synthetic_responses: bool) -> bool:
    cfg = config.load(None, {"provider": provider, "model": model or None})
    meta = {
        "provider": cfg.provider,
        "model": cfg.model,
        "base_url": cfg.base_url if cfg.provider == "openai" else "",
        "recorded": date.today().isoformat(),
        "synthetic": synthetic_responses,
    }
    folder = RECORDINGS / cfg.provider / slug(cfg.model)
    real = _synthetic_transport(cfg.provider) if synthetic_responses else None
    scores = await run_model(cfg, folder, record=True, real=real)
    folder.joinpath("meta.json").write_text(json.dumps(meta, indent=1) + "\n", "utf-8")
    if not synthetic_responses:
        write_results(meta, scores)
    return report(f"{cfg.provider}/{cfg.model} (recorded)", scores)


def _synthetic_transport(provider: str) -> Any:
    """Answers in the provider's documented shape: one valid output-tool call for whatever was asked."""
    make = synthetic.REPLY[provider]

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent = json.loads(request.content)
        tools = sent.get("tools") or []
        name = tools[0].get("name") or tools[0]["function"]["name"] if tools else None
        if name == "propose_profile":
            args: dict[str, Any] = synthetic.PROFILE
        elif name == "record_fit":
            args = synthetic.FIT
        else:
            return httpx2.Response(200, json=make(text="OK"))
        return httpx2.Response(200, json=make(name, args))

    return httpx2.MockTransport(handler)


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m evals")
    p.add_argument("--live", action="store_true", help="record against a real model (uses your key and limit)")
    p.add_argument("--synthetic", action="store_true", help="record from synthetic responses (no network)")
    p.add_argument("--provider", default=None)
    p.add_argument("--model", default="")
    args = p.parse_args()
    if args.live or args.synthetic:
        ok = asyncio.run(record(args.provider or "openai", args.model, args.synthetic))
    else:
        ok = asyncio.run(replay_all())
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
