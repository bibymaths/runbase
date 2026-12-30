# Example: a Julia tool (`julia-project`)

`main.jl` computes statistics of a series of numbers and writes `stats.json`.
`Project.toml` and `Manifest.toml` are its environment (here without
packages: it uses Base only). Generate the manifest with the Julia version
the worker runs: `julia --project=. -e 'using Pkg; Pkg.resolve()'`.

The tool has a Julia depot of its own, `<storage>/builds/<slug>/depot`.
Before the first job with a given `Manifest.toml` the worker runs
`Pkg.instantiate()` and `Pkg.precompile()` into it; then each job runs:

```bash
JULIA_DEPOT_PATH=<depot>: julia --project=tools/examples/julia-project --startup-file=no \
  tools/examples/julia-project/main.jl --values 1,2,3
```

The trailing `:` adds Julia's bundled depots but not the user's `~/.julia`,
so a job sees only what the manifest pins.

| Field | Meaning |
|---|---|
| `source_reference` | the project, with `Project.toml` and `Manifest.toml` |
| `entrypoint` | the script, relative to the project |
| `default_command_template` | optional: the script's arguments; default `--name value` |

Julia from a pixi environment runs through `env-script` with
`"interpreter": "julia"` instead.

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/julia-project`.
