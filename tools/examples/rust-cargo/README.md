# Example: a Rust tool built with cargo (`cargo`)

`word-stats` counts the words of a text and writes `stats.json`. The worker
builds it from this folder before each job:

```bash
cargo build --release --locked --manifest-path tools/examples/rust-cargo/Cargo.toml \
  --target-dir <storage>/builds/example-rust-cargo/target
```

`--locked` builds exactly the crates `Cargo.lock` pins, so commit it. The
build folder is kept per tool, so only the first job compiles; later ones take
well under a second. A failed build fails the job with cargo's last lines.
Each job records the `Cargo.lock` hash, `rustc --version` and the binary's
SHA-256.

| Field | Meaning |
|---|---|
| `source_reference` | the crate: a folder with `Cargo.toml` and `Cargo.lock` |
| `package_name` | optional: the binary to run; default the package's name |
| `default_command_template` | optional: `${executable}` and inputs; default `--name value` |

A Rust tool you build elsewhere runs with the `executable` install mode
instead (see `../executable/`).

Register it: `cd apps/api && uv run python -m app.tools register ../../tools/examples/rust-cargo`.
