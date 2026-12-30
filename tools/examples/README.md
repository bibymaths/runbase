# Tool Integration Templates

This directory contains **eleven canonical integration templates**, one for each
combination of runtime type and install mode that Runbase supports.

| Directory | Runtime | Install mode | Runner class |
|-----------|---------|--------------|--------------|
| `python-submodule/` | `python` | `submodule` | `PythonSubmoduleRunner` |
| `python-pypi/` | `python` | `pypi` | `PythonPypiRunner` |
| `cpp-submodule/` | `cpp` | `submodule` | `CppSubmoduleRunner` |
| `cpp-binary/` | `cpp` | `binary` | `CppBinaryRunner` |
| `python-env-script/` | `python` | `env-script` | `EnvScriptRunner` |
| `executable/` | any (`shell` here) | `executable` | `ExecutableRunner` |
| `rust-cargo/` | `rust` | `cargo` | `CargoRunner` |
| `java-jar/` | `java` | `jar` | `JarRunner` |
| `r-script/` | `r` | `r-script` | `RScriptRunner` |
| `julia-project/` | `julia` | `julia-project` | `JuliaRunner` |
| `container/` | any (`shell` here) | `container` | `ContainerRunner` |

`after-job-hook/` is not a tool but an after-job hook: it writes a JSON
manifest of a finished job's outputs (see its README).

Each directory contains:

- **`tool.json`** — the registration manifest loaded by the platform
- **`install.sh`** — installs / validates the tool's runtime dependency
- **`README.md`** — per-template usage and extension guide
- Source code where applicable (Python package or C++ project)

---

## How tool registration works

### 1. Write a `tool.json`

```jsonc
{
  "slug": "my-tool",               // unique identifier used in API calls
  "name": "My Tool",
  "description": "What it does",
  "runtime_type": "python",        // "python" | "cpp"
  "install_mode": "submodule",     // "submodule" | "pypi" | "binary"
  "source_reference": "./tools/examples/python-submodule",
  "entrypoint": "python -m my_tool",
  "version": "1.0.0",
  "default_command_template": "python -m my_tool --input ${input_file} --output ${workdir}/result.txt",
  "input_schema_json": { ... },
  "output_schema_json": { ... },
  "artifact_rules_json": { "patterns": ["*.txt", "*.json"] },
  "resource_defaults_json": { "timeout_seconds": 300, "memory_mb": 512 }
}
```

Commands run without a shell: no `>`, `|` or `&&`. A tool writes its outputs
as files in `${workdir}`, or prints them (stdout is kept as the job's logs).
`apps/api/tests/test_examples.py` checks every example here.

### 2. Register via the API

Registering a tool needs an admin's login (`$TOKEN`, see
[Start a new project](../../docs/new-project.md)):

```bash
curl -X POST http://localhost:8000/tools \
  -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' \
  -d @tool.json
```

Or from the command line, which needs no login: it writes to the database
and records the change in the audit log as the user `cli`:

```bash
cd apps/api
uv run python -m app.tools register ../../tools/examples/<template>   # one
uv run python -m app.tools register --all ../../tools/examples         # all of them
```

### 3. Validate the config

The runner exposes a `validate_config(tool)` static method that returns a list
of problem strings (empty list = valid).  Call it before submitting jobs to
catch misconfiguration early:

```python
from app.runners.registry import get_runner

runner = get_runner(tool.runtime_type, tool.install_mode)
problems = runner.validate_config(tool)
if problems:
    raise ValueError(f"Tool config invalid: {problems}")
```

### 4. Install the tool's dependency

```bash
cd tools/examples/<template>
bash install.sh
```

### 5. Submit a job

```bash
curl -X POST http://localhost:8000/jobs \
  -H 'Content-Type: application/json' \
  -d '{"tool_slug": "my-tool", "input_json": {"input_file": "/data/input.fasta"}}'
```

---

## Runner lifecycle

Every runner follows the same four-step template-method pattern:

| Step | Method | What it does |
|------|--------|--------------|
| 1 | `prepare_workdir(job, tool)` | Create the job working directory; validate runtime assumptions (binary exists, source dir present, …) |
| 2 | `render_command(tool, job_input)` | Substitute `${variable}` placeholders from `default_command_template` using job inputs and built-in vars (`${workdir}`) |
| 3 | `execute(job_id, db_url)` | Delegate to `BaseRunner.run()`: manage job status transitions, run the subprocess, stream logs to the DB |
| 4 | `collect_artifacts(job, workdir)` | Harvest output files from the working directory using `artifact_rules_json` glob patterns |

---

## Template descriptions

### `python-submodule`

Use when your tool is a Python package checked into the repository (or linked
as a git submodule).

- **Key fields:** `source_reference` (path to the package root), `default_command_template`
- **Validation:** `source_reference` and at least one of `default_command_template` / `entrypoint` must be set
- **Installation:** `pip install -e <source_reference>`

### `python-pypi`

Use when your tool is a publicly released Python package on PyPI.

- **Key fields:** `package_name`, `version`, `default_command_template`
- **Validation:** `package_name` or `entrypoint` must be set; at least one of `default_command_template` / `entrypoint` must be set
- **Installation:** `pip install <package_name>==<version>`
- **Auto-install:** if the package is not importable at job start, the runner installs it automatically

### `cpp-submodule`

Use when your tool is a C++ project compiled from source (CMake recommended).

- **Key fields:** `source_reference` (path to the CMake project), `executable_path` (path to the built binary), `default_command_template`
- **Validation:** both `source_reference` and `executable_path` must be set
- **Build:** `cmake .. && make` inside `<source_reference>/build/`
- **Auto-build:** if `executable_path` does not exist at job start, the runner triggers the build automatically

### `cpp-binary`

Use when your tool is a prebuilt binary already present on the host (e.g., a
system utility or a pre-downloaded release binary).

- **Key fields:** `executable_path`
- **Validation:** `executable_path` must be set, must exist, and must be executable
- **Installation:** `install.sh` validates that the binary is present; replace with download/unpack steps as needed

---

## Extending the registry

To add a completely new runtime/install combination:

```python
from app.runners.base import BaseRunner
from app.runners.registry import register_runner

class MyCustomRunner(BaseRunner):
    def validate_config(self, tool): ...
    def prepare_workdir(self, job, tool): ...
    def render_command(self, tool, job_input): ...
    def execute(self, job_id, db_url): self.run(job_id, db_url)
    def collect_artifacts(self, job, workdir): ...

register_runner("mylang", "mypkg", MyCustomRunner)
```

Call `register_runner` at application startup (e.g., in `app/main.py`) so the
runner is available to the scheduler.
