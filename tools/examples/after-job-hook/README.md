# Example: an after-job hook

`manifest_hook.write_manifest` runs after every job that succeeds and stores
`manifests/<public_id>.json` in the configured storage: the job, its tool, its
inputs, and each output's name, storage key, type, size and SHA-256.

```json
{
  "job": {"public_id": "1a2b3c4d", "status": "succeeded", "exit_code": 0, "...": "..."},
  "tool": {"slug": "example-env-script", "name": "...", "version": "0.1.0", "...": "..."},
  "inputs": {"values": "1,2,6"},
  "outputs": [{"file_name": "summary.json", "sha256": "…", "size_bytes": 120, "...": "..."}]
}
```

## Use it

Without installing anything, in `infra/.env` (the worker must be able to
import the module):

```bash
AFTER_JOB_HOOKS=manifest_hook:write_manifest
```

and start the worker with `PYTHONPATH=../../tools/examples/after-job-hook`
(from `apps/api`). Or install the folder into the worker's environment, which
registers it through the `platform.hooks` entry point (no setting needed):

```bash
cd apps/api
uv pip install -e ../../tools/examples/after-job-hook
```

Each run is an event on the job: `hook.ok`, or `hook.failed` / `hook.timeout`
with the reason. A hook never changes the job's status.

## Make your own

A hook is any callable that takes the `HookContext`
([execution backend](../../../docs/execution-backend.md#after-job-hooks)). Set
`events` to also run after failed or timed-out jobs. For example, an instance
could register a finished run's bundle elsewhere by calling `pkt-models
register` from a hook; that hook belongs to the instance.
