"""The per-run spending limit. Checked before every model call (constitution IX)."""

from dataclasses import dataclass

from techlatam_agent.config import Price
from techlatam_agent.model import Usage

# Conservative token estimate for text we haven't sent yet: real tokenizers average closer to 4 chars per token.
CHARS_PER_TOKEN = 3


class LimitReachedError(Exception):
    """The next model call could take the run past its spending limit."""


@dataclass
class Budget:
    limit_usd: float
    price: Price
    spent_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    def cost(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.price.input_per_mtok + output_tokens * self.price.output_per_mtok) / 1_000_000

    def check(self, input_chars: int, max_tokens: int, overhead_tokens: int = 0) -> None:
        """Raises when the worst case of the next call (its input, the provider's fixed `overhead_tokens`, plus
        `max_tokens` of output) passes the limit."""
        worst = self.cost(input_chars // CHARS_PER_TOKEN + 1 + overhead_tokens, max_tokens)
        if self.spent_usd + worst > self.limit_usd:
            raise LimitReachedError(
                f"Spending limit reached: US${self.spent_usd:.4f} spent of US${self.limit_usd:.2f}; "
                f"the next call could cost up to US${worst:.4f}."
            )

    def add(self, usage: Usage) -> None:
        self.calls += 1
        self.input_tokens += usage.input_tokens
        self.output_tokens += usage.output_tokens
        self.spent_usd += self.cost(usage.input_tokens, usage.output_tokens)

    def summary(self) -> str:
        return (
            f"Usage: {self.input_tokens} in / {self.output_tokens} out tokens in {self.calls} model calls · "
            f"est. cost US${self.spent_usd:.4f} (limit US${self.limit_usd:.2f})"
        )
