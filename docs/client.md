# Python client and command line

`apps/client` is a small typed client for the API and a command line on top
of it, for scripts, notebooks and the shell. It needs only `httpx`.

```bash
pip install -e apps/client        # or: uv pip install -e apps/client
```

## The command line

```bash
runbase login --url http://localhost:8000 --username ada@example.org
runbase tools
runbase submit example-env-script -i values=1,2,6 -i label=demo --follow
runbase status 1a2b3c4d
runbase logs 1a2b3c4d --follow
runbase fetch 1a2b3c4d --dest results/ --ro-crate
runbase sweep example-env-script -g values=1,2,3 -g label=a,b
```

| Command | Does |
|---|---|
| `login` | logs in (the password is asked for, or read with `--password-stdin`) and keeps the token for that URL |
| `tools` | lists the tools |
| `submit TOOL` | submits a job: `-i name=value` (repeatable), `--json FILE`, `--after JOB` (wait for a job), `--timeout`; `--wait` waits, `--follow` prints the output as it runs; the exit code is 0 only if the job succeeded |
| `status JOB`, `logs JOB` | a job's status; its output (`--follow` to follow it) |
| `fetch JOB` | saves its outputs into `--dest`, and with `--ro-crate` its provenance |
| `sweep TOOL` | one job per combination of `-g name=v1,v2,...`, plus `-i` inputs for all |

A value is read as JSON when it parses (`3`, `true`, `[1,2]`) and as text
otherwise. Logins are kept per API URL in `~/.config/jobclient/credentials.json`
(readable only by you); `JOBCLIENT_CONFIG` moves the file, and
`JOBCLIENT_URL` and `JOBCLIENT_TOKEN` override the URL and the token (for CI).
A project made from the template has the command under its own name.

## From Python

```python
from jobclient import APIError, Client

api = Client("http://localhost:8000")
api.login("ada@example.org", "…")

job = api.submit("example-env-script", {"values": "1,2,6"})
for chunk in api.follow(job["public_id"]):       # the output as it arrives
    print(chunk["content"], end="")
finished = api.wait(job["public_id"])            # or poll until it ends
paths = api.fetch(job["public_id"], "results/")  # its outputs
crate = api.ro_crate(job["public_id"], "results/")

sweep = api.sweep("example-env-script", grid={"values": ["1,2", "3,4"]})
jobs = api.pipeline([
    {"name": "prepare", "tool_slug": "make-data"},
    {"name": "fit", "tool_slug": "fit-model", "after": ["prepare"]},
])

try:
    api.submit("example-env-script", {"values": 3})
except APIError as err:
    print(err.status, err.errors)   # 422 [{'path': 'values', 'message': ...}]
```

Every call raises `APIError` (with `status`, `detail` and `errors`) when the
API answers with an error. `Client(..., http=...)` takes any `httpx.Client`;
the tests pass the app's own `TestClient`, so they need no server.
