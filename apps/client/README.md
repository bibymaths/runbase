# runbase-client

A Python client and command line for a Runbase API: log in, register tools,
submit jobs, sweeps and pipelines, follow their output and fetch their
outputs and provenance. One dependency, `httpx`.

```bash
pip install -e apps/client        # or: uv pip install -e apps/client
runbase login --url http://localhost:8000 --username ada@example.org
runbase submit example-env-script -i values=1,2,6 -i label=demo --follow
runbase fetch 1a2b3c4d --dest results/ --ro-crate
```

```python
from jobclient import Client

api = Client("http://localhost:8000")
api.login("ada@example.org", "…")
job = api.submit("example-env-script", {"values": "1,2,6"})
for chunk in api.follow(job["public_id"]):
    print(chunk["content"], end="")
api.fetch(job["public_id"], "results/")
```

See [the docs](../../docs/client.md). Its tests run with the API's
(`apps/api/tests/test_client.py`), against the app in-process.
