# Example: an R tool with renv (`r-script`)

`summarise.R` computes summary statistics of a list of numbers and writes
`summary.json`. Its packages are pinned in `renv.lock` (here none: it uses
base R only).

Before the first job with a given `renv.lock`, the worker restores it with
`renv::restore()` into a library of its own,
`<storage>/builds/example-r-script/library/<lock hash>/`, and later jobs
reuse it. This folder is not written to. The job runs:

```bash
R_LIBS=<that library> Rscript tools/examples/r-script/summarise.R --values 1,2,3
```

| Field | Meaning |
|---|---|
| `source_reference` | the project folder, with `renv.lock` |
| `entrypoint` | the script, relative to the project |
| `default_command_template` | optional: the script's arguments; default `--name value` |

The worker's R needs renv (`install.packages("renv")`). Set
`RENV_PATHS_CACHE` for the worker to share downloaded packages between tools.
R from a pixi environment runs through `env-script` with
`"interpreter": "Rscript"` instead.

To lock your own project: `renv::init()`, install what it needs, then
`renv::snapshot()`.

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/r-script`.
