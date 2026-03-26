# Example PyPI Tool

Demonstrates how to integrate a **PyPI-distributed Python package** with AlgoCell.

## Layout

```
python-pypi/
  tool.json    # Tool registration manifest
  install.sh   # Installs the package from PyPI
  README.md
```

## Registration

1. Register the tool via the admin API:

```bash
curl -X POST http://localhost:8000/tools/register \
  -H 'Content-Type: application/json' \
  -d @tool.json
```

2. Install the dependency:

```bash
bash install.sh
```

## Manual usage

```bash
python -m cowsay -t "Hello from AlgoCell"
```

## How the runner uses this tool

| Step | What happens |
|------|-------------|
| **prepare_workdir** | The `PythonPypiRunner` creates a job-specific working directory and verifies the PyPI package is importable. If missing, it can auto-install using `package_name` and `version` from `tool.json`. |
| **render_command** | The `default_command_template` is rendered with `${message}` from job inputs and the `${workdir}` placeholder. |
| **execute** | The rendered command runs as a subprocess; stdout is redirected to the output file by the shell. |
| **collect_artifacts** | Files matching `artifact_rules` (`*.txt`) are collected from the working directory. |

## Extending

To wrap any PyPI package as an AlgoCell tool:

1. Copy this directory.
2. Update `tool.json` with your package's name, version, command template, and schemas.
3. Update `install.sh` with the correct `pip install` command.
4. If the package needs configuration files, place them alongside `tool.json` and reference them in the command template.
