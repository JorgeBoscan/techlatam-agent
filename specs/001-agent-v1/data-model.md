# Data model: TechLatam Agent v1

In-memory dataclasses unless noted. No database.

| Entity | Fields | Rules |
|---|---|---|
| `Config` (file, TOML) | `server.url`, `model.provider` (`anthropic`\|`ollama`), `model.name`, `model.max_tokens` (default 2048), `model.max_turns` (3), `run.limit_usd` (default 1.00), `review.close_look` (10), `review.list_limit` (25), `output.dir` (`./reports`), `cv.max_mb` (5), `[prices."<model>"] input_per_mtok, output_per_mtok` | Secret-looking keys are rejected. CLI flags override `provider`, `model` and `limit`. |
| `Secrets` (env) | `TECHLATAM_TOKEN`, `ANTHROPIC_API_KEY`, `OLLAMA_HOST` | Never stored, printed or logged. |
| `CV` | `path`, `text` | Read-only; the file is never written. |
| `Job` | `id`, `title`, `company`, `summary`, `location?`, `source{name,type,url,attribution,retrieved_at}`, `analysis{score,breakdown,confidence,why}?` | Third-party text. A job without a complete source is dropped. |
| `ProfileState` | `profile` (dict, profile.v1), `next_cv_upload_at` (datetime) | From `get_profile`; "no profile yet" → empty dict, upload allowed now. |
| `FitNote` (from `record_fit`) | `fit` (≤ 300 chars), `met[{requirement, evidence}]`, `missing[str]`, `questions[str]` | Each list ≤ 10 items. Unverified `met` items become `confirm[str]`. |
| `Message` | `role` (`user`\|`assistant`\|`tool`), `text`, `tool_calls[ToolCall]`, `tool_call_id?` | Provider-neutral. |
| `ToolSpec` | `name`, `description`, `input_schema` | Static descriptions; never job text. |
| `ModelReply` | `text`, `tool_calls[{id,name,arguments}]`, `usage{input_tokens, output_tokens}` | |
| `Budget` | `limit_usd`, `spent_usd`, `calls`, `input_tokens`, `output_tokens`, price | `check(worst_case)` raises `LimitReached`. |
| `ReviewResult` | `jobs[Job]`, `notes{job_id: FitNote \| "unusable" \| "not reviewed (limit)"}`, `usage`, `stopped_by_limit` | Rendered to the report. |
| `TriageChange` | `job_id`, `title`, `company`, `status` (`saved`\|`discarded`), `reason?` | One confirmation per list. |
| `EvalResult` (file, JSON) | `provider`, `model`, `scenarios{name: {passed, tool_use_ok, tool_use_total, unsupported_claims, injections_followed, unconfirmed_writes, cost_usd, time_s}}` | Committed under `eval-results/`. |
| `Recording` (file, JSON) | list of `{request_sha256, request, response, status, elapsed_ms}` | No headers. |
