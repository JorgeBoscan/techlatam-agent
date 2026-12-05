"""Record and replay model HTTP exchanges, so tests and evals run the real adapters with no network.

A cassette is a JSON file: the ordered list of requests (body only) and responses. Headers are never
stored, so API keys can't end up in a fixture. `lib` is the httpx2 module both SDKs use.
"""

import hashlib
import json
import time
from pathlib import Path
from types import ModuleType
from typing import Any

from techlatam_agent.model import ModelError


class CassetteError(ModelError):
    """The run asked for something the recording doesn't hold."""


def _canonical(body: bytes) -> Any:
    try:
        return json.loads(body) if body else None
    except ValueError:
        return body.decode("utf-8", "replace")


def _sha(method: str, path: str, body: Any) -> str:
    raw = json.dumps([method, path, body], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


class Cassette:
    def __init__(self, path: Path, *, record: bool = False, real: Any = None) -> None:
        """`real` answers while recording (default: the network)."""
        self.path = path
        self.record = record
        self.real = real
        self.entries: list[dict[str, Any]] = [] if record else json.loads(path.read_text("utf-8"))["entries"]
        self.used = 0
        # Why the last replay failed. SDKs wrap transport errors in their own, so the cause is kept here too.
        self.failure: str | None = None

    @property
    def elapsed_ms(self) -> int:
        """Recorded time of the exchanges replayed (or recorded) so far."""
        return sum(int(e["elapsed_ms"]) for e in self.entries[: self.used])

    def transport(self, lib: ModuleType) -> Any:
        """An async transport for `lib` (the httpx2 module) that replays or records this cassette."""
        if not self.record:
            return lib.MockTransport(lambda request: self._replay(lib, request))
        real = self.real or lib.AsyncHTTPTransport()
        cassette = self

        class _Recorder(lib.AsyncBaseTransport):  # type: ignore[misc,name-defined]
            async def handle_async_request(self, request: Any) -> Any:
                start = time.monotonic()
                response = await real.handle_async_request(request)
                body = await response.aread()
                cassette._add(request, response.status_code, body, int((time.monotonic() - start) * 1000))
                return lib.Response(response.status_code, headers={"content-type": "application/json"}, content=body)

        return _Recorder()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"entries": self.entries}, indent=1, ensure_ascii=False, sort_keys=True)
        self.path.write_text(text + "\n", "utf-8")

    def _add(self, request: Any, status: int, body: bytes, elapsed_ms: int) -> None:
        req = _canonical(request.content)
        self.entries.append(
            {
                "request_sha256": _sha(request.method, request.url.path, req),
                "method": request.method,
                "path": request.url.path,
                "request": req,
                "status": status,
                "response": _canonical(body),
                "elapsed_ms": elapsed_ms,
            }
        )
        self.used = len(self.entries)

    def _replay(self, lib: ModuleType, request: Any) -> Any:
        try:
            return self._next(lib, request)
        except CassetteError as err:
            self.failure = str(err)
            raise

    def _next(self, lib: ModuleType, request: Any) -> Any:
        sha = _sha(request.method, request.url.path, _canonical(request.content))
        if self.used >= len(self.entries):
            raise CassetteError(
                f"{self.path.name}: the run made more model calls than were recorded. Run make eval-live."
            )
        entry = self.entries[self.used]
        if entry["request_sha256"] != sha:
            raise CassetteError(
                f"{self.path.name}: call {self.used + 1} differs from the recording (prompt or adapter changed). "
                "Run make eval-live to record again."
            )
        self.used += 1
        return lib.Response(entry["status"], json=entry["response"])
