# Example Python Submodule Tool

Demonstrates how to integrate a **locally vendored Python package** with AlgoCell.

## Layout

```
python-submodule/
  tool.json            # Tool registration manifest
  install.sh           # Installs the package in editable mode
  pyproject.toml       # Standard Python packaging metadata
  example_tool/        # The actual Python package
    __init__.py
    __main__.py        # Enables `python -m example_tool`
    cli.py             # argparse-based CLI
```

## Registration

1. Copy or symlink this directory under `tools/` in the AlgoCell platform root.
2. Register the tool via the admin API or by loading `tool.json`:

```bash
curl -X POST http://localhost:8000/tools/register \
  -H 'Content-Type: application/json' \
  -d @tool.json
```

3. Install the tool locally:

```bash
bash install.sh
```

## Manual usage

```bash
python -m example_tool --input sample.txt --output result.txt --mode thorough
```

## How the runner uses this tool

| Step | What happens |
|------|-------------|
| **prepare_workdir** | The `PythonSubmoduleRunner` creates a job-specific working directory and verifies that `source_reference` points to a valid path. |
| **render_command** | The `default_command_template` is rendered with job inputs (`${input_file}`, `${mode}`) and the `${workdir}` placeholder. |
| **execute** | The rendered command is executed as a subprocess inside the working directory. |
| **collect_artifacts** | Files matching `artifact_rules` (`*.txt`, `*.log`) are collected from the working directory. |

## Extending

To build your own Python submodule tool:

1. Copy this directory as a starting point.
2. Replace `example_tool/` with your own package.
3. Update `tool.json` with your tool's schema, entrypoint, and command template.
4. Update `install.sh` if you have additional system dependencies.
