"""The TechLatam adapter against the in-memory server, and the pinned contract (compatibility tests)."""

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest
from referencing import Registry, Resource

from techlatam_agent import config
from techlatam_agent.servers import IncompleteProfileError, ServerError
from techlatam_agent.servers.techlatam import TechLatam
from tests.conftest import in_memory
from tests.fake_server import PROFILE, FakeTechLatam, load_jobs, load_tools

REQUIRED = "x-required-profile"
PIN = Path(__file__).parents[1] / "src" / "techlatam_agent" / "servers" / "techlatam" / "schemas"


def pinned(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((PIN / name).read_text("utf-8"))
    return data


def registry() -> Registry[Any]:
    resources = [
        (s["$id"], Resource.from_contents(s)) for p in PIN.rglob("*.json") if "$id" in (s := json.loads(p.read_text()))
    ]
    return Registry().with_resources(resources)


# --- compatibility with the pin ---------------------------------------------------------------


def test_recorded_tools_match_the_pinned_input_schemas() -> None:
    tools = {t["name"]: t for t in load_tools()}
    assert set(tools) == {"set_profile", "get_profile", "list_new_jobs", "get_job", "update_job_status"}
    for name, tool in tools.items():
        expected = pinned(f"mcp/{name}.input.json")
        if name == "set_profile":  # advertised with profile.v1 inlined in place of its $ref
            expected = {k: v for k, v in pinned("profile.v1.json").items() if k not in ("$id", "title", "description")}
            got = {k: v for k, v in tool["inputSchema"].items() if k not in ("title", "description", REQUIRED)}
            assert tool["inputSchema"][REQUIRED] == pinned(f"mcp/{name}.input.json")[REQUIRED]
        else:
            got = tool["inputSchema"]
        assert got == expected, name


def test_every_country_code_has_names_and_only_those() -> None:
    names = config.load().profile_fields["/location/country"]["names"]
    enum = pinned("profile.v1.json")["properties"]["location"]["properties"]["country"]["enum"]
    assert sorted(names) == sorted(enum) and all(names.values())


def test_job_fixtures_follow_the_pinned_output_schema() -> None:
    schema = {"$ref": "https://techlatam.dev/schemas/mcp/list_new_jobs.output.json"}
    complete = [j for j in load_jobs() if all(j["source"].values())]
    jsonschema.validate(complete, schema, registry=registry())
    incomplete = [j for j in load_jobs() if not all(j["source"].values())]
    assert incomplete, "the fixtures must keep a job without a complete source"


# --- the adapter --------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_tools_and_profile_schema(fake: FakeTechLatam) -> None:
    async with in_memory(fake) as client:
        server = TechLatam(client)
        tools = {t.name: t for t in await server.tools()}
        assert tools["list_new_jobs"].read_only and not tools["set_profile"].read_only
        schema = await server.profile_schema()
        assert schema["properties"]["schema"] == {"const": "profile.v1"}
        assert await server.profile_prompt() is None


@pytest.mark.anyio
async def test_new_jobs_drop_incomplete_sources(fake: FakeTechLatam) -> None:
    async with in_memory(fake) as client:
        jobs = await TechLatam(client).new_jobs(25)
    assert [j.id[-1] for j in jobs] == ["1", "2", "4", "5", "6"]
    assert jobs[0].source.attribution == "via Greenhouse" and jobs[0].location
    assert jobs[1].location == ""
    assert jobs[0].analysis is not None and jobs[0].analysis.score == 86
    assert fake.calls == [("list_new_jobs", {"limit": 25})]


@pytest.mark.anyio
async def test_profile_states(fake: FakeTechLatam) -> None:
    fake.profile = None
    async with in_memory(fake) as client:
        server = TechLatam(client)
        assert not (await server.profile()).exists
        with pytest.raises(ServerError, match="No profile yet"):
            await server.new_jobs(5)
        with pytest.raises(IncompleteProfileError) as refused:
            await server.set_profile({"schema": "profile.v1", "skills": [{"name": "Go"}], "work_modes": []})
        assert refused.value.fields == ["/location/country", "/work_modes", "/target_titles", "/languages"]
        assert fake.profile is None  # nothing was written
        state = await server.set_profile(PROFILE)
        assert state.profile == PROFILE


@pytest.mark.anyio
async def test_set_profile_overlays_the_stored_profile_before_the_check(fake: FakeTechLatam) -> None:
    async with in_memory(fake) as client:
        server = TechLatam(client)
        cv_part = {
            "schema": "profile.v1",
            "target_titles": ["SRE"],
            "skills": [{"name": "Go"}],
            "languages": [{"code": "en", "level": "C1"}],
        }
        state = await server.set_profile(cv_part)
        with pytest.raises(IncompleteProfileError) as refused:
            await server.set_profile({"schema": "profile.v1", "seniority": "senior"})  # the CV part is replaced
    assert state.profile == {**cv_part, "location": PROFILE["location"], "work_modes": PROFILE["work_modes"]}
    assert refused.value.fields == ["/target_titles", "/skills", "/languages"]
    assert str(refused.value) == "The job server needs these profile fields: target_titles, skills, languages."


@pytest.mark.anyio
async def test_set_status_reports_each_result(fake: FakeTechLatam) -> None:
    fake.fail_status_for = {"bad"}
    async with in_memory(fake) as client:
        server = TechLatam(client)
        assert await server.discard_reasons() == [
            "salary",
            "role",
            "seniority",
            "skills",
            "location",
            "company",
            "applied_elsewhere",
            "other",
        ]
        ok = await server.set_status("0b9f6c1e-1a2b-4c3d-8e4f-000000000001", "discarded", "seniority")
        bad = await server.set_status("bad", "saved", None)
    assert ok.ok and not bad.ok and "no such job" in bad.message
    assert fake.calls[0] == (
        "update_job_status",
        {"id": "0b9f6c1e-1a2b-4c3d-8e4f-000000000001", "status": "discarded", "reason": "seniority"},
    )
    assert fake.calls[1] == ("update_job_status", {"id": "bad", "status": "saved"})


@pytest.mark.anyio
@pytest.mark.parametrize("names", ["", "location.country, work_modes. Call get_profile first."])
async def test_an_unexpected_missing_fields_text_is_a_plain_error(fake: FakeTechLatam, names: str) -> None:
    fake.set_profile_error = "The profile is missing required fields: " + names
    async with in_memory(fake) as client:
        with pytest.raises(ServerError) as err:
            await TechLatam(client).set_profile(PROFILE)
    assert not isinstance(err.value, IncompleteProfileError) and "missing required fields" in str(err.value)
