# Feature: required profile fields in `profile`

**Branch**: `feat/agent-required-fields` · **Date**: 2026-12-10 · **Status**: implemented

## Why
TechLatam's `set_profile` now names a required set in its input schema (`x-required-profile`: `/location/country`, `/work_modes`, `/target_titles`, `/skills`, `/languages`) and refuses a save that leaves any of them empty after the overlay (the CV part is replaced as a whole, preferences left out keep their stored values). A CV alone can't give the country of residence or the work modes, so `profile` must ask the user.

## User story
As a job seeker running `techlatam-agent profile cv.pdf`, I answer short terminal questions for what my CV doesn't say, see the whole profile, and send it only when I say yes.

## Requirements
- FR-1: the required set is read from the live `set_profile` schema, never hardcoded.
- FR-2: after the model's proposal, each required field still missing is asked in the terminal and checked against its own schema. Country: one of the schema's codes, typed as the code or a name in English, Spanish or Portuguese (case and accents ignored), sent as the code; never taken from the model or the CV. Work modes: remote, hybrid, onsite. A required field left blank sends nothing.
- FR-3: then the optional preferences (employment types, minimum salary, excluded keywords) are offered, each skippable.
- FR-4: the whole profile and its differences are shown; it is sent only after a yes.
- FR-5: when the server refuses with missing fields, they are shown, asked for, and the profile is confirmed again (once).
- FR-6: the 30-day limit stops the command early only while the stored profile is complete.
- FR-7: the profile prompt no longer leaves preferences out: it copies them from the current profile and leaves location and work modes to the user.

## Acceptance
- Tests on the in-memory server, which enforces the same rule (CV part replaced, preferences overlaid, then the check; the same tool-error text), cover FR-2 to FR-6 with no network.
- `make lint test eval` pass.
