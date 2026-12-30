"""The command line: runbase login | tools | submit | status | logs | fetch | sweep.

    runbase login --url http://localhost:8000 --username ada@example.org
    runbase submit example-env-script --input values=1,2,6 --input label=demo --follow
    runbase fetch 1a2b3c4d --dest results/ --ro-crate

``--input name=value`` takes the value as JSON when it parses (3, true,
[1,2]), else as text. The login is kept per API URL in
~/.config/jobclient/credentials.json (JOBCLIENT_CONFIG overrides the path);
JOBCLIENT_URL and JOBCLIENT_TOKEN override the URL and the token.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from typing import Any

from jobclient.client import APIError, Client

DEFAULT_URL = "http://localhost:8000"


def config_path() -> Path:
    if os.environ.get("JOBCLIENT_CONFIG"):
        return Path(os.environ["JOBCLIENT_CONFIG"])
    base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "jobclient" / "credentials.json"


def _load() -> dict[str, Any]:
    path = config_path()
    return json.loads(path.read_text()) if path.is_file() else {}


def _save(data: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))
    path.chmod(0o600)  # it holds tokens


def _value(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        return text


def _pairs(items: list[str] | None, what: str) -> dict[str, Any]:
    out = {}
    for item in items or []:
        name, sep, value = item.partition("=")
        if not sep or not name:
            raise SystemExit(f"error: {what} must be name=value, not {item!r}")
        out[name] = _value(value)
    return out


def client_for(args: argparse.Namespace, http=None) -> Client:
    saved = _load()
    url = args.url or os.environ.get("JOBCLIENT_URL") or saved.get("default") or DEFAULT_URL
    token = os.environ.get("JOBCLIENT_TOKEN") or saved.get("tokens", {}).get(url)
    return Client(url, token, http=http)


def cmd_login(api: Client, args) -> int:
    password = sys.stdin.readline().rstrip("\n") if args.password_stdin else getpass.getpass()
    api.login(args.username, password)
    data = _load()
    data.setdefault("tokens", {})[api.base_url] = api.token
    data["default"] = api.base_url
    _save(data)
    print(f"Logged in to {api.base_url} as {api.me()['email']}.")
    return 0


def cmd_tools(api: Client, args) -> int:
    for t in api.tools():
        print(f"{t['slug']:<32} {t['name']}")
    return 0


def _print_job(job: dict) -> None:
    line = f"{job['public_id']}  {job['status']}"
    if job.get("exit_code") is not None:
        line += f"  exit {job['exit_code']}"
    if job.get("failure_reason"):
        line += f"  {job['failure_reason']}"
    print(line)


def _follow(api: Client, public_id: str) -> dict:
    for chunk in api.follow(public_id):
        stream = sys.stderr if chunk.get("stream_type") == "stderr" else sys.stdout
        stream.write(chunk.get("content") or "")
        stream.flush()
    return api.job(public_id)


def cmd_submit(api: Client, args) -> int:
    inputs = json.loads(Path(args.json).read_text()) if args.json else {}
    inputs.update(_pairs(args.input, "--input"))
    job = api.submit(args.tool, inputs, depends_on=args.after, timeout_seconds=args.timeout)
    if not (args.wait or args.follow):
        print(job["public_id"])
        return 0
    job = _follow(api, job["public_id"]) if args.follow else api.wait(job["public_id"])
    _print_job(job)
    return 0 if job["status"] == "succeeded" else 1


def cmd_status(api: Client, args) -> int:
    _print_job(api.job(args.job))
    return 0


def cmd_logs(api: Client, args) -> int:
    if args.follow:
        _follow(api, args.job)
    else:
        sys.stdout.write(api.logs(args.job))
    return 0


def cmd_fetch(api: Client, args) -> int:
    for path in api.fetch(args.job, args.dest):
        print(path)
    if args.ro_crate:
        print(api.ro_crate(args.job, args.dest))
    return 0


def cmd_sweep(api: Client, args) -> int:
    grid = {
        k: (v if isinstance(v, list) else [_value(x) for x in str(v).split(",")])
        for k, v in _pairs(args.grid, "--grid").items()
    }
    sweep = api.sweep(args.tool, grid=grid, inputs=_pairs(args.input, "--input"), name=args.name)
    print(f"{sweep['public_id']}  {sweep['total']} jobs")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=Path(sys.argv[0]).name or "runbase", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--url", help=f"The API (default: the last login, or {DEFAULT_URL})")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("login", help="Log in and keep the token")
    p.add_argument("--username", required=True)
    p.add_argument("--password-stdin", action="store_true")
    p.set_defaults(run=cmd_login)

    sub.add_parser("tools", help="List the tools").set_defaults(run=cmd_tools)

    p = sub.add_parser("submit", help="Submit a job")
    p.add_argument("tool")
    p.add_argument("--input", "-i", action="append", metavar="NAME=VALUE")
    p.add_argument("--json", metavar="FILE", help="Inputs from a JSON file")
    p.add_argument("--after", action="append", metavar="JOB", help="Wait for this job")
    p.add_argument("--timeout", type=int, metavar="SECONDS")
    p.add_argument("--wait", action="store_true", help="Wait until it finishes")
    p.add_argument("--follow", "-f", action="store_true", help="Print its output as it runs")
    p.set_defaults(run=cmd_submit)

    p = sub.add_parser("status", help="A job's status")
    p.add_argument("job")
    p.set_defaults(run=cmd_status)

    p = sub.add_parser("logs", help="A job's output")
    p.add_argument("job")
    p.add_argument("--follow", "-f", action="store_true")
    p.set_defaults(run=cmd_logs)

    p = sub.add_parser("fetch", help="Save a job's outputs")
    p.add_argument("job")
    p.add_argument("--dest", default=".")
    p.add_argument("--ro-crate", action="store_true", help="Also its provenance (RO-Crate)")
    p.set_defaults(run=cmd_fetch)

    p = sub.add_parser("sweep", help="Run a tool over a grid of inputs")
    p.add_argument("tool")
    p.add_argument("--grid", "-g", action="append", required=True, metavar="NAME=V1,V2,...")
    p.add_argument("--input", "-i", action="append", metavar="NAME=VALUE")
    p.add_argument("--name")
    p.set_defaults(run=cmd_sweep)
    return parser


def main(argv: list[str] | None = None, http=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(client_for(args, http), args)
    except APIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2 if exc.status in (401, 403) else 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
