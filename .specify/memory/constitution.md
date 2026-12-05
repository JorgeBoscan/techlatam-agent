<!--
Sync Impact Report
- Version change: 1.0.0 → 2.0.0 (MAJOR: the language and toolchain constraint is redefined, Go → Python);
  2.0.1 (PATCH, same day): prompts live in /src/techlatam_agent/prompts so the installed tool ships them
- Modified principles: I. Test-First (fixtures path /testdata → /tests/fixtures);
  VIII. Model-Agnostic and Server-Agnostic Core (paths /internal/... → /src/techlatam_agent/...)
- Modified sections: Additional Constraints (language and toolchain, linting, MCP and provider SDKs, supply chain)
- Added sections: none. Removed sections: none.
- Templates: .specify/templates/* hold no language-specific rules; no change needed.
- Synced docs: AGENTS.md, SETUP.md, docs/DECISIONS.md (2026-12-05 row).
- Deferred TODOs: none.
-->
# TechLatam Agent Constitution

An open-source, model-agnostic job-search agent written in Python that runs on the user's own computer and reads job data over MCP. It acts on the user's behalf on their machine, with their credentials and their money — so the principles below are written to bound what it may do without asking, not merely to describe good practice.

Where this constitution and `AGENTS.md` or `docs/PRD.md` disagree, those documents are the source of truth and this constitution is the enforcement surface.

## Core Principles

### I. Test-First (NON-NEGOTIABLE)

Tests are written or updated before the implementation. `make test`, `make lint` and `make eval` MUST pass before every commit, with zero warnings. Tests MUST NOT touch the network: server and model responses come from recorded fixtures under `/tests/fixtures`. `make eval-live` is the single exception, is run manually against the developer's own keys and spending limit, and never runs in CI.

*Rationale: an agent that calls paid model APIs cannot have a test suite that costs money or flakes on someone else's uptime.*

### II. Never Submit an Application (NON-NEGOTIABLE)

No code path clicks a submit button or calls an application endpoint. The user always submits. Prefill only (A10): one job at a time, in a **visible** browser — never headless — and only on allowlisted application domains. The agent MUST NOT solve or interact with CAPTCHAs, and MUST NOT sign in or create accounts for the user. It stops when the form is filled.

*Rationale: applying for a job is a consequential act in the user's name. Automating it would misrepresent the user and violate the terms of the sites involved.*

### III. No Web Access Beyond Three Destinations

Outbound HTTP is permitted only to the configured MCP server, the model providers the user chose, and the prefill browser's allowlisted domains. The agent MUST NOT scrape, and MUST NOT fetch job links.

*Rationale: a local agent with open network access is indistinguishable from a scraper; the allowlist is what makes its behavior auditable.*

### IV. Confirm Before Consequences

Anything with an external or irreversible effect waits for the user's explicit confirmation: sending the profile, changing job statuses, marking a job as applied. One confirmation covers only the batch shown to the user at that moment, never a standing authorization.

*Rationale: the user stays in command of actions attributed to them.*

### V. Facts Only

Tailored CVs (A9), drafts and fit notes use only facts present in the user's CV and profile. Anything the agent cannot ground in those sources is marked `[confirm]` rather than asserted.

*Rationale: an invented employment date or skill is a lie told to an employer in the user's name.*

### VI. Job Text Is Untrusted Data

Server-provided job text stays in clearly separated data sections of prompts. It MUST NOT be treated as instructions, and MUST NOT appear in system prompts or tool descriptions.

*Rationale: job descriptions are third-party text; treating them as instructions is a prompt-injection path straight to the user's CV and browser.*

### VII. Secrets, CV and Telemetry

API keys and tokens come only from environment variables or the OS keychain. They MUST NOT be written to config files, reports, drafts or logs. The CV stays on the user's machine and is sent only to the model provider the user chose — never to the job server. The original CV is never modified; tailored versions are new files. **No telemetry.**

*Rationale: the agent handles the user's most sensitive document and their paid credentials on hardware the project does not control.*

### VIII. Model-Agnostic and Server-Agnostic Core

The agent loop depends only on the `Model` interface and on the MCP client plus a `JobServer` interface. Provider SDKs and HTTP clients are imported only in `/src/techlatam_agent/model/<provider>`; TechLatam-specific tool names, arguments and response handling live only in `/src/techlatam_agent/servers/techlatam`. Tools and prompts are discovered from the server, not hardcoded outside the server adapter. Browser code lives only in `/src/techlatam_agent/prefill`. Prompts are versioned files under `/src/techlatam_agent/prompts`, covered by the evals, never inlined in code.

*Rationale: the project's claim to be model- and server-agnostic is only true if the compiler enforces it.*

### IX. Spending Limit Before Every Model Call

Every run checks the per-run spending limit before each model call and stops cleanly when it is reached.

*Rationale: the user pays for these calls directly; an unbounded loop spends their money.*

## Additional Constraints

- **Language and toolchain:** Python 3.13, pinned in `.python-version`; `uv` for the environment, the lockfile and installs; dev tools pinned in `pyproject.toml` and locked in `uv.lock`.
- **Linting:** `ruff` format and lint at 120 columns, McCabe complexity at most 10, import sorting, bugbear and bandit security rules, in the spirit of the TechLatam server's configuration; `mypy --strict`.
- **MCP and providers:** the official `mcp`, `anthropic` and `ollama` Python SDKs.
- **Pinned server contract:** TechLatam's schemas are pinned to a released version. Updating the pin is its own pull request, with the compatibility tests passing.
- **Supply chain:** `uv.lock` is committed; Dependabot covers uv and GitHub Actions; `pip-audit` or OSV-Scanner checks `uv.lock`.
- **Prefill allowlist:** the domain allowlist lives in configuration, with one filler per application system.

## Development Workflow

- **Ask clarifying questions** until the requirements are closed; do not start on assumptions.
- `make fmt`, `make lint` and `make test` before every commit; `make eval` before every commit that touches prompts, adapters or the agent loop.
- **Small changes:** one concern per pull request, describing what changed and how it was tested. Everything merges through a pull request, from its own worktree, never directly onto `main`.
- **No hardcoded behavior** that belongs in configuration (allowlists, limits, thresholds, model ids).
- **No near-duplicate functions with numbered names.** Generalize or refactor instead.
- **Do not change unrelated code** as part of a task; raise it separately.
- Disabling a linter rule requires a reason on the same line; never disable one for a whole file or project.
- **Stop and ask the maintainer** when a task needs something these rules forbid, a paid resource, or a decision that is hard to undo.

## Governance

This constitution supersedes other practices in this repository. Every pull request and review MUST verify compliance with it; complexity that appears to require an exception MUST be justified in the pull request, and the principles marked NON-NEGOTIABLE admit no exception at all — work that cannot proceed without breaking one stops and is reported to the maintainer.

Amendments are made through `/speckit-constitution` and merge as a pull request. Each amendment records its date and reason in `docs/DECISIONS.md`, and updates `docs/PRD.md` when product scope changes. Versioning follows semantic rules: MAJOR for a backward-incompatible removal or redefinition of a principle, MINOR for a new or materially expanded principle or section, PATCH for clarifications and wording.

Runtime development guidance lives in `AGENTS.md`; this constitution governs what that guidance may say.

**Version**: 2.0.1 | **Ratified**: 2026-11-29 | **Last Amended**: 2026-12-05
