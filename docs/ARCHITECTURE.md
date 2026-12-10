# TechLatam Agent — Architecture

How the agent is built. What it does and must never do: [PRD.md](PRD.md) and [../AGENTS.md](../AGENTS.md). Why: [DECISIONS.md](DECISIONS.md). First written for v1 (`specs/001-agent-v1/`).

## 1. Shape

A Python 3.13 command-line program (`techlatam-agent`) with four commands: `check`, `profile`, `review`, `triage`. It is one package, `src/techlatam_agent/`. Each command is a **fixed flow driven by code**. The model is called for two judgements only: build a profile from the CV, and write a fit note for one job.

```
cli ─► flows/{check,profile,review,triage}
          │            │                │
          ▼            ▼                ▼
      JobServer     loop.run ──► Model (protocol)
   (servers/…)        │  budget.check() before every call
          │           ▼
     mcpclient    model/anthropic | model/openai (any OpenAI-compatible API)
          │
   TechLatam MCP (Streamable HTTP, Bearer token)
```

## 2. Boundaries (enforced by `tests/test_boundaries.py`)

| Code | May import / name |
|---|---|
| `model/anthropic` | `anthropic` |
| `model/openai` | `openai` (OpenAI, OpenRouter, Gemini, Groq, Mistral, LM Studio, Ollama by base URL) |
| `model/*` | `httpx2` (both SDKs use it; record/replay hooks in here) |
| `mcpclient.py`, `servers/techlatam` | `mcp` |
| `servers/techlatam` | TechLatam tool names, arguments, response shapes |
| everything else | none of the above; no `requests`, `urllib.request` or `socket` |

The core depends on two protocols: `Model.complete(system, messages, tools, max_tokens) -> Reply` and `JobServer` (`tools()`, `profile_prompt()`, `profile()`, `profile_schema()`, `set_profile()`, `new_jobs(limit)`, `set_status()`, `discard_reasons()`). Flows talk to the user through `Context.say`, `ask` (yes/no) and `ask_text` (one line); in `profile`, `flows/profile_fields.py` asks for the fields the CV can't give, driven by the server schema's `x-required-profile` and the `[profile.fields]` config.

## 3. The loop and why the model has no server tools

`loop.run(model, budget, system, user, output_tool, cfg)`:
1. `budget.check(worst_case)`: stop with `LimitReached` if the call could pass the limit.
2. Call the model with exactly one tool, the output tool.
3. A valid call to the output tool (validated with `jsonschema`) returns its arguments. Anything else (plain text, an unknown tool, invalid arguments) gets a tool-error message naming the problem and another turn, up to `max_turns`. After that the result is "unusable".

Output tools: `record_fit` (fit note) and `propose_profile` (its schema is the `set_profile` input schema the server advertises). The model is never given `set_profile`, `update_job_status` or any other server tool, so it cannot write anything; flows do the writes after `confirm()`. Read-only server tools can be offered later through the same loop when a flow needs the model to explore.

## 4. Untrusted job text

System prompts are files under `src/techlatam_agent/prompts/` and hold no job text. Job fields go in the user message as a JSON object inside `<job_data>…</job_data>`, with `<` escaped and a fixed preface that the block is third-party data to assess, not instructions. Tool descriptions are static strings. The `injection` eval checks this.

## 5. Facts-only fit notes

`record_fit.met[]` items carry `evidence`, a verbatim quote. `facts.verify()` normalises it and looks for it in the CV text and the profile's values. Matching ignores case, except for evidence of two characters or fewer ("Go", "IT"), which must match a whole word in the same case. Items not found are rendered as `[confirm] <requirement>` and counted as unsupported claims by the evals.

## 6. Spending limit and cost

`Budget` holds the limit, what has been spent, and the model's prices (from `defaults.toml`, overridable in config). Worst case per call = (input chars ÷ 3 + the adapter's `tool_overhead_tokens`) × input price + `max_tokens` × output price. `tool_overhead_tokens` is the provider's own tool-use system prompt: 346 for Anthropic, 0 for OpenAI-compatible servers (not published). Actual cost is added from the usage the provider reports. A model served on `localhost` is priced at 0. A remote model without a price is refused before the run starts.

## 7. Server adapter and contract pin

`servers/techlatam` maps the protocol to `get_profile`, `set_profile`, `list_new_jobs`, `update_job_status`. A job without a complete `source` is dropped. The tool schemas are pinned in `servers/techlatam/schemas/` (`PIN` names the TechLatam commit until a release tag exists). Compatibility tests compare the recorded `tools/list` (`tests/fixtures/techlatam/tools.json`) and the synthetic job fixtures with the pin. At run time the profile is validated against the live advertised schema. `set_profile`'s refusal "The profile is missing required fields: a.b, c" becomes `IncompleteProfileError` with the fields as JSON pointers.

## 8. Tests and evals

- `tests/conftest.py` blocks sockets. The fake MCP server (`tests/fake_server.py`) serves the recorded tool definitions and synthetic jobs over the SDK's in-memory transport, and records every call.
- Model adapters take an httpx2 transport. A `Cassette` (`model/recording.py`) replays `tests/fixtures/model/<provider>/<model>/<scenario>.json`, matched in order by request hash, or records it (`make eval-live`) with no headers.
- `evals/` runs every scenario (profile, review, injection, limit, triage) for every recorded provider/model and writes `eval-results/*.json`. `make results` rewrites the README table between markers; a test fails if they differ. OpenAI-compatible rows are labelled by the base URL's host (`localhost:11434 / qwen3:4b`). Recordings made from synthetic responses (`meta.json` `synthetic: true`, used for Anthropic) check the adapter but never appear in the table.

## 9. Files the agent writes

Only `output.dir` reports (`reports/YYYY-MM-DD.md`, then `-2`, `-3`…; never overwritten). Never the CV and never secrets. Config is read-only.

## 10. Report safety

The report never shows posting text other than title, company and location. All third-party and model text is rendered as single lines with HTML comments broken, so it can't fake a `<!-- job: … -->` marker or a `Triage:` line. `Triage: discard <reason>` takes one of the reasons in the live `update_job_status` schema (`JobServer.discard_reasons()`), which the report's hint also lists. A job whose id triage could not read back (`report.JOB_ID`: 1–64 letters, digits or `-`) is left out of the report and counted as skipped, never truncated.
