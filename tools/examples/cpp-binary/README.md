# Example C++ Binary Tool

Demonstrates how to integrate a **prebuilt system binary** with AlgoCell.

## Layout

```
cpp-binary/
  tool.json    # Tool registration manifest
  install.sh   # Validates the binary exists on the system
  README.md
```

## Prerequisites

The binary referenced in `tool.json` (`/usr/bin/wc`) must be present on the
host system. This is standard on all Linux and macOS systems.

## Validation

```bash
bash install.sh
```

## Manual usage

```bash
/usr/bin/wc sample.txt
```

## Registration

```bash
curl -X POST http://localhost:8000/tools/register \
  -H 'Content-Type: application/json' \
  -d @tool.json
```

## How the runner uses this tool

| Step | What happens |
|------|-------------|
| **prepare_workdir** | The `CppBinaryRunner` creates a working directory and validates that `executable_path` exists and is executable. |
| **render_command** | The `default_command_template` is rendered with `${executable}` (from `executable_path`) and `${input_file}` from job inputs. |
| **execute** | The binary is invoked as a subprocess. |
| **collect_artifacts** | Output files matching `artifact_rules` are collected from the working directory. |

## Extending

To wrap any prebuilt binary:

1. Copy this directory.
2. Update `executable_path` in `tool.json` to point to your binary.
3. Update the command template and I/O schemas to match your binary's interface.
4. Update `install.sh` to validate (or install) the binary.
