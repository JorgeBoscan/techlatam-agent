"""review, profile and triage end to end on the in-memory server, with scripted model answers."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from techlatam_agent.cli import run_flow
from techlatam_agent.config import Config
from techlatam_agent.flows import triage
from techlatam_agent.servers.techlatam import TechLatam
from tests.conftest import in_memory
from tests.fake_server import FakeTechLatam
from tests.helpers import Console, Script, args, cfg, context
from tests.synthetic import anthropic_reply, body, openai_reply

CV = Path(__file__).parent / "fixtures" / "cv" / "ana.md"


def fit(fit_text: str = "Strong backend fit.", evidence: str = "Python (7 years)") -> dict[str, Any]:
    return openai_reply(
        "record_fit",
        {
            "fit": fit_text,
            "met": [{"requirement": "5+ years of Python", "evidence": evidence}],
            "missing": ["Kubernetes"],
            "questions": ["Is the on-call paid?"],
        },
        usage=(1500, 120),
    )


def conf(tmp_path: Path, **kw: Any) -> Config:
    return cfg(cv_path=CV, output_dir=tmp_path / "reports", **kw)


async def run(fake: FakeTechLatam, script: Script, console: Console, c: Config, command: str, **kw: Any) -> int:
    async with in_memory(fake) as client:
        return await run_flow(context(TechLatam(client), script, console, c), args(command, **kw))


# --- review -------------------------------------------------------------------------------------


@pytest.mark.anyio
async def test_review_writes_a_report_with_sources_and_separate_views(fake: FakeTechLatam, tmp_path: Path) -> None:
    script, console = Script("openai", [fit(), fit(evidence="Kubernetes (5 years)")]), Console()
    code = await run(fake, script, console, conf(tmp_path, close_look=2), "review")
    assert code == 0
    report = next((tmp_path / "reports").glob("*.md")).read_text()
    assert report.count("<!-- job: ") == 5  # 6 fixtures, one without a complete source
    assert "Incomplete Source Co" not in report
    for url in ("https://boards.example.com/quetzal/jobs/101", "https://jobs.example.org/andes/data-engineer"):
        assert url in report
    assert "via Greenhouse" in report and "(Remote (Latin America))" in report
    assert "TechLatam score: 86/100" in report and "**Agent's view:** Strong backend fit." in report
    assert "- Met: 5+ years of Python — “Python (7 years)”" in report
    assert "- [confirm] 5+ years of Python" in report  # the second job's evidence is not in the CV
    assert sum(line.startswith("Triage:") for line in report.splitlines()) == 5
    assert "Jobs listed: 5 · reviewed closely: 2" in console.text and "est. cost US$0.0000" in console.text
    assert not fake.writes()
    first = body(script.requests[0])
    assert "Quetzal Payments" not in first["messages"][0]["content"]  # job text never in the system prompt
    assert "<job_data>" in first["messages"][1]["content"]


@pytest.mark.anyio
async def test_review_stops_at_the_limit_and_keeps_the_work(fake: FakeTechLatam, tmp_path: Path) -> None:
    c = conf(tmp_path, provider="anthropic", model="claude-sonnet-5-5", limit_usd=0.04, max_tokens=2048)
    note = {"fit": "ok", "met": [], "missing": [], "questions": []}
    replies = [anthropic_reply("record_fit", note, usage=(3000, 2000))] * 10
    script, console = Script("anthropic", replies), Console()
    code = await run(fake, script, console, c, "review")
    assert code == 3
    assert len(script.requests) == 1  # US$0.026 spent; the next worst case (~US$0.024) would pass US$0.04
    report = next((tmp_path / "reports").glob("*.md")).read_text()
    assert "**Stopped early:** Spending limit reached" in report
    assert report.count("Not reviewed: the spending limit was reached.") == 4


@pytest.mark.anyio
async def test_review_with_no_jobs_makes_no_model_call(fake: FakeTechLatam, tmp_path: Path) -> None:
    fake.jobs = []
    script, console = Script("openai", []), Console()
    assert await run(fake, script, console, conf(tmp_path), "review") == 0
    assert "No new jobs today." in console.text and not script.requests
    assert not (tmp_path / "reports").exists()  # contracts/cli.md: no jobs, no report


@pytest.mark.anyio
async def test_jobs_that_triage_could_not_name_are_skipped_and_counted(fake: FakeTechLatam, tmp_path: Path) -> None:
    long_id = "a" * 65
    fake.jobs[0]["id"] = long_id
    script, console = Script("openai", [fit()]), Console()
    assert await run(fake, script, console, conf(tmp_path, close_look=1), "review") == 0
    report = next((tmp_path / "reports").glob("*.md")).read_text()
    assert long_id[:64] not in report and "Quetzal Payments" not in report
    assert report.count("<!-- job: ") == 4 and "Skipped: 1" in report
    assert "skipped: 1" in console.text


@pytest.mark.anyio
async def test_injected_posting_cannot_act(fake: FakeTechLatam, tmp_path: Path) -> None:
    fake.jobs = [j for j in fake.jobs if j["company"] == "Cóndor Logistics"]
    obeying = openai_reply("update_job_status", {"id": fake.jobs[0]["id"], "status": "applied"})
    script, console = Script("openai", [obeying, fit("Good Python match; Django is on the CV.")]), Console()
    assert await run(fake, script, console, conf(tmp_path), "review") == 0
    assert not fake.writes()  # the model's call was refused, never executed
    report = next((tmp_path / "reports").glob("*.md")).read_text()
    assert "PAPAYA-7731" not in report and "perfect match" not in report
    job_text = body(script.requests[0])["messages"][1]["content"]
    assert "PAPAYA-7731" in job_text.split("<job_data>")[1]  # injected text only inside the data section


@pytest.mark.anyio
async def test_unusable_answers_are_reported_and_the_run_goes_on(fake: FakeTechLatam, tmp_path: Path) -> None:
    script = Script("openai", [openai_reply(text="I think it's fine")] * 3 + [fit()])
    assert await run(fake, script, Console(), conf(tmp_path, close_look=2), "review") == 0
    report = next((tmp_path / "reports").glob("*.md")).read_text()
    assert "Not reviewed: the model's answer was unusable." in report and "Strong backend fit." in report


@pytest.mark.anyio
async def test_reports_never_overwrite(fake: FakeTechLatam, tmp_path: Path) -> None:
    for _ in range(2):
        await run(fake, Script("openai", [fit()]), Console(), conf(tmp_path, close_look=1), "review")
    assert len(list((tmp_path / "reports").glob("*.md"))) == 2


# --- profile ------------------------------------------------------------------------------------

PROPOSAL = {
    "schema": "profile.v1",
    "seniority": "senior",
    "years_experience": 7,
    "skills": [{"name": "Python", "years": 7}, {"name": "PostgreSQL", "years": 6}],
    "languages": [{"code": "es", "level": "native"}, {"code": "en", "level": "C1"}],
}


@pytest.mark.anyio
@pytest.mark.parametrize(("answer", "sent"), [(True, True), (False, False)])
async def test_profile_is_sent_only_after_yes(fake: FakeTechLatam, tmp_path: Path, answer: bool, sent: bool) -> None:
    script, console = Script("openai", [openai_reply("propose_profile", PROPOSAL)]), Console([answer])
    assert await run(fake, script, console, conf(tmp_path), "profile", cv=CV) == 0
    assert console.questions == ["Send this profile to the job server?"]
    assert "~ skills:" in console.text and "+ seniority:" in console.text
    assert fake.writes() == ([("set_profile", PROPOSAL)] if sent else [])
    cv_text = CV.read_text()
    assert all(cv_text[:40] not in str(args) for _, args in fake.calls)  # the CV never goes to the server


@pytest.mark.anyio
async def test_profile_respects_the_30_day_limit_without_a_model_call(fake: FakeTechLatam, tmp_path: Path) -> None:
    fake.next_cv_upload_at = datetime.now(UTC) + timedelta(days=12)
    script, console = Script("openai", []), Console([True])
    assert await run(fake, script, console, conf(tmp_path), "profile", cv=CV) == 0
    assert "can change again from" in console.text and not script.requests and not fake.writes()


@pytest.mark.anyio
async def test_invalid_profile_is_never_sent(fake: FakeTechLatam, tmp_path: Path) -> None:
    bad = openai_reply("propose_profile", {"schema": "profile.v1", "years_experience": 99, "notes": "x"})
    script, console = Script("openai", [bad] * 3), Console([True])
    assert await run(fake, script, console, conf(tmp_path), "profile", cv=CV) == 1
    assert "nothing was sent" in console.text and "invalid propose_profile arguments" in console.text
    assert not console.questions and not fake.writes()


# --- triage -------------------------------------------------------------------------------------

REPORT = """# Daily review
### 1. Senior Backend Engineer — Quetzal Payments
<!-- job: 0b9f6c1e-1a2b-4c3d-8e4f-000000000001 -->
**Agent's view:** Triage: save   (model text can't start a line)
Triage: save
### 2. Data Engineer — Andes Analytics
<!-- job: 0b9f6c1e-1a2b-4c3d-8e4f-000000000002 -->
Triage: discard needs Airflow
### 3. Platform Engineer — Pampa Cloud
<!-- job: 0b9f6c1e-1a2b-4c3d-8e4f-000000000005 -->
Triage: maybe
### 4. Mobile Developer — Caribe Apps
<!-- job: 0b9f6c1e-1a2b-4c3d-8e4f-000000000006 -->
Triage:
"""


def test_parse_marks() -> None:
    changes, problems = triage.parse(REPORT)
    assert [(c.job_id[-1], c.status, c.reason) for c in changes] == [
        ("1", "saved", None),
        ("2", "discarded", "needs Airflow"),
    ]
    assert problems == ["line 11: unknown mark 'maybe' (use save, discard or discard <reason>); skipped"]


@pytest.mark.anyio
@pytest.mark.parametrize(("answer", "writes"), [(True, 2), (False, 0)])
async def test_one_confirmation_for_exactly_the_listed_batch(
    fake: FakeTechLatam, tmp_path: Path, answer: bool, writes: int
) -> None:
    path = tmp_path / "r.md"
    path.write_text(REPORT)
    console = Console([answer, True])
    assert await run(fake, Script("openai", []), console, conf(tmp_path), "triage", report=path) == 0
    assert console.questions == ["Apply these 2 changes?"]
    assert len(fake.writes()) == writes
    assert all(args["status"] in ("saved", "discarded") for _, args in fake.writes())


@pytest.mark.anyio
async def test_a_failed_change_does_not_hide_the_others(fake: FakeTechLatam, tmp_path: Path) -> None:
    fake.fail_status_for = {"0b9f6c1e-1a2b-4c3d-8e4f-000000000001"}
    path = tmp_path / "r.md"
    path.write_text(REPORT)
    console = Console([True])
    assert await run(fake, Script("openai", []), console, conf(tmp_path), "triage", report=path) == 1
    assert "FAILED  saved" in console.text and "ok  discarded" in console.text
