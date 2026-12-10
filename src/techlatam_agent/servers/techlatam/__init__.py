"""TechLatam adapter: the only module that knows TechLatam's tool names, arguments and response shapes."""

import json
import re
from datetime import UTC, datetime
from typing import Any

from mcp import Client

from techlatam_agent.servers import (
    Analysis,
    IncompleteProfileError,
    Job,
    NoProfileError,
    ProfileState,
    ServerError,
    ServerPrompt,
    ServerTool,
    Source,
    StatusResult,
)

SET_PROFILE = "set_profile"
GET_PROFILE = "get_profile"
LIST_NEW_JOBS = "list_new_jobs"
UPDATE_JOB_STATUS = "update_job_status"
_NO_PROFILE = "No profile yet"
_INCOMPLETE = "The profile is missing required fields: "
_FIELD = re.compile(r"[a-z_]+(\.[a-z_]+)*")  # a dotted field name; anything else stays a plain error
_SIGN_IN = "Sign in with a personal access token"
_SOURCE_FIELDS = ("name", "type", "url", "attribution", "retrieved_at")


class TechLatam:
    def __init__(self, client: Client) -> None:
        self._client = client
        self._tools: list[ServerTool] | None = None

    async def tools(self) -> list[ServerTool]:
        if self._tools is None:
            result = await self._client.list_tools()
            self._tools = [
                ServerTool(
                    t.name,
                    t.description or "",
                    dict(t.input_schema),
                    bool(t.annotations and t.annotations.read_only_hint),
                )
                for t in result.tools
            ]
        return self._tools

    async def profile_prompt(self) -> ServerPrompt | None:
        """The server's profile prompt, when it offers one (TechLatam offers none at the pinned version)."""
        try:
            listed = await self._client.list_prompts()
        except Exception:
            return None  # a server without prompts may reject the request; that just means "none"
        for p in listed.prompts:
            if "profile" in p.name:
                got = await self._client.get_prompt(p.name)
                text = "\n".join(getattr(m.content, "text", "") for m in got.messages)
                return ServerPrompt(p.name, text) if text.strip() else None
        return None

    async def profile(self) -> ProfileState:
        try:
            return _profile_state(await self._call(GET_PROFILE, {}))
        except NoProfileError:
            return ProfileState({}, datetime.now(UTC), exists=False)

    async def profile_schema(self) -> dict[str, Any]:
        for tool in await self.tools():
            if tool.name == SET_PROFILE:
                return tool.input_schema
        raise ServerError(f"The job server does not offer {SET_PROFILE}.")

    async def set_profile(self, profile: dict[str, Any]) -> ProfileState:
        return _profile_state(await self._call(SET_PROFILE, profile))

    async def new_jobs(self, limit: int) -> list[Job]:
        data = await self._call(LIST_NEW_JOBS, {"limit": limit})
        if not isinstance(data, list):
            raise ServerError(f"{LIST_NEW_JOBS} answered with something other than a list.")
        return [job for item in data if (job := _job(item)) is not None]

    async def set_status(self, job_id: str, status: str, reason: str | None) -> StatusResult:
        args: dict[str, Any] = {"id": job_id, "status": status}
        if reason:
            args["reason"] = reason
        try:
            await self._call(UPDATE_JOB_STATUS, args)
        except ServerError as err:
            return StatusResult(job_id, ok=False, message=str(err))
        return StatusResult(job_id, ok=True)

    async def discard_reasons(self) -> list[str]:
        """The reasons a discard takes, from the live update_job_status schema (empty when it lists none)."""
        for tool in await self.tools():
            if tool.name == UPDATE_JOB_STATUS:
                reason = tool.input_schema.get("properties", {}).get("reason", {})
                return [str(r) for r in reason.get("enum", [])]
        return []

    async def _call(self, name: str, args: dict[str, Any]) -> Any:
        try:
            result = await self._client.call_tool(name, args)
        except Exception as err:
            raise ServerError(f"The job server failed on {name}: {type(err).__name__}.") from None
        text = "".join(getattr(c, "text", "") for c in result.content[:1])
        if result.is_error:
            if text.startswith(_NO_PROFILE):
                raise NoProfileError(text)
            if text.startswith(_INCOMPLETE):
                names = [n.strip() for n in text.removeprefix(_INCOMPLETE).split(",")]
                if all(_FIELD.fullmatch(n) for n in names):
                    raise IncompleteProfileError(["/" + n.replace(".", "/") for n in names])
            if text.startswith(_SIGN_IN):
                raise ServerError("The job server refused the token. Check TECHLATAM_TOKEN.")
            raise ServerError(f"The job server refused {name}: {text[:300]}")
        if result.structured_content is not None:
            return result.structured_content
        try:
            return json.loads(text)
        except ValueError:
            raise ServerError(f"{name} answered with something that isn't JSON.") from None


def _profile_state(data: Any) -> ProfileState:
    try:
        when = datetime.fromisoformat(str(data["next_cv_upload_at"]).replace("Z", "+00:00"))
        return ProfileState(dict(data["profile"]), when)
    except (KeyError, TypeError, ValueError):
        raise ServerError("The job server's profile answer doesn't match the pinned contract.") from None


def _job(item: Any) -> Job | None:
    """A job from list_new_jobs, or None when it lacks a complete source (it is never shown without one)."""
    if not isinstance(item, dict):
        return None
    src = item.get("source")
    if not isinstance(src, dict) or not all(isinstance(src.get(k), str) and src[k] for k in _SOURCE_FIELDS):
        return None
    a = item.get("analysis")
    analysis = (
        Analysis(int(a.get("score", 0)), str(a.get("confidence", "")), str(a.get("why", "")))
        if isinstance(a, dict)
        else None
    )
    return Job(
        id=str(item.get("id", "")),
        title=str(item.get("title", "")),
        company=str(item.get("company", "")),
        summary=str(item.get("summary", "")),
        location=str(item.get("location", "")),
        source=Source(*(str(src[k]) for k in _SOURCE_FIELDS)),
        analysis=analysis,
    )
