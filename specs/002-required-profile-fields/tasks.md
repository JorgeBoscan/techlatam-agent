# Tasks: required profile fields

One phase (speed rules). Tests first.

- [x] T001 Contract: vendored `profile.v1.json` (country enum, techlatam main f74f85c0) and `mcp/set_profile.input.json` (`x-required-profile`, v0-36 af3142a); `tests/fixtures/techlatam/tools.json`; PIN note; compatibility test
- [x] T002 Tests: fake server enforces the required set (overlay, check, tool error); adapter maps the error to `IncompleteProfileError`
- [x] T003 Tests: flow (asked questions, user-only fields, blank stops, optional preferences, the server's refusal, cooldown for complete and incomplete profiles)
- [x] T004 `Context.ask_text` and stubs; `flows/profile_fields.py`; `flows/profile.py`; `[profile.fields]` in `defaults.toml`
- [x] T005 Prompt v2; START_PROFILE and the fake profile complete; cassettes re-recorded (Anthropic synthetic, qwen3:4b on local Ollama)
- [x] T006 README, PRD A2, ARCHITECTURE, DECISIONS
- [x] T007 Full gate: `make fmt lint test eval`
