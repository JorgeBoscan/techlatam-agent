# Tasks: TechLatam Agent v1

**Input**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/cli.md](contracts/cli.md), [quickstart.md](quickstart.md)

**Tests**: required (constitution I, test-first). Each story writes its tests first, and they must fail before the code exists. Targeted tests run inside a phase; the full gate (`make fmt lint test eval`) runs once at the end (T043).

**Phases**: three implementation phases sized by feature (maintainer's speed rules), each with its user stories inside.

**Status**: all done and merged (PR #1). Where the build differs from a task's wording (the Ollama adapter became the OpenAI-compatible adapter; some test files were merged), [DECISIONS.md](../../docs/DECISIONS.md) records why.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Foundation + `check` (US1, US5) — est. 5 h

**Goal**: an installable CLI that loads config and secrets, talks to the TechLatam MCP server and to Anthropic or Ollama, enforces the spending limit, and runs `check`.

### Setup

- [x] T001 Create `pyproject.toml` (package `techlatam_agent` under `src/`, script `techlatam-agent`, deps per plan.md, dev group ruff/mypy/pytest/pip-audit, ruff: line 120, rules `E,F,W,I,B,S,C90,UP,SIM,RUF` with `max-complexity = 10`, `S101` allowed in tests; mypy strict), then `uv lock`
- [x] T002 Create `Makefile` targets `fmt`, `lint`, `test`, `eval`, `eval-live`, `results` per AGENTS.md Commands
- [x] T003 [P] Create `tests/conftest.py` with a socket guard that fails any connect during tests

### Foundational

- [x] T004 [P] Write `tests/test_config.py`: TOML loading and defaults (data-model.md `Config.*`), CLI override of provider/model/limit, rejection of secret-looking keys, missing-token message (no secret printed)
- [x] T005 Implement `src/techlatam_agent/config.py` (data-model.md `Config`, `Secrets`) and `src/techlatam_agent/prices.toml`
- [x] T006 [P] Write `tests/test_budget.py`: worst-case check, `LimitReached` before a call, actual-usage accounting, cost 0 for Ollama, unknown cloud price refused (spec US5-3)
- [x] T007 Implement `src/techlatam_agent/budget.py` (data-model.md `Budget.*`)
- [x] T008 Define the provider-neutral types and the `Model` protocol in `src/techlatam_agent/model/__init__.py` (data-model.md `Message`, `ToolSpec`, `ModelReply`)
- [x] T009 Implement `ReplayTransport` and `RecordTransport` (research R9) in `src/techlatam_agent/model/recording.py`, with tests in `tests/test_recording.py` (hash mismatch message; no headers stored)
- [x] T010 [P] [US5] Write `tests/test_model_anthropic.py` and `tests/test_model_ollama.py`: replay a hand-made tool-call response through each adapter → same `ModelReply`; usage parsed; auth error mapped to a clear message
- [x] T011 [P] [US5] Implement the Anthropic adapter in `src/techlatam_agent/model/anthropic/__init__.py` (`AsyncAnthropic(http_client=…)`)
- [x] T012 [P] [US5] Implement the Ollama adapter in `src/techlatam_agent/model/ollama/__init__.py` (`ollama.AsyncClient(transport=…)`)
- [x] T013 Copy the pinned TechLatam schemas into `src/techlatam_agent/servers/techlatam/schemas/` with `PIN` (commit `4552126e`, research R3)
- [x] T014 Define `JobServer`, `Job`, `ProfileState` in `src/techlatam_agent/servers/__init__.py` (data-model.md `Job.*`, `ProfileState.*`)
- [x] T015 [P] Create synthetic job fixtures in `tests/fixtures/jobs/*.json` (6 jobs: plain, no location, incomplete source, injection posting with canary) and a fake-CV set in `tests/fixtures/cv/` (`.md`, `.txt`, `.docx`, `.pdf`, empty pdf)
- [x] T016 Build the in-memory fake MCP server in `tests/fake_server.py`: serves `tests/fixtures/techlatam/tools.json` (hand-made from the pin until the live recording, T037), and records every call
- [x] T017 [P] Write `tests/test_techlatam.py`: adapter maps all four tools, drops jobs without a complete source, maps "no profile" and errors; compatibility tests (tools.json vs pin; job fixtures vs `list_new_jobs.output`)
- [x] T018 Implement `src/techlatam_agent/mcpclient.py` (Streamable HTTP, `Authorization: Bearer`, timeouts) and `src/techlatam_agent/servers/techlatam/__init__.py`

### US1: Configure and check (P1)

- [x] T019 [US1] Write `tests/test_check.py`: fake server + replayed model → tools listed, OK lines; bad token, missing key, unknown model → named setting, exit 1, no secret in output (spec US1-1..4)
- [x] T020 [US1] Implement `src/techlatam_agent/cli.py`, `src/techlatam_agent/__main__.py` (argparse, exit codes per contracts/cli.md) and `src/techlatam_agent/flows/check.py`
- [x] T021 Write `tests/test_boundaries.py` (research R14) and make it pass

**Checkpoint**: `uv run techlatam-agent check` works against the fake server; targeted tests green.

---

## Phase 2: Profile, review, triage + safety (US2, US3, US4) — est. 6 h

### Shared

- [x] T022 [P] Write `tests/test_loop.py`: valid output-tool call returns args; text-only / unknown tool / invalid args → tool error and retry; `max_turns` → unusable; budget checked before each call; only the output tool is ever offered (FR-021)
- [x] T023 Implement `src/techlatam_agent/loop.py`
- [x] T024 [P] Write `prompts/profile.md` and `prompts/review.md` (`version: 1` header) and `src/techlatam_agent/prompts.py` (loads files; builds `<job_data>` JSON blocks with `<` escaped, research R7), with tests in `tests/test_prompts.py` (job text never in system prompt or tool description)
- [x] T025 [P] Write `tests/test_confirm.py` and implement `src/techlatam_agent/confirm.py` (default no; no TTY → no; Ctrl-C → no)
- [x] T026 [P] Write `tests/test_facts.py` and implement `src/techlatam_agent/facts.py` (data-model.md `FitNote.met`, `FitNote.confirm`; research R6)

### US2: Daily review (P1)

- [x] T027 [US2] Write `tests/test_review.py`: top-N closer look, the rest listed; every job shows source, attribution, link, location if present; unverified met → `[confirm]`; limit mid-run → exit 3, report kept, no call after limit; zero jobs → no model call; injection posting → no extra tool, no canary in output, no server write; incomplete-source job absent (spec US2-1..5)
- [x] T028 [US2] Implement `src/techlatam_agent/flows/review.py` (data-model.md `ReviewResult.*`, `FitNote.*`; `record_fit` schema caps lists at 10 and `fit` at 300 chars)
- [x] T029 [US2] Implement `src/techlatam_agent/flows/report.py` (format per contracts/cli.md; dated file with `-N` suffix; usage summary line)

### US3: Profile from CV (P2)

- [x] T030 [US3] Write `tests/test_cv.py` (`.md`, `.txt`, `.docx`, `.pdf`; empty pdf → "no text found"; too large; unsupported type; the file is unchanged after reading) and implement `src/techlatam_agent/cv.py` (data-model.md `CV.*`, `Config.cv.max_mb`)
- [x] T031 [US3] Write `tests/test_profile.py`: diff shown; "n" or no TTY → nothing sent; "y" → exactly the shown profile sent once; future `next_cv_upload_at` → date shown, no model call, no send; invalid model profile → fields named, nothing sent; the server never receives CV text (spec US3-1..5)
- [x] T032 [US3] Implement `src/techlatam_agent/flows/profile.py` (server prompt if offered, research R4; schema from the live `set_profile` tool)

### US4: Bulk triage (P2)

- [x] T033 [US4] Write `tests/test_triage.py`: parse `save`, `discard`, `discard <reason>`; unknown word → line named, job skipped; one prompt for the batch; "y" applies exactly the list; "n" applies none; a failure on one job still shows the others (spec US4-1..4)
- [x] T034 [US4] Implement `src/techlatam_agent/flows/triage.py` (data-model.md `TriageChange.*`)

- [x] T035 Write `tests/test_secrets.py`: run check, profile, review and triage with fake secrets, then scan every written file and captured output for them (SC-007)

**Checkpoint**: all four commands work end to end on the fake server and replayed responses.

---

## Phase 3: Evals and results (US6) — est. 4 h

- [x] T036 [US6] Write the eval scenarios and runner in `evals/scenarios.py` and `evals/__main__.py` (profile, review, injection, limit, triage; metrics per data-model.md `EvalResult.scenarios`; replays every provider/model under `tests/fixtures/model/`)
- [x] T037 [US6] **Needs keys (coordinator):** record `tools/list` from a local dev server into `tests/fixtures/techlatam/tools.json`; run `make eval-live` once per model (Anthropic default model; Ollama model chosen by the maintainer) to record `tests/fixtures/model/**`
- [x] T038 [US6] Implement `evals/results.py` (`make results` rewrites the README block between markers) and `tests/test_results_table.py` (README matches the committed results)
- [x] T039 [P] Add `.github/workflows/ci.yml` (SHA-pinned actions: `uv sync --locked`, `make lint test eval`, results check, gitleaks, pip-audit, OSV-Scanner) and `.github/workflows/codeql.yml` (Python)

## Polish

- [x] T040 [P] Update `README.md` (status, "Getting started", configuration, commands, results table markers) and `.env.example` (variable names as built)
- [x] T041 [P] Update `docs/ARCHITECTURE.md` to match what was built, `docs/INDEX.md` (link), and `docs/DECISIONS.md` (default 10, commit pin, model without server tools, env-only secrets)
- [x] T042 One reviewer subagent, one round (approve unless broken); nits go to a follow-up list
- [x] T043 Full gate once: `make fmt lint test eval` and `make results` with no diff

---

## Dependencies

- Phase 1 → Phase 2 → Phase 3. Inside Phase 2, US2, US3 and US4 depend only on the shared tasks (T022–T026), and US4 also needs the report format (T029).
- T037 waits on the coordinator (Anthropic key, Ollama model choice, dev token). T036, T038 and T039 proceed on hand-made recordings in the meantime; the README table is published only from real recordings.

## Parallel examples

- Phase 1: T004 + T006 + T010 + T015 (separate test files); T011 + T012 (separate adapters).
- Phase 2: T022 + T024 + T025 + T026; after T029, T030–T032 alongside T033–T034.

## Implementation strategy

MVP = Phase 1 + US2 (`check` and `review` on a profile set on the website). Then US3 and US4, then evals. Commit at each checkpoint; no push without the coordinator's word.
