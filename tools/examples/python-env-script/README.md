# Example: a script in a uv environment (`env-script`)

`summarise.py` summarises a list of numbers and writes `summary.json`. It runs
inside this folder's uv project (`pyproject.toml`, pinned by `uv.lock`), the
way a real tool would call a library its project depends on.

## Register and run it

From the repository root, with an admin's token (`$AUTH`, see
[Start a new project](../../../docs/new-project.md)):

```bash
curl -X POST http://localhost:8000/tools -H "$AUTH" -H 'Content-Type: application/json' \
    -d @tools/examples/python-env-script/tool.json
curl -X POST http://localhost:8000/jobs -H "$AUTH" -H 'Content-Type: application/json' \
    -d '{"tool_slug": "example-env-script", "input_json": {"values": "1,2,6", "label": "demo"}}'
```

The worker runs
`uv run --project <repo>/tools/examples/python-env-script --frozen python <...>/summarise.py --values 1,2,6 --label demo`
in the job's folder. The job keeps `summary.json` as an artifact, prints
`demo: n=3 mean=3.000` to its log, and records `uv.lock`'s SHA-256 in its
`env.resolved` event.

The worker needs `uv` on its `PATH`. A pixi project works the same: put
`pixi.toml` and `pixi.lock` in the folder and set `package_name` to the
environment.

## Make your own

1. Make a project: `uv init --bare` (or `pixi init`), add your packages, and
   lock them (`uv lock`, `pixi lock`).
2. Write a script that reads its options (`--name value`) and writes its
   outputs into the current folder.
3. Copy `tool.json`, and set `source_reference`, `entrypoint` and the input
   schema.

For example, an instance of the template could run a phoskintime-models
`Study` script this way; that script and its project belong to the instance.
