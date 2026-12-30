"""cargo runner: a Rust tool built from source with cargo.

A tool with ``install_mode="cargo"`` names

* ``source_reference``: the crate (absolute, or relative to the repository),
  with ``Cargo.toml`` and ``Cargo.lock``;
* ``package_name``: the binary to run; default the package's name.

Before each job the worker runs ``cargo build --release --locked`` into the
tool's build folder (see ``app.runners.build``): ``--locked`` builds exactly
the crates ``Cargo.lock`` pins, and an unchanged crate builds in well under a
second. The job then runs the binary like the executable runner: the tool's
command template with ``${executable}``, or the inputs as ``--name value``.
Each job records the ``Cargo.lock`` hash, the toolchain (``rustc --version``)
and the binary's SHA-256.
"""

from __future__ import annotations

import hashlib
import tomllib
from pathlib import Path
from typing import Any

from app.core.config import REPO_DIR
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.build import BuildError, build_dir, find, run_build, version_of
from app.runners.command import inputs_as_options, render_command_template
from app.runners.local_runner import LocalRunner


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class CargoRunner(LocalRunner):
    """Build ``source_reference`` with cargo, then run its binary."""

    @staticmethod
    def crate(tool: Tool) -> Path:
        if not tool.source_reference:
            raise BuildError("A cargo tool needs source_reference: the crate's folder.")
        crate = Path(tool.source_reference).expanduser()
        if not crate.is_absolute():
            crate = REPO_DIR / crate
        crate = crate.resolve()
        if not crate.is_dir():
            raise BuildError(f"The crate folder {crate} does not exist.")
        if not (crate / "Cargo.toml").is_file():
            raise BuildError(f"{crate} has no Cargo.toml.")
        if not (crate / "Cargo.lock").is_file():
            raise BuildError(
                f"{crate} has no Cargo.lock: commit one (cargo generate-lockfile) so jobs "
                "build the same crates."
            )
        return crate

    @classmethod
    def binary_name(cls, tool: Tool, crate: Path) -> str:
        if tool.package_name:
            return tool.package_name
        manifest = tomllib.loads((crate / "Cargo.toml").read_text())
        name = manifest.get("package", {}).get("name")
        if not name:
            raise BuildError("Cargo.toml has no [package] name: set the tool's package_name.")
        return name

    @classmethod
    def binary(cls, tool: Tool) -> Path:
        crate = cls.crate(tool)
        return build_dir(tool) / "target" / "release" / cls.binary_name(tool, crate)

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        crate = self.crate(tool)
        cargo = find("cargo", "Rust (https://rustup.rs)")
        target = build_dir(tool) / "target"
        run_build(
            [
                cargo, "build", "--release", "--locked",
                "--manifest-path", str(crate / "Cargo.toml"),
                "--target-dir", str(target),
            ],
            cwd=crate,
            log=build_dir(tool) / "build.log",
            label="cargo build",
        )  # fmt: skip
        binary = self.binary(tool)
        if not binary.is_file():
            raise BuildError(
                f"cargo built no binary named {binary.name}: set the tool's package_name "
                "to the [[bin]] to run."
            )
        return super().prepare_workdir(job, tool)

    def environment_info(self, tool: Tool) -> dict[str, Any]:
        crate = self.crate(tool)
        binary = self.binary(tool)
        return {
            "manager": "cargo",
            "project": str(crate),
            "binary": binary.name,
            "lock_file": "Cargo.lock",
            "lock_sha256": _sha256(crate / "Cargo.lock"),
            "toolchain": version_of(["rustc", "--version"]),
            "binary_sha256": _sha256(binary) if binary.is_file() else None,
        }

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        program = str(self.binary(tool))
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            return render_command_template(
                tool.default_command_template,
                {**inputs, "executable": program},
                workdir or Path("."),
            )
        return [program, *inputs_as_options(inputs)]
