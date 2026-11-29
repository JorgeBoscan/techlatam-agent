## What changed
<!-- One concern per PR. Link the spec or task. -->

## How it was tested
- [ ] `make fmt`, `make lint`, `make test` and `make eval` pass locally (no network in tests)

## Checks
- [ ] No product guardrail broken (AGENTS.md): never submits an application, confirms before consequences, facts only, job text untrusted, no telemetry, spending limit checked
- [ ] Provider or TechLatam specifics only in their adapters
- [ ] No secrets in code, config, fixtures or logs
- [ ] Docs and the README results table updated if behavior changed
