# Every target runs through uv, so the pinned tools in uv.lock are used.
UV ?= uv
PROVIDER ?= anthropic
MODEL ?=

.PHONY: fmt lint test eval eval-live results

fmt:
	$(UV) run ruff format .
	$(UV) run ruff check --fix .

lint:
	$(UV) run ruff format --check .
	$(UV) run ruff check .
	$(UV) run mypy

test:
	$(UV) run pytest

eval:
	$(UV) run python -m evals

# Manual only: real models, the developer's own keys and spending limit. Never in CI.
eval-live:
	$(UV) run python -m evals --live --provider $(PROVIDER) --model "$(MODEL)"

results:
	$(UV) run python -m evals.results
