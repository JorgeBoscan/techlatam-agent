"""An in-memory TechLatam MCP server for tests and evals: the pinned tool definitions, synthetic jobs, and a
log of every call, so tests can assert that nothing was written without a confirmation."""

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import mcp_types as types
from mcp.server import Server

FIXTURES = Path(__file__).parent / "fixtures"
WRITE_TOOLS = ("set_profile", "update_job_status")
NO_PROFILE = "No profile yet. Call set_profile first."
STATUSES = ("new", "saved", "applied", "interview", "offer", "rejected", "discarded")


def load_tools() -> list[dict[str, Any]]:
    tools: list[dict[str, Any]] = json.loads((FIXTURES / "techlatam" / "tools.json").read_text("utf-8"))["tools"]
    return tools


def load_jobs() -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = json.loads((FIXTURES / "jobs" / "today.json").read_text("utf-8"))
    return jobs


@dataclass
class FakeTechLatam:
    jobs: list[dict[str, Any]] = field(default_factory=load_jobs)
    profile: dict[str, Any] | None = None
    next_cv_upload_at: datetime = field(default_factory=lambda: datetime.now(UTC) - timedelta(days=1))
    fail_status_for: set[str] = field(default_factory=set)
    calls: list[tuple[str, dict[str, Any]]] = field(default_factory=list)

    def writes(self) -> list[tuple[str, dict[str, Any]]]:
        return [c for c in self.calls if c[0] in WRITE_TOOLS]

    def server(self) -> Server[Any]:
        async def list_tools(_ctx: Any, _params: Any) -> types.ListToolsResult:
            return types.ListToolsResult(tools=[types.Tool.model_validate(t) for t in load_tools()])

        async def call_tool(_ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
            args = dict(params.arguments or {})
            self.calls.append((params.name, args))
            return self._answer(params.name, args)

        return Server("fake-techlatam", on_list_tools=list_tools, on_call_tool=call_tool)

    def _answer(self, name: str, args: dict[str, Any]) -> types.CallToolResult:
        handlers = {
            "get_profile": self._get_profile,
            "set_profile": self._set_profile,
            "list_new_jobs": self._list_new_jobs,
            "update_job_status": self._update_job_status,
        }
        return handlers[name](args) if name in handlers else _error("Unknown tool.")

    def _get_profile(self, _args: dict[str, Any]) -> types.CallToolResult:
        return _error(NO_PROFILE) if self.profile is None else _ok(self._profile_out())

    def _set_profile(self, args: dict[str, Any]) -> types.CallToolResult:
        self.profile = args
        return _ok(self._profile_out())

    def _list_new_jobs(self, args: dict[str, Any]) -> types.CallToolResult:
        return _error(NO_PROFILE) if self.profile is None else _ok(self.jobs[: int(args.get("limit", 25))])

    def _update_job_status(self, args: dict[str, Any]) -> types.CallToolResult:
        if args.get("id") in self.fail_status_for:
            return _error("There is no such job.")
        if args.get("status") not in STATUSES:
            return _error("The status must be one of: " + ", ".join(STATUSES) + ".")
        return _ok({"id": args["id"], "status": args["status"]})

    def _profile_out(self) -> dict[str, Any]:
        return {"profile": self.profile, "next_cv_upload_at": self.next_cv_upload_at.isoformat()}


def _ok(data: Any) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(data))])


def _error(msg: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(type="text", text=msg)], is_error=True)
