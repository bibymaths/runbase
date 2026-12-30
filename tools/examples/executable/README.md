# Example: a program in any language (`executable`)

`count.sh` counts the words of a text and writes `count.json`. It stands for
any program: a Rust or Go binary, a Fortran program, a C tool, a script with a
shebang. The tool's `runtime_type` is only a label (`shell` here; `rust`, `go`,
`fortran`, ... for yours); the `executable` install mode runs the program the
same way for every language.

```json
"runtime_type": "rust",
"install_mode": "executable",
"executable_path": "my-tool",
"default_command_template": "${executable} --input ${input} --out ${workdir}/result.csv"
```

`executable_path` is a path (absolute, or relative to the repository root) or
a name on the worker's `PATH`. Without a command template, the job's inputs
become options: `{"text": "a b", "label": "x"}` runs
`count.sh --text "a b" --label x`. If the program is missing or not
executable, the job fails with that reason.

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/executable`.
