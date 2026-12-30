"""container runner: a tool in an Apptainer, Docker or Podman image.

A tool with ``install_mode="container"`` names its image in
``source_reference``:

* Docker or Podman: an image reference, best pinned by digest
  (``docker.io/library/alpine:3.20@sha256:...``); pulled before the first job
  when the machine does not have it;
* Apptainer: a ``.sif`` file (absolute, or relative to the repository), or a
  URI Apptainer pulls itself (``docker://...``, ``oras://...``).

The engine is the tool's ``resource_defaults_json.container_engine``, else
``CONTAINER_ENGINE``; ``auto`` (the default) takes the first installed of
apptainer, podman and docker. Apptainer runs without root and inside SLURM
jobs, which is why it comes first.

The job's working folder is mounted at ``/work``, the container's working
directory, so ``${workdir}`` in the command template is ``/work``. The
template is the command inside the container; without one, the image's own
entrypoint runs with the inputs as ``--name value``. The container has no
network unless the tool sets ``resource_defaults_json.network`` to true, gets
the job's memory limit (``memory_mb`` or ``JOB_MEMORY_LIMIT_MB``) on Docker and
Podman, and writes its files as the worker's user. ``CONTAINER_OPTIONS`` adds
options to every run. A job that times out has its container killed by name.
Each job records the engine and the image's digest (for a ``.sif`` file, its
SHA-256), which the job's RO-Crate names.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import REPO_DIR, settings
from app.models.job import Job, JobInput
from app.models.tool import Tool
from app.runners.build import BuildError, build_dir, build_env, run_build, version_of
from app.runners.command import inputs_as_options, render_command_template
from app.runners.local_runner import LocalRunner

ENGINES = ("apptainer", "podman", "docker")
MOUNT = "/work"
# What the engine's command needs from the worker's environment (not passed
# into the container, which starts with an environment of its own).
ENGINE_ENV_KEYS = (
    "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",
    "DOCKER_HOST", "DOCKER_CONFIG", "DOCKER_CONTEXT", "DOCKER_CERT_PATH", "DOCKER_TLS_VERIFY",
    "CONTAINER_HOST", "CONTAINERS_CONF", "CONTAINERS_STORAGE_CONF", "REGISTRY_AUTH_FILE",
    "APPTAINER_CACHEDIR", "APPTAINER_TMPDIR",
)  # fmt: skip


def _path() -> str:
    return os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")


class ContainerRunner(LocalRunner):
    """Run the tool's command in its image, with the job's folder at /work."""

    # ── The engine and the image ────────────────────────────────────────────

    @staticmethod
    def engine(tool: Tool) -> str:
        wanted = (tool.resource_defaults_json or {}).get("container_engine")
        wanted = str(wanted or settings.container_engine)
        if wanted == "auto":
            for name in ENGINES:
                if shutil.which(name, path=_path()):
                    return name
            raise BuildError(
                "No container engine was found on the worker's PATH: install Apptainer, "
                "Podman or Docker (or set CONTAINER_ENGINE)."
            )
        if wanted not in ENGINES:
            raise BuildError(
                f"Unknown container engine {wanted!r}: use apptainer, podman or docker."
            )
        if shutil.which(wanted, path=_path()) is None:
            raise BuildError(f"{wanted} was not found on the worker's PATH.")
        return wanted

    @staticmethod
    def program(engine: str) -> str:
        return shutil.which(engine, path=_path()) or engine

    @staticmethod
    def image(tool: Tool, engine: str) -> str:
        ref = (tool.source_reference or "").strip()
        if not ref:
            raise BuildError("A container tool needs source_reference: its image.")
        if engine != "apptainer" or "://" in ref:
            return ref
        sif = Path(ref).expanduser()
        if not sif.is_absolute():
            sif = REPO_DIR / sif
        if not sif.is_file():
            raise BuildError(f"The image file {sif} does not exist.")
        return str(sif.resolve())

    @staticmethod
    def name(workdir: Path) -> str:
        """The container's name: the job's id (its working folder's name)."""
        return f"job-{workdir.name}"

    def _inspect(self, engine: str, image: str) -> dict | None:
        try:
            out = subprocess.run(  # noqa: S603 - a list, no shell
                [self.program(engine), "image", "inspect", "--format", "{{json .}}", image],
                env={**build_env(), **self.job_env(None)},
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        if out.returncode != 0:
            return None
        try:
            data = json.loads(out.stdout)
        except json.JSONDecodeError:
            return None
        return data[0] if isinstance(data, list) and data else data

    @staticmethod
    def _sif_sha256(tool: Tool, sif: Path) -> str:
        """A .sif file's SHA-256, kept by size and time: images can be large."""
        stat = sif.stat()
        key = f"{sif}:{stat.st_size}:{stat.st_mtime_ns}"
        cache = build_dir(tool) / "sif-sha256.json"
        known = json.loads(cache.read_text()) if cache.is_file() else {}
        if key not in known:
            digest = hashlib.sha256()
            with sif.open("rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
            known = {key: digest.hexdigest()}
            cache.write_text(json.dumps(known))
        return known[key]

    # ── The runner ──────────────────────────────────────────────────────────

    def job_env(self, tool: Tool | None) -> dict[str, str]:
        return {key: os.environ[key] for key in ENGINE_ENV_KEYS if key in os.environ}

    def prepare_workdir(self, job: Job, tool: Tool) -> Path:
        engine = self.engine(tool)
        image = self.image(tool, engine)
        if engine != "apptainer" and self._inspect(engine, image) is None:
            run_build(
                [self.program(engine), "pull", image],
                cwd=build_dir(tool),
                log=build_dir(tool) / "pull.log",
                label=f"{engine} pull {image}",
                env=self.job_env(tool),
            )
        return super().prepare_workdir(job, tool)

    def environment_info(self, tool: Tool) -> dict[str, Any]:
        engine = self.engine(tool)
        image = self.image(tool, engine)
        info: dict[str, Any] = {
            "manager": engine,
            "image": image,
            "image_digest": None,
            "engine_version": version_of([self.program(engine), "--version"]),
        }
        if engine == "apptainer":
            if "://" not in image:
                info["image_digest"] = "sha256:" + self._sif_sha256(tool, Path(image))
            return info
        data = self._inspect(engine, image) or {}
        image_id = data.get("Id")
        if image_id and not str(image_id).startswith("sha256:"):
            image_id = f"sha256:{image_id}"
        digests = [d.split("@", 1)[1] for d in data.get("RepoDigests") or [] if "@" in d]
        info.update(image_id=image_id, image_digest=digests[0] if digests else image_id)
        return info

    def render_command(
        self, tool: Tool, job_input: JobInput | None, workdir: Path | None = None
    ) -> list[str]:
        engine = self.engine(tool)
        image = self.image(tool, engine)
        resources = tool.resource_defaults_json or {}
        if workdir is None:
            workdir = Path(settings.artifact_storage_root) / "workdirs" / "render"
        inputs = dict(job_input.input_json) if job_input and job_input.input_json else {}
        if tool.default_command_template:
            inner = render_command_template(tool.default_command_template, inputs, Path(MOUNT))
        else:
            inner = inputs_as_options(inputs)
        options = shlex.split(settings.container_options or "")
        network = bool(resources.get("network"))

        if engine == "apptainer":
            return [
                self.program(engine), "exec", "--containall",
                *([] if network else ["--net", "--network", "none"]),
                "--bind", f"{workdir}:{MOUNT}", "--pwd", MOUNT, "--env", f"TMPDIR={MOUNT}/tmp",
                *options, image, *inner,
            ]  # fmt: skip

        memory = resources.get("memory_mb") or settings.job_memory_limit_mb
        if engine == "docker":
            user = ["--user", f"{os.getuid()}:{os.getgid()}"]
        else:  # rootless podman maps the worker's user into the container
            user = ["--userns=keep-id"] if os.geteuid() != 0 else []
        return [
            self.program(engine), "run", "--rm", "--name", self.name(workdir),
            *([] if network else ["--network", "none"]),
            *user,
            *(["--memory", f"{int(memory)}m"] if memory else []),
            "-v", f"{workdir}:{MOUNT}:Z", "-w", MOUNT, "-e", f"TMPDIR={MOUNT}/tmp",
            *options, image, *inner,
        ]  # fmt: skip

    def on_timeout(self, tool: Tool, workdir: Path) -> None:
        """The engine's command was killed; Docker's and Podman's container runs
        on without it, so kill that too."""
        engine = self.engine(tool)
        if engine == "apptainer":
            return  # the container's processes were the killed command's children
        try:
            subprocess.run(  # noqa: S603
                [self.program(engine), "kill", self.name(workdir)],
                env={**build_env(), **self.job_env(tool)},
                capture_output=True,
                timeout=60,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
