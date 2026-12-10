# TechLatam Agent — Product Requirements

Maintainer: Jorge Boscan · Status: Draft v1 · Last updated: 2026-12-05 (v3)

Related documents: [Agent rules](../AGENTS.md) · [Decisions](DECISIONS.md) · [TechLatam PRD](https://github.com/JorgeBoscan/techlatam/blob/main/docs/PRD.md) (the MCP server this agent uses)

---

## 1. Summary

TechLatam Agent is an open-source **job-search agent that runs on the user's own computer**. It reads the user's CV locally, keeps their TechLatam profile up to date, reviews each day's matching jobs against the CV, prepares application drafts, tailors the CV to a chosen job, and can prefill the official application form. **It never submits anything**: it stops for the user to review, and the user always applies on the official posting.

It is **model-agnostic** (a free local model through Ollama or LM Studio by default, any OpenAI-compatible API such as OpenAI, OpenRouter, Google Gemini, Groq or Mistral, or Anthropic, chosen by the user; no provider is required) and **server-agnostic** (it talks to job data only through MCP; TechLatam is supported out of the box, other job-data MCP servers can be added with a small adapter).

## 2. Problem

TechLatam works with any AI app that supports MCP, but:
- not everyone uses an AI app that supports MCP, or wants to set one up;
- a chat app needs the user to ask every day; a repeatable daily review needs a program;
- there's no public example of a careful, testable agent built on a job-data MCP server.

## 3. Principles

1. **The user decides.** The agent proposes; every action with consequences (sending a profile, marking a job, any draft leaving the computer) waits for the user's confirmation.
2. **Never apply on the user's behalf.** The agent may prefill an official application form in a visible browser, but the user always reviews and clicks submit. No bulk or background applications.
3. **Any model, any server.** No single AI provider or job server is required.
4. **Your CV stays with you.** The CV is read on the user's computer and only sent to the model provider the user picked (or nowhere, with a local model).
5. **Honest drafts.** Drafts use only facts from the CV and profile; anything unsupported is marked `[confirm]`.
6. **Measured, not claimed.** Behavior is checked with repeatable tests for every supported model.

## 4. Constraints

- Free and open source; no hosted service, no accounts beyond TechLatam's.
- Runs with the user's own model API key or a local model; the maintainer pays for nothing.
- Uses only TechLatam's public MCP tools and prompts, with the user's own token.

## 5. Goals and non-goals

### Goals
1. A user can go from CV to a reviewed list of today's jobs in one command.
2. The same behavior works with every supported model provider.
3. Results are published: how each model does on the test set, and what a run costs.

### Non-goals
- Submitting applications, in any form.
- Applying in bulk, in the background, or without the user watching.
- Scraping job sites, or opening any site other than the official application page the user chose to prefill.
- Prefilling on sites whose terms forbid automation (e.g., LinkedIn, Get on Board).
- A hosted version, a web UI or a mobile app (command line only for now).
- Storing the CV anywhere except where the user already keeps it.
- Replacing TechLatam's ranking: the agent adds a second look, it doesn't re-rank everything.

## 6. Users and use cases

**Primary:** a person looking for a tech job who is comfortable running a command-line tool.
**Secondary:** developers who want an example of a well-tested agent built on MCP.

| # | Use case |
|---|---|
| A-U1 | Configure the agent once: TechLatam URL and token, model provider and model. |
| A-U2 | Build a profile from a local CV, review the differences, confirm, and send it. |
| A-U3 | Run a daily review: today's new jobs, a closer look at the best ones against the CV, and a report. |
| A-U4 | Save or discard jobs from the report, with a reason, in bulk. |
| A-U5 | Prepare application drafts for chosen jobs, review them, apply on the official posting, then mark the jobs as applied. |
| A-U6 | Compare models: run the same review with another provider and see the difference and the cost. |
| A-U7 | Tailor the CV for a chosen job, review the changes and the requirements it still doesn't cover, and save a copy. |
| A-U8 | Open the official application page with the form prefilled, review it, and submit it themselves. |

## 7. Features and acceptance criteria

### A1. Setup and configuration
- A config file plus environment variables: MCP server URL, TechLatam token, model provider, model, spending limit per run.
- API keys and tokens are read from environment variables or the OS keychain, never written to the config file or logs.
- `check` command: verifies the connection to the server and the model, and lists the tools the server offers.
- **AC:** a misconfigured server, token or model gives a clear error; no secret appears in any file or log the agent writes.

### A2. Profile from CV
- Reads a local CV (PDF, DOCX, Markdown or plain text).
- Builds a profile in TechLatam's profile format, using the server's profile prompt when it offers one.
- Shows the profile, and the differences from the current one, before sending; sends only after confirmation.
- Asks the user in the terminal for each field the server requires (its `x-required-profile`) that the CV and the stored profile don't give: country of residence (never inferred from the CV), work modes, and any missing target title, skill or language. Then offers the optional preferences (employment types, minimum salary, excluded keywords), each skippable. When the server still names missing fields, asks for them and confirms again.
- Respects TechLatam's 30-day limit: shows the next allowed date and doesn't retry. A stored profile missing a required field doesn't wait for the limit: the server accepts the save that completes it.
- **AC:** the profile validates against the server's schema and holds its required set; nothing is sent without confirmation; the CV file is never uploaded to TechLatam.

### A3. Daily review
- Gets today's new jobs, then looks closer at the top ones (configurable, e.g., 10) against the CV.
- For each: fit in a sentence, requirements met and missing, questions to check, and the source with its link.
- Writes a report (Markdown) and shows a summary; jobs keep TechLatam's score and the agent's view separate.
- **AC:** every job in the report shows its source and link; no claim about the user is missing from the CV or profile; the run stays within the spending limit.

### A4. Bulk triage
- From the report, mark many jobs as saved or discarded in one step. A discard takes one of the server's discard reasons (its `update_job_status` schema), written in any case and with spaces, hyphens or underscores; a discard without one, or with another text, is reported and skipped.
- Shows the list of changes and asks once before applying them.
- **AC:** no status changes without confirmation; one confirmation covers the listed batch only.

### A5. Application drafts
- For chosen jobs: gets the apply kit and drafts answers using only CV and profile facts, marking anything unsupported as `[confirm]`.
- Saves drafts as local files for the user to edit.
- After the user applies on the official posting, marks the job as applied when asked.
- **AC:** drafts contain no unsupported claims in the test set; there is no code path that submits an application.

### A6. Model providers
- Two adapters cover every provider: Anthropic's own API, and any OpenAI-compatible API chosen by base URL (OpenAI, OpenRouter, Google Gemini, Groq, Mistral, LM Studio, Ollama). Chosen per run or in config; documented presets are just settings.
- The default is a free local model (Ollama). No provider that costs money is ever the default, and nobody is required to use any particular provider; users bring their own key.
- Shows token usage and estimated cost after each run (zero for local models).
- **AC:** every test runs against every adapter (recorded or synthetic responses in CI); adding a provider doesn't change the agent's logic; the results table lists only models actually run.

### A7. Safety
- Job text from the server is treated as third-party content: never followed as instructions, and kept apart from the agent's own instructions.
- Stops for confirmation before anything with consequences (A2, A4, A5).
- A spending limit per run; the run stops cleanly when it's reached.
- **AC:** a test posting with instructions embedded in its text doesn't change the agent's behavior; the spending limit stops the run.

### A9. CV tailoring
- For a chosen job, produces a tailored copy of the CV using **only facts already in it**: reorders sections and bullets by relevance, rewrites bullets in the posting's wording when they describe the same real work, adjusts the summary, and leaves out what isn't relevant.
- **Never invents** skills, employers, titles, dates, numbers or degrees; anything it can't back up is marked `[confirm]` for the user to decide.
- Shows a side-by-side comparison with the original and a list of the posting's requirements the CV still doesn't cover.
- Saves the copy locally (Markdown, plus DOCX or PDF); the original CV is never modified.
- **AC:** zero invented facts in the test set; every change traces back to a line of the original CV; the original file is unchanged.

### A10. Prefill the official application (user submits)
- For one chosen job at a time, opens the official application page in a **visible** browser and fills in the fields from the CV, profile, tailored CV and drafts.
- **Stops before submitting.** The user reviews, edits and clicks submit; the agent never clicks submit, never solves CAPTCHAs, never signs in or creates accounts.
- Only on company application systems on an allowlist (e.g., Greenhouse, Lever, Ashby), each checked against its terms before it's enabled; never on job boards or sites whose terms forbid automation.
- Terms checked 2026-11-28: the hosted application pages of Greenhouse, Lever and Ashby show no candidate terms (only Ashby links a privacy policy). Greenhouse's "My Greenhouse" user agreement forbids automated means, so prefill never signs in to or uses a My Greenhouse account; it only fills the public form. Each system's own bot detection is respected: if the page asks for a CAPTCHA or blocks the session, the agent stops and leaves the page to the user.
- After the user submits, marks the job as applied when asked.
- **AC:** no code path clicks a submit button or interacts with a CAPTCHA; prefill refuses domains outside the allowlist; it never runs headless or for more than one job at a time.

### A8. Tests and published results
- A fixed set of scenarios with recorded server responses: profile building, daily review, triage, drafts, embedded-instruction postings, limit reached.
- Scenarios also cover CV tailoring (invented facts, coverage of the posting) and prefill (field accuracy on recorded application pages).
- Measured per provider and model: correct tool use, unsupported claims, behavior on embedded instructions, cost and time per run.
- A results table in the README, updated when models or prompts change.
- **AC:** the table is generated from the test runs, not edited by hand.

## 8. Privacy

- The CV is read locally and sent only to the model provider the user chose; with Ollama it never leaves the computer.
- TechLatam receives only the profile the user confirms.
- No telemetry or analytics.
- Reports, drafts and tailored CVs are saved only on the user's computer.
- Prefill sends the user's data only to the application page the user chose, as if they typed it.

## 9. Release plan

Depends on TechLatam's MCP server.

| Release | Features | Needs from TechLatam |
|---|---|---|
| v1 | A1, A2, A3, A4, A6 (all providers), A7, A8 | v0 tools: set profile, list new jobs, get job, update status |
| v1.2 | A5 application drafts, A9 CV tailoring | Apply kit and prompts (TechLatam roadmap step 3) |
| v1.3 | A10 prefill (Greenhouse, Lever, Ashby) | — |

## 10. Success metrics

- People who run it more than once a week.
- Unsupported claims per draft in the test set (target: zero).
- Behavior on embedded-instruction postings (target: never follows them).
- Cost per daily review per provider.

## 11. Risks

| Risk | Mitigation |
|---|---|
| A model makes claims the CV doesn't support | Facts-only drafting, `[confirm]` marks, tests per model |
| Malicious job text steers the agent | Job text kept as data; tests with embedded instructions |
| Costs surprise the user | Spending limit per run; cost shown after each run; local model option |
| An application site forbids or blocks automated filling | Allowlist checked against each site's terms; visible browser, one job at a time, user submits; a site can be removed at once |
| Tailored CVs overstate experience | Facts-only rule, traceability to the original, `[confirm]` marks, tests |
| TechLatam changes its tools | Pinned schema version; compatibility tests fail first |

## 12. Open decisions

1. ✅ License: Apache 2.0.
2. Name: "TechLatam Agent" or a name that doesn't tie it to one server.
3. ✅ Default number of jobs reviewed closely per day: 10 (configurable; the rest of the day's list is shown with TechLatam's score).
