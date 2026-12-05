import pytest

from techlatam_agent.budget import Budget, LimitReachedError
from techlatam_agent.config import FREE, Price
from techlatam_agent.model import Usage

SONNET = Price(2.0, 10.0)


def test_worst_case_is_checked_before_a_call() -> None:
    budget = Budget(0.01, SONNET)
    budget.check(input_chars=3000, max_tokens=500)  # ~1001 in + 500 out = US$0.007
    with pytest.raises(LimitReachedError, match="Spending limit reached"):
        budget.check(input_chars=3000, max_tokens=1000)  # US$0.012


def test_actual_usage_accumulates_and_blocks_the_next_call() -> None:
    budget = Budget(0.01, SONNET)
    budget.add(Usage(1000, 500))  # US$0.007
    assert budget.spent_usd == pytest.approx(0.007)
    with pytest.raises(LimitReachedError):
        budget.check(input_chars=3000, max_tokens=500)
    assert "1000 in / 500 out tokens in 1 model calls" in budget.summary()


def test_local_models_cost_nothing() -> None:
    budget = Budget(0.01, FREE)
    budget.add(Usage(10**6, 10**6))
    budget.check(10**7, 10**5)
    assert budget.spent_usd == 0
