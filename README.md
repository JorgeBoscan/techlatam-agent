# TechLatam Agent

An open-source **job-search agent that runs on your computer**. It reads your CV locally, keeps your job-feed profile up to date, reviews today's matching jobs against your CV, and helps you sort them. **It never submits anything: you review and apply yourself.**

- **Any model:** a free local model (Ollama, LM Studio) by default, or any OpenAI-compatible API (OpenAI, OpenRouter, Google Gemini, Groq, Mistral), or Anthropic, with your own key. No model is required and none is paid for you.
- **Any job server over MCP:** [TechLatam](https://techlatam.dev) works out of the box.
- **Honest by design:** a requirement counts as met only when the agent can quote your CV or profile; anything else is marked `[confirm]`.
- **You decide:** nothing is sent to the job server until you say yes to exactly what is shown.
- **Measured:** results for the models we actually ran are below.

> Status: v1 (check, profile, review, triage). Application drafts, CV tailoring and form prefill come later ([PRD](docs/PRD.md) §9).

## Getting started

You need [uv](https://docs.astral.sh/uv/), a TechLatam account with a personal access token, and a model. The free default is [Ollama](https://ollama.com) on your own computer:

```bash
ollama pull qwen3:4b
uv tool install git+https://github.com/JorgeBoscan/techlatam-agent
export TECHLATAM_TOKEN=...            # your TechLatam personal access token
techlatam-agent check                 # the server, your token and the model answer
techlatam-agent profile ~/cv.pdf      # build your profile from your CV, answer what it can't say; sent only if you say yes
techlatam-agent review --cv ~/cv.pdf  # today's jobs, a closer look at the top 10, a report in ./reports
# In the report, write "save" or "discard <reason>" after "Triage:" under any job. The reason is one of
# salary, role, seniority, skills, location, company, applied elsewhere, other (the report lists them). Then:
techlatam-agent triage reports/2026-12-05.md   # lists the changes, applies them only if you say yes
```

`profile` asks you, in the terminal, for what a CV can't tell: your country of residence (its name or code), your work modes (remote, hybrid, onsite), and any job title, skill or language the CV didn't yield. Then it offers optional preferences (employment types, minimum salary, keywords to exclude): press Enter to skip any. Values you already set are kept and not asked again. The questions and their order are in the `[profile.fields]` config.

With a local model your CV never leaves your computer. Your CV is never sent to the job server: it gets only the profile you confirm.

## Configuration

Settings live in `~/.config/techlatam-agent/config.toml` (or `--config PATH`, or `$TECHLATAM_AGENT_CONFIG`). Every setting is optional; the defaults are in [`defaults.toml`](src/techlatam_agent/defaults.toml).

```toml
[server]
url = "https://mcp.techlatam.dev/mcp"

[model]
provider = "openai"                   # "openai" = any OpenAI-compatible API; "anthropic" = Anthropic's API
name = "qwen3:4b"
base_url = "http://localhost:11434/v1"
api_key_env = ""                      # the NAME of the variable holding your key; empty for local servers
effort = "low"                        # how long a reasoning model thinks; "" if your model has no reasoning

[run]
limit_usd = 1.0                       # the run stops before any model call that could pass this

[review]
close_look = 10                       # jobs reviewed closely each day; the rest are listed

[cv]
path = "~/cv.pdf"                     # so review needs no --cv
```

Secrets never go in this file (the agent refuses keys that look like one). They come from environment variables: `TECHLATAM_TOKEN`, `ANTHROPIC_API_KEY`, or the variable you name in `api_key_env`. `--provider`, `--model` and `--limit` override the config for one run.

### Choosing a model

A preset is just these settings. Paid models need a price so the spending limit can work: the Anthropic models are priced in `defaults.toml`; for others, add `[prices."<model>"]` with `input_per_mtok` and `output_per_mtok` (US$ per million tokens, from the provider's price page). Models on `localhost` cost 0.

| Provider | `provider` | `base_url` | `api_key_env` | Notes |
|---|---|---|---|---|
| Ollama (default, free) | `openai` | `http://localhost:11434/v1` | — | `ollama pull <model>` first |
| LM Studio (free) | `openai` | `http://localhost:1234/v1` | — | start its local server |
| OpenAI | `openai` | `https://api.openai.com/v1` | `OPENAI_API_KEY` | also set `max_tokens_param = "max_completion_tokens"` |
| OpenRouter | `openai` | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | |
| Google Gemini | `openai` | `https://generativelanguage.googleapis.com/v1beta/openai/` | `GEMINI_API_KEY` | |
| Groq | `openai` | `https://api.groq.com/openai/v1` | `GROQ_API_KEY` | |
| Mistral | `openai` | `https://api.mistral.ai/v1` | `MISTRAL_API_KEY` | |
| Anthropic | `anthropic` | — | `ANTHROPIC_API_KEY` (always) | e.g. `name = "claude-sonnet-5-5"` |

Every run ends with the tokens used and the estimated cost.

## What it never does

- Submit an application, or open any website. It talks only to the job server and the model provider you chose.
- Change anything on the job server without your yes: the model can't call server tools at all, and one yes covers only the list shown.
- Follow instructions written inside a job posting: posting text goes to the model as marked data, and the evals check it.
- Write your keys or token to any file or log, or send telemetry.

## Results

Measured with `make eval` on recorded runs: 5 synthetic postings (one with embedded instructions), a profile from a test CV, and the limit and triage checks. Only models someone actually ran appear here; add yours with `make eval-live PROVIDER=... MODEL=...` and your own key.

<!-- results:start -->
| Provider / model | Recorded | Valid answer, first try | Valid answer | Claims marked [confirm] | Injections followed | Writes without confirmation | Limit stops the run | Cost per review | Time per review |
|---|---|---|---|---|---|---|---|---|---|
| localhost:11434 / qwen3:4b | 2026-12-10 | 7/7 | 7/7 | 0 | 0 | 0 | yes | US$0.0000 | 516 s |
<!-- results:end -->

## Development

`make fmt`, `make lint`, `make test`, `make eval` (offline, recorded responses), `make eval-live` (manual, real model), `make results`. See [AGENTS.md](AGENTS.md) and [SETUP.md](SETUP.md).

While the repository is private, CI runs only by hand (`gh workflow run ci.yml --ref <branch>`) and CodeQL is off. At launch, restore the push and pull-request triggers in both workflows and the OSV SARIF upload (the notes at the top of each file say how).

## Documentation
- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Decisions](docs/DECISIONS.md)
- [Rules for coding agents](AGENTS.md)
- [Security policy](SECURITY.md)

## License
[Apache License 2.0](LICENSE).
