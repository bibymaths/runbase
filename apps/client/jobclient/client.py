"""The API, from Python: log in, register tools, submit jobs, sweeps and
pipelines, follow logs and fetch outputs.

    from jobclient import Client

    api = Client("http://localhost:8000")
    api.login("ada@example.org", "…")
    job = api.submit("example-env-script", {"values": "1,2,6"})
    for chunk in api.follow(job["public_id"]):
        print(chunk["content"], end="")
    api.fetch(job["public_id"], "results/")
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx

FINISHED = {"succeeded", "failed", "cancelled", "timed_out"}


class APIError(Exception):
    """The API answered with an error: its status, message and details."""

    def __init__(self, status: int, detail: str, errors: list[dict] | None = None):
        self.status = status
        self.detail = detail
        self.errors = errors or []
        lines = [f"{status}: {detail}"]
        lines += [f"  {e.get('path') or '(inputs)'}: {e.get('message')}" for e in self.errors]
        super().__init__("\n".join(lines))


class Client:
    """A client for one API. ``http`` may be any ``httpx.Client`` (the tests pass
    the app's TestClient); by default one is made for ``base_url``."""

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        token: str | None = None,
        *,
        http: httpx.Client | None = None,
        timeout: float = 30.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.http = http or httpx.Client(base_url=self.base_url, timeout=timeout)
        self.token = token

    # ── Plumbing ────────────────────────────────────────────────────────────

    @property
    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @staticmethod
    def _check(r: httpx.Response) -> httpx.Response:
        if r.is_success:
            return r
        try:
            body = r.json()
        except ValueError:
            body = {}
        detail = body.get("detail") if isinstance(body, dict) else None
        raise APIError(r.status_code, str(detail or r.reason_phrase), body.get("errors"))

    def _get(self, path: str, **params: Any) -> Any:
        clean = {k: v for k, v in params.items() if v is not None}
        return self._check(self.http.get(path, params=clean, headers=self._headers)).json()

    def _post(self, path: str, body: Any = None) -> Any:
        return self._check(self.http.post(path, json=body, headers=self._headers)).json()

    # ── Login ───────────────────────────────────────────────────────────────

    def login(self, username: str, password: str) -> str:
        """Log in; the token is kept on the client and returned."""
        body = self._post("/auth/login", {"username": username, "password": password})
        self.token = body["access_token"]
        return self.token

    def me(self) -> dict:
        return self._get("/auth/me")

    # ── Tools ───────────────────────────────────────────────────────────────

    def tools(self) -> list[dict]:
        return self._get("/tools", per_page=100)["items"]

    def tool(self, slug: str) -> dict:
        return self._get(f"/tools/{slug}")

    def register_tool(self, data: dict | str | Path) -> dict:
        """Register a tool from a dict or a tool.json path (admins)."""
        if not isinstance(data, dict):
            data = json.loads(Path(data).read_text())
        return self._post("/tools", data)

    # ── Jobs ────────────────────────────────────────────────────────────────

    def submit(
        self,
        tool: str,
        inputs: dict | None = None,
        *,
        depends_on: list[str] | None = None,
        timeout_seconds: int | None = None,
    ) -> dict:
        body: dict[str, Any] = {"tool_slug": tool, "input_json": inputs or {}}
        if depends_on:
            body["depends_on"] = depends_on
        if timeout_seconds:
            body["timeout_seconds"] = timeout_seconds
        return self._post("/jobs", body)

    def job(self, public_id: str) -> dict:
        return self._get(f"/jobs/{public_id}")

    def jobs(self, status: str | None = None, per_page: int = 20) -> list[dict]:
        return self._get("/jobs", status=status, per_page=per_page)["items"]

    def cancel(self, public_id: str) -> dict:
        return self._post(f"/jobs/{public_id}/cancel")

    def wait(self, public_id: str, *, timeout: float | None = None, every: float = 2.0) -> dict:
        """Poll until the job has finished; the job. TimeoutError after ``timeout`` s."""
        start = time.monotonic()
        while True:
            job = self.job(public_id)
            if job["status"] in FINISHED:
                return job
            if timeout is not None and time.monotonic() - start > timeout:
                raise TimeoutError(f"Job {public_id} is still {job['status']}.")
            time.sleep(every)

    def logs(self, public_id: str, stream: str | None = None) -> str:
        """The job's output so far, in order (all streams, or one)."""
        chunks = self._get(f"/jobs/{public_id}/logs", stream=stream, per_page=1000)
        items = chunks["items"] if isinstance(chunks, dict) else chunks
        return "".join(c.get("content") or "" for c in items)

    def follow(self, public_id: str) -> Iterator[dict]:
        """Each log chunk as it arrives, until the job ends (Server-Sent Events)."""
        with self.http.stream(
            "GET",
            f"/jobs/{public_id}/logs/stream",
            headers={**self._headers, "Accept": "text/event-stream"},
        ) as r:
            if not r.is_success:
                r.read()
                self._check(r)
            event, data = "message", ""
            for line in r.iter_lines():
                if line.startswith("event: "):
                    event = line[7:]
                elif line.startswith("data: "):
                    data += line[6:]
                elif line == "":
                    if data and event == "message":
                        yield json.loads(data)
                    if event == "done":
                        return
                    event, data = "message", ""

    def artifacts(self, public_id: str) -> list[dict]:
        return self._get(f"/jobs/{public_id}/artifacts")

    def download(self, artifact_id: str, dest: str | Path) -> Path:
        """Save one artifact into ``dest`` (a folder) under its name; the path."""
        meta = self._get(f"/artifacts/{artifact_id}")
        target = Path(dest) / Path(meta.get("file_name") or artifact_id).name
        return self._save(f"/artifacts/{artifact_id}/download", target)

    def fetch(self, public_id: str, dest: str | Path) -> list[Path]:
        """Save all of a job's artifacts into ``dest``; their paths."""
        return [self.download(a["id"], dest) for a in self.artifacts(public_id)]

    def ro_crate(self, public_id: str, dest: str | Path) -> Path:
        """Save the job's provenance as an RO-Crate zip into ``dest``."""
        return self._save(f"/jobs/{public_id}/ro-crate", Path(dest) / f"{public_id}-ro-crate.zip")

    def _save(self, path: str, target: Path) -> Path:
        target.parent.mkdir(parents=True, exist_ok=True)
        with self.http.stream("GET", path, headers=self._headers) as r:
            if not r.is_success:
                r.read()
                self._check(r)
            with open(target, "wb") as out:
                for chunk in r.iter_bytes():
                    out.write(chunk)
        return target

    # ── Sweeps and pipelines ────────────────────────────────────────────────

    def sweep(
        self,
        tool: str,
        *,
        grid: dict[str, list] | None = None,
        input_sets: list[dict] | None = None,
        inputs: dict | None = None,
        name: str | None = None,
    ) -> dict:
        body: dict[str, Any] = {"tool_slug": tool, "inputs": inputs or {}, "name": name}
        if grid is not None:
            body["grid"] = grid
        if input_sets is not None:
            body["input_sets"] = input_sets
        return self._post("/sweeps", body)

    def sweep_status(self, public_id: str) -> dict:
        return self._get(f"/sweeps/{public_id}")

    def pipeline(self, steps: list[dict]) -> dict[str, str]:
        """Submit named steps (name, tool_slug, input_json, after); each step's job id."""
        return self._post("/pipelines", {"steps": steps})["jobs"]
