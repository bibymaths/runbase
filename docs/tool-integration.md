# Tool Integration

Runbase runs tools in any language. `runtime_type` is a label for the tool's language (`python`, `cpp`, `rust`, `go`, `java`, `r`, `julia`, `shell`, ...: lower case, up to 20 characters); the install mode chooses how it runs. Python and C++ have runners of their own, and the `executable` mode runs a program in any language.

---

## Runner selection matrix

| Runtime type | Install mode | Runner class | Use case |
|---|---|---|---|
| `python` | `submodule` | `PythonSubmoduleRunner` | Python tool checked into the repo as a git submodule |
| `python` | `pypi` | `PythonPypiRunner` | Python tool available on PyPI |
| `cpp` | `submodule` | `CppSubmoduleRunner` | C++ tool built from source via git submodule |
| `cpp` | `binary` | `CppBinaryRunner` | Pre-compiled C++ binary |
| any | `env-script` | `EnvScriptRunner` | A Python, R or Julia script run inside a pixi or uv project's environment |
| any | `executable` | `ExecutableRunner` | A program in any language: Rust, Go, Fortran, C, a script with a shebang |
| `rust` | `cargo` | `CargoRunner` | A Rust crate built with `cargo build --release --locked`, then run |
| `java`, `kotlin`, ... | `jar` | `JarRunner` | A jar, or a Maven or Gradle project built into one, run with `java` |
| `r` | `r-script` | `RScriptRunner` | An R script with the packages an `renv.lock` pins |
| `julia` | `julia-project` | `JuliaRunner` | A Julia script in a project its `Manifest.toml` pins |
| any | `container` | `ContainerRunner` | A tool in an Apptainer, Podman or Docker image |

The worker picks the runner from this table for each job; see
[Execution backend](execution-backend.md#runner-registry).

## A program in any language (`executable`)

For a compiled program (Rust, Go, Fortran, C, ...) or a script with a shebang,
set `runtime_type` to its language and `install_mode` to `executable`:

| Field | Meaning |
|---|---|
| `executable_path` | a path (absolute, or relative to the repository root) or a name on the worker's `PATH` |
| `default_command_template` | optional: the command, with `${executable}`, `${name}` inputs and `${workdir}` |

Without a template, the job's inputs become options after the program
(`--name value`; `true` is a bare flag; a list repeats the option). A program
that is missing or not executable fails the job with that reason, as does any
runner's failed set-up (a failed install or build). See
`tools/examples/executable/`.

## Rust, built from source (`cargo`)

`source_reference` is the crate (with `Cargo.toml` and `Cargo.lock`), and
`package_name` the binary, by default the package's name. Before each job the
worker runs `cargo build --release --locked` into the tool's build folder,
`<storage>/builds/<slug>/`, which is kept: only the first job compiles. The
build sees the worker's `PATH`, `HOME`, `CARGO_HOME`, `RUSTUP_HOME` and proxy
settings, and no other variables, and has `BUILD_TIMEOUT_SECONDS`. A failed
build fails the job with cargo's last lines (the whole log is `build.log` in
the build folder). Each job records the `Cargo.lock` hash, `rustc --version`
and the binary's SHA-256. See `tools/examples/rust-cargo/`.

## Java and other JVM languages (`jar`)

`source_reference` is a `.jar` file, run as it is, or a project folder with
`pom.xml` (Maven) or `build.gradle(.kts)` (Gradle, through its `gradlew` when
it has one). A project is mirrored into the tool's build folder before each
job, so its own folder stays clean, and built there with
`mvn -B -q package -DskipTests` or `gradle --no-daemon -q build -x test`.
The build sees `JAVA_HOME`, `MAVEN_OPTS`, `MAVEN_ARGS`, `GRADLE_USER_HOME`
and `GRADLE_OPTS` besides `PATH`, `HOME` and the proxy settings.

| Field | Meaning |
|---|---|
| `entrypoint` | a project's jar, relative to it; default the one jar in `target/` or `build/libs/` |
| `package_name` | optional: a main class, run with `-cp` instead of `-jar` |
| `resource_defaults_json.java_options` | JVM options, a list; default `["-Xmx1g"]` |

The job runs `java <java_options> -jar <jar> <arguments>` with
`$JAVA_HOME/bin/java` when the worker has `JAVA_HOME`, else the `java` on
`PATH`. The arguments are the command template, or the inputs as options.
Each job records the Java version, the jar's SHA-256 and the build file's.

The JVM sizes its heap from the machine's memory unless told otherwise, and
then does not start inside the job's memory limit (`JOB_MEMORY_LIMIT_MB`,
4096 MiB by default, or the tool's `memory_mb`), which is why `-Xmx1g` is
the default. A larger heap needs a larger `memory_mb`; above about 2 GiB of
heap the JVM's other reservations need room too. See
`tools/examples/java-jar/`.

## R with renv (`r-script`)

`source_reference` is the project folder, with `renv.lock`, and `entrypoint`
the script in it. Before the first job with a given lock file the worker runs
`renv::restore()` into a library of its own,
`<storage>/builds/<slug>/library/<lock hash>/`; later jobs reuse it, a
changed lock gets a new one, and a failed restore is tried again by the next
job. The project's folder is not written to. The job runs `Rscript <script>
<arguments>` with that library on `R_LIBS`. Each job records the lock file's
SHA-256 and the R version.

The worker's R needs renv. The restore sees `R_LIBS`, `R_LIBS_USER`,
`R_LIBS_SITE`, `RENV_PATHS_ROOT` and `RENV_PATHS_CACHE` (set the last to share
downloaded packages between tools). R from conda-forge in a pixi
environment runs through `env-script` instead. See
`tools/examples/r-script/`.

## Julia projects (`julia-project`)

`source_reference` is the project, with `Project.toml` and `Manifest.toml`,
and `entrypoint` the script in it. Each tool has a Julia depot of its own,
`<storage>/builds/<slug>/depot`. Before the first job with a given manifest,
the worker runs `Pkg.instantiate()` and `Pkg.precompile()` into it; later
jobs reuse it, and a failed instantiate is tried again by the next job. The
job runs `julia --project=<project> --startup-file=no <script> <arguments>`
with `JULIA_DEPOT_PATH=<depot>:`. The trailing `:` adds Julia's bundled
depots but not the user's `~/.julia`, so a job sees only what the manifest
pins. The instantiate sees `JULIA_PKG_SERVER` (for a mirror) besides the
usual variables. Each job records the manifest's SHA-256 and the Julia
version. See `tools/examples/julia-project/`.

## Container images (`container`)

`source_reference` is the image: a reference for Docker or Podman, best
pinned by digest (`docker.io/library/alpine@sha256:...`), or for Apptainer a
`.sif` file (absolute, or relative to the repository) or a URI it pulls
itself (`docker://...`). The engine is the tool's
`resource_defaults_json.container_engine`, else `CONTAINER_ENGINE`: `auto`
takes the first installed of `apptainer`, `podman` and `docker`. Apptainer
comes first because it needs no root and runs inside SLURM jobs.

| | Docker | Podman | Apptainer |
|---|---|---|---|
| Job folder | `-v <workdir>:/work:Z`, `-w /work` | the same | `--bind <workdir>:/work`, `--pwd /work` |
| User | `--user <uid>:<gid>` | `--userns=keep-id` (rootless) | the worker's user |
| Network | `--network none` | `--network none` | `--net --network none` (Apptainer 1.1 or later) |
| Memory | `--memory <memory_mb or JOB_MEMORY_LIMIT_MB>m` | the same | the job's address space limit |
| Isolation | a container of its own | the same | `--containall` |

`resource_defaults_json.network: true` gives the container a network.
`CONTAINER_OPTIONS` adds options to every run (`--cpus 2`, or `--nv` for
GPUs with Apptainer). The command template is the command inside the
container, with `${workdir}` meaning `/work`; without one, the image's
entrypoint runs with the inputs as options. Docker and Podman pull a missing
image before the job (`BUILD_TIMEOUT_SECONDS`); a failed pull fails the job
with its error. A job that times out has its container killed by name
(`job-<job id>`), since killing the `docker` or `podman` command leaves it
running. Each job records the engine's version and the image's digest (a
`.sif` file's SHA-256), which its RO-Crate names. See
`tools/examples/container/`.

## Scripts in a pixi or uv environment (`env-script`)

Many tools are Python, R or Julia libraries rather than executables: a script calls them,
inside a project whose lock file pins every package. An `env-script` tool
names:

| Field | Meaning |
|---|---|
| `source_reference` | the project folder (absolute, or relative to the repository root), with `pixi.toml` and `pixi.lock`, or `pyproject.toml` and `uv.lock` |
| `entrypoint` | the script, relative to the project folder |
| `package_name` | pixi only: the environment (`pixi run -e`); default `default` |
| `interpreter` | what runs the script: `python` (the default), `Rscript` or `julia`; uv projects run `python` only |
| `default_command_template` | optional: the script's arguments, with `${name}` and `${workdir}` |

The job runs, in its working folder:

```bash
pixi run --manifest-path <project>/pixi.toml --frozen -e <environment> <interpreter> <script> <arguments>
uv run --project <project> --frozen python <script> <arguments>
```

`--frozen` runs exactly what the lock file pins. Without a command template,
each input becomes an option: `{"values": "1,2", "verbose": true}` gives
`--values 1,2 --verbose` (a list repeats the option; false and null are left
out). Every job records the lock file's SHA-256 (the `env.resolved` event and
the result's `environment` summary), so each job shows exactly which versions
ran. The run is the same as every runner's: a sanitised environment,
resource limits, the job's timeout and captured output.

A project made from this template could, for example, run a phoskintime-models
`Study` script this way: a pixi or uv project that depends on
phoskintime-models, and a script that builds and runs the study from the
job's inputs. That project and script live in the instance, not here.

### R and Julia in a pixi environment

pixi environments can hold R or Julia and their packages from conda-forge
(`r-base`, `r-data.table`, `julia`, ...), locked in `pixi.lock` like Python's.
Set the tool's language and interpreter:

```json
"runtime_type": "r",
"install_mode": "env-script",
"source_reference": "tools/my-r-tool",
"entrypoint": "summarise.R",
"interpreter": "Rscript"
```

The job runs `pixi run ... --frozen -e default Rscript summarise.R --values 2,4`
and records the `pixi.lock` hash and the interpreter. R projects locked with
renv use `r-script`, and Julia projects with a `Manifest.toml` use
`julia-project`.

See `tools/examples/python-env-script/` for a worked example.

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

The template is split into words with `shlex` first, and only then filled in, so each input's value stays inside its word: a value with spaces, quotes, `--options` or `$(...)` is passed as one argument and cannot add others. There is no shell. A placeholder in the template with no value raises a `CommandRenderError` and the job fails before execution. Design templates so that every placeholder has a matching key in `input_schema_json`.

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
