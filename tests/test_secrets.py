"""SC-007: no secret appears in any file or output the agent writes, across every command."""

from pathlib import Path

import pytest

from tests.conftest import FAKE_KEY, FAKE_TOKEN
from tests.fake_server import FakeTechLatam
from tests.helpers import Console, Script
from tests.synthetic import anthropic_reply
from tests.test_flows import CV, PROPOSAL, REPORT, conf, run


@pytest.mark.anyio
async def test_no_secret_in_outputs(fake: FakeTechLatam, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    c = conf(tmp_path, provider="anthropic", model="claude-sonnet-5-5")
    note = {"fit": "ok", "met": [], "missing": [], "questions": []}
    console = Console([True, True])
    await run(fake, Script("anthropic", [anthropic_reply(text="OK")]), console, c, "check")
    await run(fake, Script("anthropic", [anthropic_reply("propose_profile", PROPOSAL)]), console, c, "profile", cv=CV)
    await run(fake, Script("anthropic", [anthropic_reply("record_fit", note)] * 5), console, c, "review")
    (tmp_path / "r.md").write_text(REPORT)
    await run(fake, Script("anthropic", []), console, c, "triage", report=tmp_path / "r.md")
    captured = capsys.readouterr()
    written = [p.read_text("utf-8", "replace") for p in tmp_path.rglob("*") if p.is_file()]
    for text in [console.text, captured.out, captured.err, str(fake.calls), *written]:
        assert FAKE_KEY not in text and FAKE_TOKEN not in text
    assert len(written) >= 2  # the report and the triage input were scanned
