# Implementation Plan: TechLatam Agent v1

**Branch**: `feat/agent-v1` | **Date**: 2026-12-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-agent-v1/spec.md`

## Summary

A command-line agent (`techlatam-agent check | profile | review | triage`) that reads the user's CV locally, builds and sends a confirmed profile, reviews today's TechLatam jobs against the CV with Anthropic or a local Ollama model, writes a Markdown report, and applies confirmed save/discard decisions. The model answers only through an output tool whose schema the code supplies. It is never given a server tool, so every server write is done by code after a confirmation. Evals replay recorded model responses through the real adapters against an in-memory fake MCP server, and generate the README results table. Design detail: [docs/ARCHITECTURE.md](../../docs/ARCHITECTURE.md); decisions and alternatives: [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.13 (`.python-version`), `uv`

**Primary Dependencies**: `mcp` 2.3, `anthropic` 2.17, `ollama` 0.6, `pypdf` 7.2, `python-docx` 1.2, `jsonschema` 4.26 (via mcp). Dev: ruff, mypy, pytest, pip-audit

**Storage**: files only: TOML config, Markdown reports, JSON eval results and recordings

**Testing**: pytest; fake MCP server in memory; model responses replayed through an httpx transport; sockets blocked in tests

**Target Platform**: macOS, Linux, WSL 2; terminal

**Project Type**: CLI

**Performance Goals**: a review of 10 jobs in under 3 min with the default cloud model (SC-002)

**Constraints**: no network in tests; spending limit before every call; only the MCP server and the chosen model provider are contacted

**Scale/Scope**: one user, ~25 jobs a day, 10 reviewed closely

## Constitution Check

| Principle | How the plan meets it | Gate |
|---|---|---|
| I. Test-First | Tests first per phase; fixtures under `tests/fixtures`; socket guard in `conftest.py`; `make eval-live` manual only | ✅ |
| II. Never Submit | No application endpoints exist in v1; prefill is out of scope | ✅ |
| III. Three destinations | Only `mcpclient.py` and `model/<provider>` open connections; boundary test (R14) | ✅ |
| IV. Confirm before consequences | `set_profile` and `update_job_status` are called only by code after `confirm()`, which defaults to no and returns no without a TTY; the model has no server tools (R5) | ✅ |
| V. Facts only | Evidence quotes checked against the CV and profile; misses become `[confirm]` (R6) | ✅ |
| VI. Job text untrusted | Job text only in `<job_data>` JSON blocks in user messages; static prompts and tool descriptions; injection eval (R7) | ✅ |
| VII. Secrets, CV, telemetry | Env-only secrets, secret-looking config keys rejected, fixture recordings without headers, written-files scan test; the CV never goes to the server; no telemetry | ✅ |
| VIII. Agnostic core | `Model` and `JobServer` protocols; SDK imports and TechLatam names fenced by a boundary test; prompts in `/prompts` | ✅ |
| IX. Spending limit | `Budget.check()` before every model call, worst case included (R8) | ✅ |

No violations. Re-checked after design: unchanged.

## Project Structure

### Documentation (this feature)

```text
specs/001-agent-v1/
├── plan.md  research.md  data-model.md  quickstart.md
├── contracts/cli.md
└── tasks.md            # /speckit-tasks
```

### Source Code (repository root)

```text
pyproject.toml  uv.lock  Makefile  .python-version
prompts/
  profile.md  review.md               # versioned ("version: N" header), evaluated
src/techlatam_agent/
  __main__.py  cli.py                 # argparse subcommands, exit codes
  config.py  prices.toml              # TOML config + env secrets; price data
  budget.py                           # spend tracking, LimitReached
  confirm.py                          # y/N prompt, default no, no TTY → no
  cv.py                               # pdf/docx/md/txt → text
  facts.py                            # evidence check
  loop.py                             # output-tool loop with retries and budget
  prompts.py                          # loads /prompts files, builds data sections
  mcpclient.py                        # Streamable HTTP + Bearer → mcp.Client
  flows/  check.py  profile.py  review.py  report.py  triage.py
  model/__init__.py                   # Model protocol + neutral types
  model/anthropic/__init__.py         # only place importing anthropic
  model/ollama/__init__.py            # only place importing ollama
  servers/__init__.py                 # JobServer protocol, Job, ProfileState
  servers/techlatam/__init__.py       # tool names, args, parsing
  servers/techlatam/schemas/ + PIN    # pinned contract
evals/
  __main__.py  scenarios.py  results.py   # make eval / make results
eval-results/<provider>__<model>.json
tests/
  conftest.py                         # socket guard, fake server, replay helpers
  fake_server.py                      # in-memory MCP server from pinned tools + synthetic jobs
  fixtures/{techlatam/tools.json, jobs/*.json, cv/*, model/<provider>/<model>/*.json}
  test_*.py
.github/workflows/ci.yml
```

**Structure Decision**: one installable package under `src/`, with the boundaries AGENTS.md requires as subpackages. Evals sit outside the package so users don't install them.

## Phases (3, sized by feature; estimate in hours)

| Phase | Delivers | Spec | Est. |
|---|---|---|---|
| **1. Foundation + `check`** | pyproject/Makefile/uv.lock, config + secrets, `Model` protocol + Anthropic and Ollama adapters, budget + prices, record/replay transport, MCP client, `JobServer` + TechLatam adapter + pinned schemas, fake server, `check`, socket guard, boundary test | US1, US5 | 5 h |
| **2. Profile, review, triage + safety** | CV reading, prompts, output-tool loop, facts check, `profile` (diff, 30-day rule, confirm), `review` + report, `triage` + confirm, untrusted-data blocks, limit stop | US2, US3, US4 (+ A7) | 6 h |
| **3. Evals and results** | eval scenarios + runner, recordings (needs keys: one live run per model), results JSON + README table + check, `make eval-live`, CI workflow (SHA-pinned), README "Getting started", ARCHITECTURE final | US6 | 4 h |
| Review + full gate | one reviewer, one round; `make fmt lint test eval` once | — | 2 h |
| **Total** | | | **~17 h** |

Dependencies: phase 2 needs phase 1. In phase 3, the recordings need the Anthropic key and the Ollama model choice. Everything else in phase 3 can be built against hand-made fixtures, which are replaced by the recordings before the table is published.

## Complexity Tracking

| Item | Why needed | Simpler alternative rejected because |
|---|---|---|
| `Model` and `JobServer` protocols with one or two implementations | Constitution VIII mandates them | Direct calls would break the enforced agnostic core |
| Record/replay at the HTTP layer | "make eval passes for every provider adapter" must exercise the adapters | Replaying at the `Model` interface would skip adapter encoding and parsing |
