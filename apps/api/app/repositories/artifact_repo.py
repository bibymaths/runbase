"""Artifact repository — data-access layer for Artifact."""

from __future__ import annotations

from typing import Any

from app.models.artifact import Artifact

from .base import BaseRepository


class ArtifactRepository(BaseRepository):
    def get_by_id(self, artifact_id: str) -> Artifact | None:
        return self.db.query(Artifact).filter(Artifact.id == artifact_id).first()

    def list_for_job(self, job_id: str) -> list[Artifact]:
        return (
            self.db.query(Artifact)
            .filter(Artifact.job_id == job_id)
            .order_by(Artifact.created_at)
            .all()
        )

    def create(self, **kwargs: Any) -> Artifact:
        artifact = Artifact(**kwargs)
        self.db.add(artifact)
        return self._commit_and_refresh(artifact)
