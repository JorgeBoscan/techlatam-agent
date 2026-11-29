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
