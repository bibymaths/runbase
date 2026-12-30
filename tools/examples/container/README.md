# Example: a tool in a container image (`container`)

The tool is `wc` inside an Alpine image, pinned by its digest. The job's
working folder is mounted at `/work`, the container's working directory, so
the tool writes `counts.txt` there:

```bash
docker run --rm --name job-<id> --network none --user <uid>:<gid> --memory 256m \
  -v <workdir>:/work:Z -w /work -e TMPDIR=/work/tmp \
  docker.io/library/alpine@sha256:... sh -c 'printf %s "$1" | wc > counts.txt' count "<text>"
```

The input goes in as an argument (`$1`), never into the shell's script, so a
text with quotes or `;` is only text.

| Field | Meaning |
|---|---|
| `source_reference` | the image: a reference for Docker or Podman (pin it by `@sha256:` digest); for Apptainer a `.sif` file or a `docker://` URI |
| `default_command_template` | the command inside the container, `${workdir}` being `/work`; without one, the image's entrypoint runs with the inputs as options |
| `resource_defaults_json.container_engine` | `apptainer`, `podman` or `docker`; default `CONTAINER_ENGINE` (`auto`) |
| `resource_defaults_json.network` | `true` to give the container a network; none by default |
| `resource_defaults_json.memory_mb` | the container's memory (Docker, Podman) and the job's address space limit |

With Apptainer, which needs no root and runs inside SLURM jobs, turn the image
into a file first:

```bash
apptainer pull tools/examples/container/alpine.sif docker://docker.io/library/alpine@sha256:...
```

and set `source_reference` to `tools/examples/container/alpine.sif`.

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/container`.
