# Tool Integration

AlgoCell supports four types of tool integration, covering Python and C++ runtimes with different installation strategies.

---

## Runner selection matrix

| Runtime type | Install mode | Runner class | Use case |
|---|---|---|---|
| `python` | `submodule` | `PythonSubmoduleRunner` | Python tool checked into the repo as a git submodule |
| `python` | `pypi` | `PythonPypiRunner` | Python tool available on PyPI |
| `cpp` | `submodule` | `CppSubmoduleRunner` | C++ tool built from source via git submodule |
| `cpp` | `binary` | `CppBinaryRunner` | Pre-compiled C++ binary |

---

## Tool registration

Tools are registered via the API or programmatically. Each tool has a manifest that describes how to install, configure, and execute it.

### `POST /tools`

```json
{
  "slug": "sequence-aligner",
  "name": "Sequence Aligner",
  "description": "Pairwise sequence alignment using Needleman-Wunsch",
  "runtime_type": "python",
  "install_mode": "submodule",
  "source_reference": "./tools/examples/python-submodule",
  "entrypoint": "python -m aligner",
  "version": "1.0.0",
  "default_command_template": "python -m aligner --sequence-a ${sequence_a} --sequence-b ${sequence_b} --algorithm ${algorithm} --output ${workdir}/result.txt",
  "input_schema_json": {
    "type": "object",
    "properties": {
      "sequence_a": { "type": "string" },
      "sequence_b": { "type": "string" },
      "algorithm": { "type": "string", "enum": ["global", "local"] }
    },
    "required": ["sequence_a", "sequence_b"]
  },
  "output_schema_json": {
    "type": "object",
    "properties": {
      "score": { "type": "number" },
      "alignment": { "type": "string" }
    }
  },
  "artifact_rules_json": ["*.txt", "*.json", "*.csv"],
  "resource_defaults_json": {
    "timeout_seconds": 300,
    "memory_mb": 512
  }
}
```

### Key fields

**`slug`** — globally unique URL-safe identifier. Used in API paths and job submissions.

**`runtime_type`** — `python` or `cpp`. Determines which runner family handles execution.

**`install_mode`** — `submodule`, `pypi`, or `binary`. Selects the specific runner within the runtime family.

**`source_reference`** — path or URL for the tool source. For submodules, a local path; for PyPI, the package name; for binaries, the executable path.

**`default_command_template`** — command string with `${variable}` placeholders that the runner substitutes at execution time via `render_command_template()`. The substitution context is built from:

| Variable source | Example | Description |
|---|---|---|
| Built-in | `${workdir}` | Absolute path to the job working directory |
| Job inputs | `${sequence_a}`, `${my_param}` | Each key from `input_json` submitted with the job |

Any unresolved `${…}` placeholder after substitution raises a `CommandRenderError` and the job fails before execution. Design templates so that every placeholder has a matching key in `input_schema_json`.

**`input_schema_json`** — JSON Schema that validates job inputs before execution.

**`artifact_rules_json`** — glob patterns for collecting output files. Can be a list of patterns or a dict with a `patterns` key. If omitted, the runner collects all files in the working directory.

**`resource_defaults_json`** — default timeout and memory limits applied to jobs unless overridden.

---

## Example tool layouts

### Python submodule

```text
tools/examples/python-submodule/
├── pyproject.toml
├── aligner/
│   ├── __init__.py
│   └── __main__.py
└── README.md
```

The tool is a standard Python package invoked via `python -m aligner`. The runner:

1. Creates a temporary working directory.
2. Writes the input JSON to a file.
3. Renders the command template with variable substitution.
4. Executes the command in a subprocess with sanitized environment.
5. Collects matching output files as artifacts.

### Python PyPI

```text
tools/examples/python-pypi/
└── tool.json          # manifest describing the PyPI package
```

The runner:

1. Creates a virtual environment in the working directory.
2. Installs the package from PyPI: `pip install {package_name}`.
3. Runs the entrypoint command.
4. Collects artifacts.

### C++ submodule

```text
tools/examples/cpp-submodule/
├── CMakeLists.txt
├── src/
│   └── main.cpp
└── README.md
```

The runner:

1. Compiles the source using `cmake` and `make` (or the configured build system).
2. Runs the resulting binary.
3. Collects artifacts.

### C++ binary

```text
tools/examples/cpp-binary/
├── bin/
│   └── my_tool         # pre-compiled binary
└── README.md
```

The runner:

1. Verifies the binary exists and is executable.
2. Runs it directly.
3. Collects artifacts.

---

## Tool versioning

Tools support version tracking through the `tool_versions` table. Each version records:

- **`version_label`** — semantic version string (e.g., `1.2.0`)
- **`install_manifest_json`** — version-specific installation config
- **`command_template`** — override command for this version
- **`compatibility_notes`** — free-text notes about breaking changes

### Adding a version

```
POST /tools/{slug}/versions
```

```json
{
  "version_label": "2.0.0",
  "command_template": "python -m aligner --v2 --input ${input_file}",
  "compatibility_notes": "Breaking: new input format; --algorithm flag removed"
}
```

### Listing versions

```
GET /tools/{slug}/versions
```

Returns versions ordered by `created_at` descending (newest first).

---

## Runner validation

Each runner class provides a `validate_config(tool)` static method that checks whether a tool's configuration is valid for that runner. This returns a list of problems:

```python
problems = PythonSubmoduleRunner.validate_config(tool)
# e.g., ["source_reference is required for submodule install mode"]
```

Validation is called during tool registration and before job submission.

---

## Extending with new runners

To add a new runner type:

1. **Create a runner class** in `app/runners/` that extends `BaseRunner`.
2. **Implement** the four template methods: `prepare_workdir`, `render_command`, `collect_artifacts`, `execute`.
3. **Register** the runner in the registry:

```python
# app/runners/registry.py
from app.runners.my_runner import MyRunner

register_runner("python", "conda", MyRunner)
```

4. **Add the install mode** to the `InstallMode` enum in `app/core/enums.py`.
5. **Update the schema** `CHECK` constraint if adding new values.

The runner inherits all of `BaseRunner`'s infrastructure: status transitions, log streaming, timeout enforcement, artifact collection, and environment sanitization.
