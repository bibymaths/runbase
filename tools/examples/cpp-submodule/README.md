# Example C++ Submodule Tool

Demonstrates how to integrate a **locally built C++ project** with AlgoCell.

## Layout

```
cpp-submodule/
  tool.json        # Tool registration manifest
  install.sh       # Builds the project via CMake
  CMakeLists.txt   # CMake build definition
  src/
    main.cpp       # Source code for the wordcount binary
```

## Prerequisites

- CMake ≥ 3.14
- A C++17-capable compiler (GCC, Clang, MSVC)

## Build

```bash
bash install.sh
```

This creates `build/wordcount`.

## Manual usage

```bash
./build/wordcount sample.txt
```

Output:

```
line_count: 42
word_count: 318
char_count: 1923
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
| **prepare_workdir** | The `CppSubmoduleRunner` creates a working directory and checks that the build directory exists. If missing, it runs `install.sh` to compile the binary. |
| **render_command** | The `default_command_template` is rendered with `${executable}` (resolved from `executable_path`) and `${input_file}` from job inputs. |
| **execute** | The compiled binary is executed as a subprocess. |
| **collect_artifacts** | Output files matching `artifact_rules` are collected from the working directory. |

## Extending

1. Copy this directory.
2. Replace `src/main.cpp` and `CMakeLists.txt` with your own C++ project.
3. Update `tool.json` with your binary's path, command template, and I/O schema.
