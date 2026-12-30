"""SLURM scheduler: submits jobs with sbatch, polls squeue and sacct, cancels.

The worker runs on a machine that can reach the SLURM controller (a login
node). For each pending job it prepares the job's working folder, writes a
batch script there (``.slurm/job.sbatch``) and submits it with
``sbatch --parsable``; the SLURM job id is stored on the job. The compute node
only runs the tool's command in that folder: it needs no database, but the
folder (ARTIFACT_STORAGE_ROOT) must be on a filesystem both machines share.

Each poll then reads the state of the submitted jobs, from ``squeue`` while
SLURM knows them as active and from ``sacct`` once they ended, and maps it to
the job's status (``map_state``). A finished job gets its output
(``.slurm/stdout.txt`` and ``stderr.txt``) as logs, its exit code, a result
and, on success, its artifacts. A job cancelled through the API gets
``scancel`` on the next poll.

When the controller cannot be reached (the commands are missing, time out or
say so), nothing changes: jobs keep their status and the next poll tries
again. A submission SLURM refuses fails the job with SLURM's message.
"""

from __future__ import annotations

import logging
import shlex
import subprocess
from collections.abc import Callable
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from app import hooks
from app.core.config import settings
from app.core.errors import DomainValidationError
from app.models.job import Job, JobEvent, JobInput
from app.models.tool import Tool
from app.runners.base import record_environment, setup_failure
from app.runners.command import CommandRenderError
from app.runners.local_runner import LocalRunner
from app.runners.registry import runner_for
from app.schedulers.base import BaseScheduler
from app.services import artifact_service, dependencies, log_service
from app.services.job_service import record_result, transition_status

logger = logging.getLogger(__name__)

NAME = "slurm"
COMMAND_TIMEOUT = 60  # seconds for one sbatch / squeue / sacct / scancel call
_UNREACHABLE = (
    "unable to contact slurm controller",
    "socket timed out",
    "connection refused",
    "slurm_load_jobs error",
)

# SLURM job states (squeue %T, sacct State) -> job status. Unknown states are
# left alone and logged.
_STATES = {
    "PENDING": "queued",
    "CONFIGURING": "queued",
    "REQUEUED": "queued",
    "REQUEUE_HOLD": "queued",
    "REQUEUE_FED": "queued",
    "RESIZING": "queued",
    "SUSPENDED": "running",
    "RUNNING": "running",
    "COMPLETING": "running",
    "STAGE_OUT": "running",
    "SIGNALING": "running",
    "COMPLETED": "succeeded",
    "FAILED": "failed",
    "BOOT_FAIL": "failed",
    "DEADLINE": "failed",
    "NODE_FAIL": "failed",
    "OUT_OF_MEMORY": "failed",
    "PREEMPTED": "failed",
    "REVOKED": "failed",
    "SPECIAL_EXIT": "failed",
    "TIMEOUT": "timed_out",
    "CANCELLED": "cancelled",
}
_TERMINAL = {"succeeded", "failed", "timed_out", "cancelled"}


def map_state(slurm_state: str) -> str | None:
    """The job status for a SLURM state ("CANCELLED by 1000" -> "cancelled")."""
    words = slurm_state.strip().split()
    return _STATES.get(words[0].rstrip("+")) if words else None


class SlurmUnreachable(RuntimeError):
    """The SLURM commands could not be run or could not reach the controller."""


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(
            args, capture_output=True, text=True, timeout=COMMAND_TIMEOUT, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SlurmUnreachable(f"{args[0]}: {exc}") from exc
    if proc.returncode != 0 and any(m in proc.stderr.lower() for m in _UNREACHABLE):
        raise SlurmUnreachable(proc.stderr.strip())
    return proc


def _minutes(seconds: int) -> str:
    return str(max(1, -(-seconds // 60)))  # rounded up, at least one minute


class SlurmAdapter(BaseScheduler):
    """Run jobs on a SLURM cluster (``SCHEDULER=slurm``)."""

    def __init__(
        self,
        db_url: str | None = None,
        *,
        session_factory: Callable[[], Session] | None = None,
    ) -> None:
        self._engine = None
        if session_factory is None:
            from app.db.session import create_engine_for

            self._engine = create_engine_for(db_url or settings.database_url)
            session_factory = sessionmaker(bind=self._engine)
        self._session_factory = session_factory
        self._runner = LocalRunner()  # working folder, command and artifact rules

    # ── The batch script ────────────────────────────────────────────────────

    @staticmethod
    def options(job: Job, tool: Tool) -> dict[str, str]:
        """sbatch options: the settings, overridden by the tool's resources."""
        res = tool.resource_defaults_json or {}
        timeout = job.timeout_seconds or settings.default_job_timeout
        opts = {
            "partition": str(res.get("partition") or settings.slurm_partition),
            "account": str(res.get("account") or settings.slurm_account),
            "qos": str(res.get("qos") or settings.slurm_qos),
            "time": str(res.get("time") or settings.slurm_time or _minutes(timeout)),
            "mem": f"{res['memory_mb']}M" if res.get("memory_mb") else settings.slurm_mem,
            "cpus-per-task": str(res.get("cpu") or settings.slurm_cpus_per_task),
        }
        return {k: v for k, v in opts.items() if v}

    def write_script(
        self,
        job: Job,
        tool: Tool,
        command: list[str],
        workdir: Path,
        env: dict[str, str] | None = None,
    ) -> Path:
        slurm_dir = workdir / ".slurm"
        slurm_dir.mkdir(parents=True, exist_ok=True)
        lines = [
            "#!/bin/bash",
            f"#SBATCH --job-name={settings.project_name.lower().replace(' ', '-')}-{job.public_id}",
            f"#SBATCH --chdir={workdir}",
            f"#SBATCH --output={slurm_dir / 'stdout.txt'}",
            f"#SBATCH --error={slurm_dir / 'stderr.txt'}",
            *(f"#SBATCH --{key}={value}" for key, value in self.options(job, tool).items()),
            "",
            "# Written by the worker; runs the tool's command in the job's folder.",
            f"export TMPDIR={shlex.quote(str(workdir / 'tmp'))}",
            'mkdir -p "$TMPDIR"',
            # The runner's variables: an R library, a Julia depot, ...
            *(f"export {key}={shlex.quote(value)}" for key, value in (env or {}).items()),
            shlex.join(command),
            "",
        ]
        script = slurm_dir / "job.sbatch"
        script.write_text("\n".join(lines))
        return script

    # ── Submit ──────────────────────────────────────────────────────────────

    def enqueue(self, job_id: str) -> None:
        db = self._session_factory()
        try:
            self._submit(db, job_id)
        finally:
            db.close()

    def _submit(self, db: Session, job_id: str) -> None:
        job = db.get(Job, job_id)
        tool = db.get(Tool, job.tool_id) if job else None
        if job is None or tool is None or job.status != "pending":
            return
        job_input = db.query(JobInput).filter(JobInput.job_id == job.id).first()
        runner = runner_for(tool)
        # Set-up (a build, a restore) runs here, on the worker, before sbatch.
        try:
            workdir = runner.prepare_workdir(job, tool)
        except Exception as exc:  # noqa: BLE001 - any set-up failure fails the job
            self._fail_unsubmitted(db, job, setup_failure(exc))
            return
        dependencies.stage_inputs(db, job, workdir)
        try:
            env_info = runner.environment_info(tool)
            command = runner.render_command(tool, job_input, workdir)
        except CommandRenderError as exc:
            self._fail_unsubmitted(db, job, f"Command could not be rendered: {exc}")
            return
        record_environment(db, job, env_info)
        script = self.write_script(job, tool, command, workdir, runner.job_env(tool))
        try:
            proc = _run(["sbatch", "--parsable", str(script)])
        except SlurmUnreachable as exc:
            self._note_unreachable(db, job, str(exc))
            return
        if proc.returncode != 0:
            message = proc.stderr.strip() or f"sbatch exited with code {proc.returncode}"
            self._fail_unsubmitted(db, job, f"sbatch refused the job: {message}")
            return
        # --parsable prints "<id>" or "<id>;<cluster>".
        slurm_id = proc.stdout.strip().splitlines()[-1].split(";")[0]
        job.scheduler_name = NAME
        job.scheduler_job_id = slurm_id
        job.working_directory = str(workdir)
        db.commit()
        transition_status(db, job.id, "queued")
        logger.info("Job %s submitted to SLURM as %s.", job.public_id, slurm_id)

    def _fail_unsubmitted(self, db: Session, job: Job, reason: str) -> None:
        logger.error("Job %s: %s", job.public_id, reason)
        transition_status(db, job.id, "queued")
        transition_status(db, job.id, "running")
        transition_status(db, job.id, "failed", exit_code=-1, failure_reason=reason)
        record_result(db, job.id, success=False, summary={"reason": "submit_failed"})

    @staticmethod
    def _note_unreachable(db: Session, job: Job, message: str) -> None:
        """Record once on the job that SLURM was unreachable; it stays pending."""
        logger.warning("SLURM unreachable, job %s waits: %s", job.public_id, message)
        seen = (
            db.query(JobEvent)
            .filter(JobEvent.job_id == job.id, JobEvent.event_type == "slurm.unreachable")
            .first()
        )
        if seen is None:
            db.add(
                JobEvent(
                    job_id=job.id,
                    level="warn",
                    event_type="slurm.unreachable",
                    message=f"SLURM could not be reached; the worker will try again: {message}",
                )
            )
            db.commit()

    # ── Poll ────────────────────────────────────────────────────────────────

    def poll(self) -> None:
        """Submit pending jobs, cancel the ones cancelled since, then update states."""
        db = self._session_factory()
        try:
            dependencies.cancel_blocked(db)
            pending = dependencies.runnable_pending(db).order_by(Job.created_at).all()
            for job in pending:
                try:
                    self._submit(db, job.id)
                except Exception:
                    logger.exception("Could not submit job %s.", job.public_id)
                    db.rollback()
            self._cancel_cancelled(db)
            self._update_states(db)
        except SlurmUnreachable as exc:
            logger.warning("SLURM unreachable; states are updated on the next poll: %s", exc)
        finally:
            db.close()

    def _submitted(self, db: Session, statuses: set[str]) -> list[Job]:
        return (
            db.query(Job)
            .filter(
                Job.scheduler_name == NAME,
                Job.scheduler_job_id.isnot(None),
                Job.status.in_(statuses),
            )
            .all()
        )

    def _update_states(self, db: Session) -> None:
        jobs = {j.scheduler_job_id: j for j in self._submitted(db, {"queued", "running"})}
        if not jobs:
            return
        ids = ",".join(jobs)
        states: dict[str, tuple[str, str | None]] = {}
        squeue = _run(["squeue", "--noheader", "--format=%i|%T", "--jobs", ids])
        for line in squeue.stdout.splitlines():
            slurm_id, _, state = line.strip().partition("|")
            states[slurm_id] = (state, None)
        ended = [i for i in jobs if i not in states]
        if ended:
            sacct = _run(
                [
                    "sacct",
                    "--noheader",
                    "--parsable2",
                    "--allocations",
                    "--format=JobID,State,ExitCode",
                    "--jobs",
                    ",".join(ended),
                ]
            )
            for line in sacct.stdout.splitlines():
                parts = line.strip().split("|")
                if len(parts) >= 3:
                    states[parts[0]] = (parts[1], parts[2])
        for slurm_id, job in jobs.items():
            if slurm_id not in states:
                continue  # SLURM does not know it (yet): ask again next time
            state, exit_code = states[slurm_id]
            status = map_state(state)
            if status is None:
                logger.warning("Job %s: unknown SLURM state %r.", job.public_id, state)
                continue
            try:
                self._apply(db, job, status, state, exit_code)
                hooks.run_after_job(db, job.id)
            except DomainValidationError:
                logger.warning(
                    "Job %s: cannot move from %s to %s.", job.public_id, job.status, status
                )
                db.rollback()

    def _apply(self, db: Session, job: Job, status: str, state: str, exit_code: str | None) -> None:
        if status == job.status or status == "queued":
            return
        if job.status == "queued":
            # It may have run and ended between two polls.
            transition_status(db, job.id, "running", runner_host=f"slurm:{job.scheduler_job_id}")
        if status == "running":
            return
        self._finish(db, job, status, state, exit_code)

    def _finish(
        self, db: Session, job: Job, status: str, state: str, exit_code: str | None
    ) -> None:
        workdir = Path(job.working_directory or "")
        for stream in ("stdout", "stderr"):
            path = workdir / ".slurm" / f"{stream}.txt"
            if path.is_file() and path.stat().st_size:
                log_service.append_log(db, job.id, stream, path.read_text(errors="replace"))
        code = None
        if exit_code:
            try:
                code = int(exit_code.split(":")[0])
            except ValueError:
                code = None
        summary = {"slurm_state": state, "slurm_job_id": job.scheduler_job_id}
        if status == "succeeded":
            paths = self._runner.collect_artifacts(job, workdir)
            for i, path in enumerate(paths):
                artifact_service.register_artifact(
                    db=db,
                    job_id=job.id,
                    file_path=path,
                    category="output",
                    logical_name=path.name,
                    is_primary=(i == 0),
                )
            transition_status(db, job.id, "succeeded", exit_code=code if code is not None else 0)
            record_result(
                db, job.id, success=True, summary={**summary, "artifacts_collected": len(paths)}
            )
            return
        reason = {
            "timed_out": "SLURM stopped the job at its time limit.",
            "cancelled": "Cancelled in SLURM.",
        }.get(status, f"SLURM reports {state}" + (f", exit code {code}." if code else "."))
        transition_status(db, job.id, status, exit_code=code, failure_reason=reason)
        record_result(db, job.id, success=False, summary=summary)

    # ── Cancel ──────────────────────────────────────────────────────────────

    def _cancel_cancelled(self, db: Session) -> None:
        """scancel the jobs cancelled through the API since the last poll."""
        for job in self._submitted(db, {"cancelled"}):
            done = (
                db.query(JobEvent)
                .filter(JobEvent.job_id == job.id, JobEvent.event_type == "slurm.scancel")
                .first()
            )
            if done is None:
                self._scancel(db, job)

    def _scancel(self, db: Session, job: Job) -> None:
        proc = _run(["scancel", job.scheduler_job_id])
        db.add(
            JobEvent(
                job_id=job.id,
                level="info" if proc.returncode == 0 else "warn",
                event_type="slurm.scancel",
                message=f"scancel {job.scheduler_job_id}: exit code {proc.returncode}",
            )
        )
        db.commit()

    def cancel(self, job_id: str) -> None:
        db = self._session_factory()
        try:
            job = db.get(Job, job_id)
            if job is not None and job.scheduler_job_id:
                self._scancel(db, job)
        finally:
            db.close()

    def status(self, job_id: str) -> str | None:
        db = self._session_factory()
        try:
            job = db.get(Job, job_id)
            return job.status if job else None
        finally:
            db.close()

    def heartbeat(self) -> dict:
        return {
            "scheduler": NAME,
            "partition": settings.slurm_partition or None,
            "account": settings.slurm_account or None,
        }

    def shutdown(self, wait: bool = True) -> None:
        if self._engine is not None:
            self._engine.dispose()
