"""SLURM scheduler adapter — interface stub for HPC cluster integration.

This module implements the :class:`BaseScheduler` interface for SLURM
workload manager integration. In development mode it logs commands
instead of executing them. This is intentionally a stub that defines
the full interface but does not call real SLURM binaries.
"""

from __future__ import annotations

import logging

from app.schedulers.base import BaseScheduler

logger = logging.getLogger(__name__)


class SlurmAdapter(BaseScheduler):
    """SLURM scheduler adapter (stub implementation).

    Generates ``sbatch`` and ``squeue`` commands but does not execute
    them. Suitable for testing the integration surface while developing
    against a real SLURM cluster.
    """

    def __init__(
        self,
        db_url: str,
        partition: str = "default",
        account: str | None = None,
        qos: str | None = None,
    ) -> None:
        self._db_url = db_url
        self._partition = partition
        self._account = account
        self._qos = qos

    def enqueue(self, job_id: str) -> None:
        """Generate an sbatch submission command (logged, not executed).

        In production this would write a SLURM batch script and call
        ``sbatch`` to submit it. For now it logs the command that
        *would* be executed.
        """
        sbatch_args = [
            "sbatch",
            f"--partition={self._partition}",
            f"--job-name=algocell-{job_id}",
        ]
        if self._account:
            sbatch_args.append(f"--account={self._account}")
        if self._qos:
            sbatch_args.append(f"--qos={self._qos}")

        sbatch_args.append(f"--wrap='python -m app.runners.local_runner --job-id={job_id}'")

        cmd_str = " ".join(sbatch_args)
        logger.info("[SLURM STUB] Would execute: %s", cmd_str)

    def poll(self) -> None:
        """Check squeue for job status updates (stub).

        In production this would parse ``squeue --json`` output to
        reconcile SLURM job states with the database.
        """
        squeue_cmd = f"squeue --partition={self._partition} --format=%i,%T,%j --noheader"
        logger.info("[SLURM STUB] Would execute: %s", squeue_cmd)

    def heartbeat(self) -> dict:
        """Return scheduler status (stub)."""
        return {
            "scheduler": "slurm",
            "partition": self._partition,
            "account": self._account,
            "status": "stub — not connected to SLURM",
        }

    def cancel(self, job_id: str) -> None:
        """Cancel a SLURM job (stub)."""
        cmd = f"scancel --name=algocell-{job_id}"
        logger.info("[SLURM STUB] Would execute: %s", cmd)

    def status(self, job_id: str) -> str | None:
        """Query squeue for a job's status (stub)."""
        cmd = f"squeue --name=algocell-{job_id} --format=%T --noheader"
        logger.info("[SLURM STUB] Would execute: %s", cmd)
        return None
