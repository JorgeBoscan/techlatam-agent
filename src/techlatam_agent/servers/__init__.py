"""The job-server interface the agent's core depends on (constitution VIII), and the shapes it returns."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


class ServerError(Exception):
    """The job server refused or failed a request. The message is safe to show."""


class NoProfileError(ServerError):
    """The user has no profile on the server yet."""


class IncompleteProfileError(ServerError):
    """The server refused a profile that lacks required fields, named as JSON pointers (e.g. /location/country)."""

    def __init__(self, fields: list[str]) -> None:
        names = ", ".join(f.strip("/").replace("/", ".") for f in fields)
        super().__init__(f"The job server needs these profile fields: {names}.")
        self.fields = fields


@dataclass(frozen=True)
class Source:
    name: str
    type: str
    url: str
    attribution: str
    retrieved_at: str


@dataclass(frozen=True)
class Analysis:
    score: int
    confidence: str
    why: str


@dataclass(frozen=True)
class Job:
    """One job. Every text field is third-party content: data to show and assess, never instructions."""

    id: str
    title: str
    company: str
    summary: str
    source: Source
    location: str = ""
    analysis: Analysis | None = None


@dataclass(frozen=True)
class ProfileState:
    profile: dict[str, Any]
    next_cv_upload_at: datetime
    exists: bool = True


@dataclass(frozen=True)
class ServerTool:
    name: str
    description: str
    input_schema: dict[str, Any]
    read_only: bool = False


@dataclass(frozen=True)
class ServerPrompt:
    name: str
    text: str


@dataclass
class StatusResult:
    job_id: str
    ok: bool
    message: str = ""


class JobServer(Protocol):
    async def tools(self) -> list[ServerTool]: ...

    async def profile_prompt(self) -> ServerPrompt | None: ...

    async def profile(self) -> ProfileState: ...

    async def profile_schema(self) -> dict[str, Any]: ...

    async def set_profile(self, profile: dict[str, Any]) -> ProfileState: ...

    async def new_jobs(self, limit: int) -> list[Job]: ...

    async def set_status(self, job_id: str, status: str, reason: str | None) -> StatusResult: ...

    async def discard_reasons(self) -> list[str]: ...
