# TechLatam Agent — Decision log

Non-obvious decisions, newest last. Add a row for every new one (see `AGENTS.md`).

| Date | Decision | Reason |
|---|---|---|
| 2026-11-28 | Separate public repo from the TechLatam server | It's a client: uses only the public MCP; own license and release cycle |
| 2026-11-28 | Go, own agent loop, one adapter per model provider | Model-agnostic; shows the loop design; same stack as the server |
| 2026-11-28 | Never submits applications; stops for confirmation before any consequential action | Same rule as TechLatam; the user stays in control |
| 2026-11-28 | CV tailoring in the agent, facts only, with traceability to the original | CV stays on the user's side; honesty is the differentiator |
| 2026-11-28 | Prefill official forms in a visible browser; the user always submits | Saves typing without auto-applying; avoids bulk automation and CAPTCHA issues |
| 2026-11-28 | Prefill never uses a My Greenhouse account; stops on any CAPTCHA or block | My Greenhouse terms forbid automated means; hosted forms show no candidate terms |
| 2026-11-28 | License Apache 2.0 | Truly open source with a patent grant; encourages use and forks |
| 2026-11-28 | Same agent tooling as the server (log-reader, RTK hook, gotestsum, docs index) | Consistent setup across repos |
| 2026-12-05 | Python, not Go (supersedes the 2026-11-28 Go rows; the agent loop and one adapter per provider stay) | Official MCP, Anthropic and Ollama SDKs; stronger PDF/DOCX reading; official Playwright for A10; the language agent developers read |
| 2026-12-05 | Two model adapters: Anthropic, and one OpenAI-compatible adapter (official `openai` SDK) by base URL for every other provider; all providers in v1 | One code path covers OpenAI, OpenRouter, Gemini, Groq, Mistral, LM Studio and Ollama; presets are documentation, not code |
| 2026-12-05 | The default model is a free local one (Ollama); nobody is required to use or pay for any provider. Users bring their own API key; no Claude subscription login | Anthropic's terms don't allow third parties to offer claude.ai login; the maintainer pays for nothing (PRD §4) |
| 2026-12-05 | Default jobs reviewed closely: 10 (PRD §12.3); the server's daily list (25) is shown in full | PRD A3's own example; keeps cost and time per run low |
| 2026-12-05 | The model is offered only one output tool per task (`record_fit`, `propose_profile`) and never a job-server tool; code performs every write after the user's yes | Makes "confirm before consequences" structural and shrinks the prompt-injection surface |
| 2026-12-05 | A "met" requirement must quote the CV or profile verbatim (checked by code); otherwise it is shown as `[confirm]` | A mechanical facts-only check that works the same for every model |
| 2026-12-05 | TechLatam contract pinned to server commit 4552126e until the server tags a release (replaced by v0.8.6, 2026-12-10) | The server has no release tag yet |
| 2026-12-05 | Secrets from environment variables only in v1; OS keychain later | PRD A1 allows either; keeps v1 small |
| 2026-12-05 | Evals replay recorded HTTP exchanges through the real adapters, on synthetic job postings; the results table shows only models actually run (synthetic recordings check adapters but never appear) | Tests stay offline and honest; the public repo carries no third-party job text |
| 2026-12-05 | A profile prompt advertised by the server is added to the agent's own profile prompt as guidance, not used instead of it | The agent's prompt carries the facts-only and data-section rules, which a server prompt must not be able to drop |
| 2026-12-05 | Report lines escape `<` and Markdown image syntax in all posting and model text | A Markdown previewer could otherwise load a remote image carrying report data in its URL |
| 2026-12-05 | Default `max_tokens` 8192 and `effort = "low"`, sent to OpenAI-compatible servers as `reasoning_effort` (empty = not sent) | The free default (qwen3:4b on Ollama) used up 2048 tokens thinking and never answered; local tokens cost nothing, and the limit check still counts the full `max_tokens` for paid models |
| 2026-12-05 | The worst-case cost adds each adapter's fixed tool-use overhead: 346 input tokens for Anthropic (its tool-use system prompt with `tool_choice` auto), 0 for OpenAI-compatible servers | The limit must hold for tokens the provider adds; OpenAI-compatible servers publish no figure |
| 2026-12-05 | Evidence of two characters or fewer matches only a whole word in the same case | With case ignored, "Go" matched the word "go" (as in "go-live"); longer quotes still ignore case |
| 2026-12-05 | Jobs whose id is not 1–64 letters, digits or `-` are skipped and counted in the report, not truncated | A truncated id would make triage change a different job or none |
| 2026-12-05 | The results table names OpenAI-compatible runs by the base URL's host | "openai / qwen3:4b" read as OpenAI's API; the run was on a local Ollama server |
| 2026-12-10 | `profile` reads the required set from the live `set_profile` schema (`x-required-profile`) and asks the user for missing fields; labels, work-mode choices, value order and optional preferences are `[profile.fields]` config, enum choices come from the schema | The server owns the required set; the agent stays server-agnostic and keeps lists out of code |
| 2026-12-10 | Country of residence, work modes and the optional preferences are `user = true`: the stored value is kept and whatever the model proposes for them is dropped | The country must never be inferred from an address in the CV; preferences never come from a CV |
| 2026-12-10 | "Missing" is checked on the outgoing document alone, after the user-only fields are copied from the stored profile | `set_profile` replaces the CV part as a whole and keeps only preferences left out (techlatam v0-36), so this agrees with the server either way |
| 2026-12-10 | The 30-day limit stops `profile` early only when the stored profile is complete; no `set_preferences` in the pinned contract | The server accepts the save that completes an incomplete profile; a preferences-only update is not part of this command |
| 2026-12-10 | Vendored `profile.v1.json` updated to techlatam main f74f85c0 (20-code country enum) and `set_profile.input.json` to v0-36 af3142a (`x-required-profile`); the rest of the pin is unchanged | The agent needs exactly these two changes; a whole-pin update waits for a server release tag |
| 2026-12-10 | `x-required-profile` is removed from the tool schema sent to the model | Some providers reject unknown schema keywords |
| 2026-12-10 | The country question takes a name (English, Spanish or Portuguese; case, accents and punctuation ignored) or the code, and always sends the ISO code; names are `[profile.fields."/location/country".names]` in `defaults.toml`, pinned by a test to the schema's enum | Maintainer's decision: people type "México" or "Brasil", not "MX" or "BR" |
| 2026-12-10 | `triage` discards take one of the server's discard reasons, read from the live `update_job_status` schema and matched ignoring case, spaces, hyphens and underscores; a plain `discard` or another text is reported and skipped | TechLatam 0.8.1 requires one of 8 reasons for a discard and refuses free text (maintainer chose this over sending "other") |
| 2026-12-10 | TechLatam contract pinned to release tag v0.8.6 | The server's first release tag after the required profile set; replaces the commit pin |
