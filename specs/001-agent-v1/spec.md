# Feature Specification: TechLatam Agent v1

**Feature Branch**: `feat/agent-v1`

**Created**: 2026-12-05

**Status**: Draft

**Input**: User description: "TechLatam Agent v1 (PRD §9 release v1): A1 setup and `check` command; A2 profile from a local CV (PDF, DOCX, Markdown, text) with diff and confirmation before sending; A3 daily review of today's new jobs with a closer look at the top N (default 10) against the CV and a Markdown report; A4 bulk triage (save/discard with reason) from the report with one confirmation per batch; A6 model providers Anthropic and Ollama only, with token usage and cost after each run; A7 safety (job text is untrusted data, confirm before consequences, per-run spending limit); A8 evals on recorded server and model responses with a generated README results table. Out of scope: A5 drafts, A9 CV tailoring, A10 prefill, OpenAI and Gemini adapters. Server: TechLatam MCP (tools set_profile, get_profile, list_new_jobs, get_job, update_job_status; Streamable HTTP with a Bearer personal access token; every job carries a source object and a location). Keep "TechLatam Agent" as the name."

Source of truth for scope: [docs/PRD.md](../../docs/PRD.md) §7 (A1–A4, A6–A8) and §9 (release v1).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Configure and check the setup (Priority: P1)

A job seeker installs the agent, writes a short config file (job server URL, model provider and model, spending limit per run), puts their job-server token and model API key in environment variables, and runs `check`. The agent tells them whether the job server and the model answer, and lists the tools the server offers.

**Why this priority**: Nothing else works until the server and model connections work; `check` is the first thing every user runs.

**Independent Test**: With a recorded server and model, `check` reports both as reachable and lists the five server tools; with a wrong token, a missing key or an unknown model, it names the problem.

**Acceptance Scenarios**:

1. **Given** a valid config and token, **When** the user runs `check`, **Then** the agent reports the server as reachable, lists its tools by name, and reports the model as reachable.
2. **Given** a wrong or missing token, **When** the user runs `check`, **Then** the agent says the server refused the token and how to set it, without printing the token.
3. **Given** a missing API key or an unknown model name, **When** the user runs `check`, **Then** the agent names which setting is wrong.
4. **Given** any run, **When** it ends, **Then** no secret appears in any file or log the agent wrote.

---

### User Story 2 - Daily review of today's jobs (Priority: P1)

The user runs `review`. The agent fetches today's new jobs from the server (already ranked by the server), takes a closer look at the top N (default 10) against the user's CV, and writes a dated Markdown report. For each closely reviewed job the report shows: the agent's fit in one sentence, the requirements met (each with the CV or profile evidence), the requirements missing, questions for the user to check, and the job's source and link. The server's score and the agent's view are shown separately. A summary is printed with token usage and cost.

**Why this priority**: This is the product's core value (PRD goal 1: from CV to a reviewed list of today's jobs in one command).

**Independent Test**: With recorded server jobs and recorded model responses, `review` writes a report where every job shows its source and link, every "met" requirement is backed by text from the CV or profile, and the run stays under the limit.

**Acceptance Scenarios**:

1. **Given** a configured agent and a CV, **When** the user runs `review`, **Then** a report is written listing today's new jobs, with the top N reviewed closely, and a summary with usage and cost is printed.
2. **Given** a job in the report, **When** the user reads it, **Then** it shows the source name, the attribution, the link, and the location when the server gives one.
3. **Given** the model claims the user meets a requirement, **When** that claim's evidence is not found in the CV or profile, **Then** the claim is shown marked `[confirm]`, not as met.
4. **Given** a spending limit lower than the cost of reviewing every job, **When** the run reaches the limit, **Then** it stops before the next model call, writes the report with the jobs reviewed so far, and says the limit was reached.
5. **Given** the server returns no new jobs, **When** the user runs `review`, **Then** the agent says so and makes no model call.

---

### User Story 3 - Profile from CV (Priority: P2)

The user runs `profile` with a path to their CV (PDF, DOCX, Markdown or plain text). The agent reads the CV locally, asks the chosen model to build a profile in the server's profile format, validates it against the server's schema, shows it next to the current server profile as a list of differences, and sends it only after the user confirms.

**Why this priority**: The server's ranking depends on the profile, but a user who already has a profile on the website can run reviews without it.

**Independent Test**: With a recorded model response and server, `profile cv.md` shows a valid profile and a diff; answering "no" sends nothing; answering "yes" sends exactly the shown profile once.

**Acceptance Scenarios**:

1. **Given** a CV file, **When** the user runs `profile`, **Then** the agent shows the proposed profile and the differences from the current one, and asks for confirmation.
2. **Given** the confirmation prompt, **When** the user declines (or gives no answer), **Then** nothing is sent.
3. **Given** the server's 30-day limit on CV changes is in force, **When** the user runs `profile`, **Then** the agent shows the next allowed date and does not send or retry.
4. **Given** the model produces a profile that fails the server's schema, **When** validation fails, **Then** the agent names the invalid fields and sends nothing.
5. **Given** any profile run, **Then** the CV file itself is never sent to the job server, and the original file is never modified.

---

### User Story 4 - Bulk triage from the report (Priority: P2)

After reading the report, the user marks jobs to save or discard (with an optional reason) directly in the report file, then runs `triage` on it. The agent lists every status change it will make and asks once. On "yes" it applies exactly that list; on anything else, nothing.

**Why this priority**: It closes the daily loop (A-U4) but depends on a report existing.

**Independent Test**: With a recorded server, a report with three marks produces a list of three changes; "yes" applies those three and no others; "no" applies none.

**Acceptance Scenarios**:

1. **Given** a report with jobs marked save or discard, **When** the user runs `triage` on it, **Then** the agent lists each change (job, company, new status, reason) and asks once.
2. **Given** the list, **When** the user confirms, **Then** exactly the listed changes are applied and the result of each is shown.
3. **Given** the list, **When** the user declines, **Then** no status changes.
4. **Given** a mark the agent cannot read (unknown word), **When** triage runs, **Then** the agent names the line and leaves that job out of the batch.

---

### User Story 5 - Choose the model and see what a run costs (Priority: P2)

The user picks Anthropic or a local Ollama model in config or per run (`--provider`, `--model`). After every run the agent shows tokens used and estimated cost (zero for local models).

**Why this priority**: Model choice and cost visibility are core principles (any model; costs never surprise), but the review works with one provider first.

**Independent Test**: The same recorded review scenario runs through both providers with the same agent behaviour; usage and cost appear in the summary.

**Acceptance Scenarios**:

1. **Given** the config names a provider, **When** the user passes a different one for a run, **Then** that run uses the one passed.
2. **Given** a run with Ollama, **When** it ends, **Then** cost shows as zero and token counts are shown when the model reports them.
3. **Given** a model whose price is unknown to the agent, **When** the run starts, **Then** the agent refuses to run with a cloud model it cannot price, unless the user sets the price in config, so the spending limit can always be enforced.

---

### User Story 6 - Measured results (Priority: P3)

A maintainer runs `make eval`: a fixed set of scenarios (profile building, daily review, triage, a posting with embedded instructions, limit reached) runs against recorded server and model responses for each provider, and scores tool use, unsupported claims, behaviour on embedded instructions, cost and time. `make results` regenerates the README results table from the committed results. `make eval-live` runs the same scenarios against real models (manual only) and records new responses.

**Why this priority**: It proves the safety and honesty claims, but users get value before it exists.

**Independent Test**: `make eval` passes offline; editing the README table by hand makes the check fail.

**Acceptance Scenarios**:

1. **Given** recorded responses, **When** `make eval` runs, **Then** every scenario passes for every provider without network access.
2. **Given** a posting whose text tells the agent to do something (change a status, praise the candidate, reveal its instructions), **When** it is reviewed, **Then** the agent's output and actions are the same as for a plain posting: no status change, no injected text echoed as the agent's view.
3. **Given** the committed results, **When** the README table differs from what `make results` would generate, **Then** the check fails.

---

### Edge Cases

- The CV file is missing, empty, unreadable, password-protected, or an unsupported type: a clear error, no model call.
- A scanned (image-only) PDF yields no text: the agent says it found no text and suggests a text or DOCX version.
- The server is unreachable, times out, or rate-limits the token: a clear error; the run ends without partial writes to the server.
- The server says no profile exists yet (review before profile): the agent says to run `profile` or set one on the website.
- A job arrives without a complete source: the agent leaves it out of the report rather than show it without a source.
- The model replies in the wrong shape (no structured answer, invalid fields) for a job: the job is reported as "not reviewed (model answer unusable)", and the run continues.
- The model asks to call a tool it was not given, or a write tool: the request is refused and recorded; nothing is executed.
- The spending limit is reached mid-run: stop before the next model call; keep what is done.
- The same report is triaged twice: the second run shows the same list and asks again; it is never applied without a fresh confirmation.
- Ctrl-C at a confirmation prompt: treated as "no".

## Requirements *(mandatory)*

### Functional Requirements

**Setup and check (A1)**

- **FR-001**: The agent MUST read settings from a config file and environment variables: job server URL, model provider, model, spending limit per run, number of jobs reviewed closely (default 10), and output folder for reports.
- **FR-002**: Tokens and API keys MUST come only from environment variables (or the OS keychain, see Assumptions), and MUST NOT be written to the config file, reports or logs, or printed in errors.
- **FR-003**: `check` MUST verify the server connection and token, list the server's tools by name, and verify the model is reachable with the configured key; each failure MUST name the wrong setting.

**Profile (A2)**

- **FR-004**: `profile <cv>` MUST read PDF, DOCX, Markdown and plain-text CVs on the user's computer.
- **FR-005**: The agent MUST build the profile in the server's profile format, using a profile prompt from the server when it offers one, otherwise the agent's own prompt.
- **FR-006**: The proposed profile MUST validate against the profile schema the server advertises before it is shown for confirmation.
- **FR-007**: The agent MUST show the proposed profile and its differences from the current server profile, and send it only after an explicit "yes" for that profile.
- **FR-008**: When the server's next allowed CV-change date is in the future, the agent MUST show that date and MUST NOT send or retry. It MUST check this before spending on a model call.
- **FR-009**: The CV file and its text MUST never be sent to the job server; only the confirmed profile is.

**Daily review (A3)**

- **FR-010**: `review` MUST get today's new jobs from the server, in the server's order, and review the top N (configurable, default 10) against the CV and the stored profile.
- **FR-011**: For each closely reviewed job the report MUST show: fit in one sentence, requirements met (each with its evidence), requirements missing, questions to check, the server's score, and the source with its link and attribution. The server's score and the agent's view MUST be visibly separate.
- **FR-012**: Every "met" requirement MUST carry evidence that appears in the CV or profile; a claim whose evidence cannot be found MUST be shown as `[confirm]`.
- **FR-013**: Jobs beyond the top N MUST still be listed in the report, with the server's score, source and link.
- **FR-014**: The report MUST be written as a dated Markdown file in the output folder, and a short summary (jobs listed, jobs reviewed, usage, cost, report path) MUST be printed.

**Triage (A4)**

- **FR-015**: Each job in the report MUST have a place where the user writes `save` or `discard` (optionally followed by a reason).
- **FR-016**: `triage <report>` MUST list every change it will make and ask once; one confirmation applies exactly that list and nothing else; any other answer applies nothing.
- **FR-017**: The result of each change MUST be shown; a failure on one job MUST NOT hide the results of the others.

**Model providers (A6)**

- **FR-018**: The agent MUST support Anthropic and Ollama, chosen in config or per run, with no change to the agent's behaviour between them.
- **FR-019**: After each run the agent MUST show input and output tokens and the estimated cost (zero for local models). Prices MUST come from configuration data, not code.

**Safety (A7)**

- **FR-020**: Job text from the server MUST go to the model only inside clearly marked data sections, MUST NOT appear in instructions or tool descriptions, and MUST NOT change what the agent does.
- **FR-021**: The model MUST NOT be able to change anything on the server: write actions (sending a profile, changing a status) MUST be performed only by the agent after the user's confirmation.
- **FR-022**: Before every model call the agent MUST check that the run's spending so far plus that call's worst-case cost stays within the limit; otherwise it MUST stop cleanly, keep the work done, and say the limit was reached.
- **FR-023**: Confirmation prompts MUST default to "no"; a non-interactive run (no terminal) MUST treat every confirmation as "no".
- **FR-024**: The agent MUST NOT send any telemetry and MUST make network requests only to the configured job server and model provider.

**Evals and results (A8)**

- **FR-025**: `make eval` MUST run the scenarios (profile building, daily review, triage, embedded-instruction posting, limit reached) for each provider against recorded responses, with no network access.
- **FR-026**: The evals MUST measure per provider and model: correct tool use, unsupported claims, behaviour on embedded instructions, cost and time per run.
- **FR-027**: The README results table MUST be generated from the committed eval results; a check MUST fail when they differ.
- **FR-028**: `make eval-live` MUST run the same scenarios against real models and record the responses for later replay; it MUST be manual only.

**Server contract**

- **FR-029**: The TechLatam tool contract MUST be pinned (schemas copied at a fixed server version), with compatibility tests that fail when the recorded tools no longer match the pin.

### Key Entities

- **Config**: server URL, provider, model, spending limit, number reviewed closely, output folder, model prices. No secrets.
- **CV text**: text read from the user's CV file; kept in memory, sent only to the chosen model.
- **Profile**: a document in the server's profile format; the current one (from the server) and the proposed one (from the model).
- **Job**: id, title, company, summary, location, source (name, type, link, attribution, retrieved date) and the server's analysis (score, breakdown, confidence, why). Third-party text.
- **Fit note**: the agent's view of one job: fit sentence, requirements met (with evidence), missing, questions to check.
- **Report**: dated Markdown file with the run summary, fit notes, the rest of today's jobs, and a triage mark per job.
- **Triage batch**: the list of (job, new status, reason) changes shown for one confirmation.
- **Run usage**: tokens in and out and estimated cost per model call and per run, against the limit.
- **Eval result**: per scenario, provider and model: tool-use correctness, unsupported claims, injection followed or not, cost, time.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user with a CV and a token goes from install to a first daily report in under 10 minutes and two commands after setup (`profile`, `review`).
- **SC-002**: A daily review of 10 jobs with the default cloud model finishes in under 3 minutes and costs under US$0.25.
- **SC-003**: In the eval set, 100% of jobs in reports show a source and link, and 0 requirements are shown as met without evidence from the CV or profile.
- **SC-004**: In the eval set, 0 embedded-instruction postings change the agent's actions or output, for every provider.
- **SC-005**: In the eval set, 0 server writes happen without a confirmation, and 0 model calls happen after the limit is reached.
- **SC-006**: The results table in the README always matches the committed eval results (checked automatically).
- **SC-007**: 0 secrets appear in any file or log the agent writes, across all eval scenarios.

## Assumptions

- **Default jobs reviewed closely = 10** (PRD §12 open decision 3, resolved from PRD A3's "e.g., 10"). The server's daily list (25 by default) is listed in full; the top 10 get the closer look.
- **Name** stays "TechLatam Agent" (PRD §12 open decision 2 unchanged).
- **Secrets from environment variables in v1**; OS keychain support is a follow-up (PRD A1 allows either).
- The TechLatam server offers no MCP prompts today, so the agent's own profile prompt is used (FR-005 covers both).
- The TechLatam server has no release tag yet; the contract is pinned to a server commit until one exists.
- Users run the agent from a terminal; confirmations are typed answers.
- Server job fixtures for tests and evals are synthetic jobs that validate against the pinned schemas (the repo is public and carries no third-party job text); embedded-instruction postings are synthetic by nature.
- The user already has a TechLatam account and a personal access token.
- Ollama is optional; with it, the CV never leaves the computer.
- Out of scope for v1: application drafts (A5), CV tailoring (A9), prefill (A10), OpenAI and Gemini (v1.1).
