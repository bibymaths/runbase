"""Example after-job hook: write a JSON manifest of a finished job's outputs.

The manifest is stored next to the artifacts, under
``manifests/<public_id>.json`` in the configured storage (local files or S3),
so whatever consumes the outputs (a registry, an index, a notebook) can read
one file instead of asking the API.

Use it without installing anything, from the worker's environment:

    AFTER_JOB_HOOKS=manifest_hook:write_manifest
    PYTHONPATH=tools/examples/after-job-hook

or install this folder (pip install -e tools/examples/after-job-hook), which
registers it through the "platform.hooks" entry point.
"""

from __future__ import annotations

import json

OUTPUT_FIELDS = ("file_name", "storage_key", "mime_type", "size_bytes", "sha256")


def write_manifest(ctx) -> None:
    """Store manifests/<public_id>.json: the job, its tool, inputs and outputs."""
    manifest = {
        "job": {
            key: ctx.job[key]
            for key in ("id", "public_id", "status", "exit_code", "started_at", "finished_at")
        },
        "tool": ctx.tool,
        "inputs": ctx.inputs,
        "outputs": [
            {
                key: a[key]
                for key in ("file_name", "storage_key", "mime_type", "size_bytes", "sha256")
            }
            for a in ctx.artifacts
        ],
    }
    body = json.dumps(manifest, indent=2, sort_keys=True).encode()
    ctx.storage.put(f"manifests/{ctx.job['public_id']}.json", body)


# Only succeeded jobs have outputs worth listing (this is also the default).
write_manifest.events = ("succeeded",)
