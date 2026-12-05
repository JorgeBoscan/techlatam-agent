# CLI contract: `techlatam-agent`

Global flags: `--config PATH`, `--provider {openai,anthropic}`, `--model NAME`, `--limit USD`.
Exit codes: `0` ok · `1` error (message on stderr, never a secret) · `2` usage error · `3` stopped by spending limit (work so far kept).

| Command | Does | Writes to server | Model calls |
|---|---|---|---|
| `check` | Connects to the server, lists its tools, checks the token; sends one minimal model call (1 output token) to check key and model | no | 1 |
| `profile CV_PATH` | Reads the CV, builds a profile, validates it against the server's schema, shows a diff, asks `Send this profile? [y/N]` | `set_profile` after "y" only | 1–3 |
| `review` | Lists today's new jobs; closer look at the top `close_look`; writes `reports/YYYY-MM-DD.md`; prints a summary. With no new jobs it prints `No new jobs today.` and writes no report. A job whose id is not 1–64 letters, digits or `-` is skipped and counted (`Skipped: N`), since triage could not name it | no | ≤ close_look × max_turns |
| `triage REPORT_PATH` | Reads the `Triage:` marks, lists the changes, asks `Apply these N changes? [y/N]` | `update_job_status` after "y" only | 0 |

Every run that calls a model ends with: `Usage: <in> in / <out> out tokens · est. cost US$<x> (limit US$<y>)`.

## Report format (excerpt)

```markdown
# Daily review — 2026-12-05
Model: anthropic/claude-sonnet-5-5 · Jobs listed: 25 · Reviewed closely: 10 · Skipped: 0 · Est. cost: US$0.08

## Reviewed closely
### 1. Senior Backend Engineer — Acme (Remote, LatAm)
<!-- job: 7b1c…-uuid -->
TechLatam score: 82/100 (confidence: high) — why: …
Source: Greenhouse (ats) · via Greenhouse · https://…
**Agent's view:** Strong fit for the backend work; no Kubernetes on the CV.
- Met: Go, 5+ years — "Go (6 years)"
- [confirm] Kubernetes
- Missing: on-call experience
- Check: Is the role open to contractors?
Triage: 

## Also new today
### 11. …
<!-- job: … -->
TechLatam score: 61/100 · Source: … · https://…
Triage: 
```

`Triage:` accepts `save`, `discard`, or `discard <reason>` (case-insensitive). Anything else names the line and the job is skipped.
