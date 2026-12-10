# Fix: triage discard reasons, and the pin at v0.8.6

**Branch**: `fix/triage-discard-reasons` (stacked on `feat/agent-required-fields`) · **Date**: 2026-12-10 · **Status**: implemented

## Why
From TechLatam 0.8.1, `update_job_status` takes `reason` from a closed list (salary, role, seniority, skills, location, company, applied_elsewhere, other) and refuses a discard without one. `triage` sent free text, so every discard failed. The fake server never checked reasons, so the tests didn't show it.

## Requirements (maintainer, 2026-12-10, option A)
- FR-1: `Triage: discard <reason>` takes one of the reasons in the live `update_job_status` schema, matched ignoring case, spaces, hyphens and underscores, and sends the canonical value.
- FR-2: a plain `discard`, or another text, gets a problem line listing the reasons; that job is skipped.
- FR-3: the report's triage hint lists the reasons.
- FR-4: every vendored schema is pinned to release tag v0.8.6; the fake server checks discard reasons as v0.8.6 does.

## Acceptance
Tests with no network, the fake server refusing a bad reason; `make lint test eval` pass.
