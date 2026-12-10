"""The commands: fixed flows driven by code (docs/ARCHITECTURE.md §1)."""

from collections.abc import Callable
from dataclasses import dataclass, field

from techlatam_agent import confirm
from techlatam_agent.budget import Budget
from techlatam_agent.config import Config
from techlatam_agent.model import Model
from techlatam_agent.servers import JobServer

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_LIMIT = 3


@dataclass
class Context:
    cfg: Config
    server: JobServer
    build_model: Callable[[], Model]
    say: Callable[[str], None] = print
    ask: Callable[[str], bool] = confirm.ask
    ask_text: Callable[[str], str] = confirm.ask_text
    budget: Budget = field(init=False)

    def __post_init__(self) -> None:
        self.budget = Budget(self.cfg.limit_usd, self.cfg.price())
