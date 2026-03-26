"""Abstract scheduler interface for job dispatch."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseScheduler(ABC):
    """Abstract base class for job schedulers.

    A scheduler is responsible for picking up pending/queued jobs from
    the database and dispatching them to a runner for execution.
    """

    @abstractmethod
    def enqueue(self, job_id: str) -> None:
        """Mark a job for execution and hand it to the runner."""
        ...

    @abstractmethod
    def poll(self) -> None:
        """Pick up queued jobs from the database and dispatch them."""
        ...

    @abstractmethod
    def heartbeat(self) -> dict:
        """Return status information about the scheduler's health.

        Should include at minimum the number of active workers and
        currently running jobs.
        """
        ...

    # ------------------------------------------------------------------
    # Optional methods — subclasses may override
    # ------------------------------------------------------------------

    def cancel(self, job_id: str) -> None:
        """Cancel a running job. Optional — default is no-op."""

    def status(self, job_id: str) -> str | None:
        """Query the scheduler for a job's current status. Optional."""
        return None
