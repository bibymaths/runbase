"""Sweep schemas (#56)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator

from app.schemas.job import JobSummary


class SweepCreate(BaseModel):
    """One tool over a grid of inputs, or over a list of input sets."""

    tool_slug: str
    name: str | None = Field(None, max_length=200)
    inputs: dict[str, Any] = Field(
        default_factory=dict, description="Inputs every job gets (a set or the grid adds to them)."
    )
    grid: dict[str, list[Any]] | None = Field(
        None, description="Each input's values; one job per combination."
    )
    input_sets: list[dict[str, Any]] | None = Field(None, description="One job per input set.")
    timeout_seconds: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def _one_kind(self) -> SweepCreate:
        if (self.grid is None) == (self.input_sets is None):
            raise ValueError("give either grid or input_sets")
        if self.grid is not None and (not self.grid or any(not v for v in self.grid.values())):
            raise ValueError("every input of the grid needs at least one value")
        if self.input_sets is not None and not self.input_sets:
            raise ValueError("input_sets is empty")
        return self


class SweepRead(BaseModel):
    id: str
    public_id: str
    name: str | None = None
    tool_slug: str
    user_id: str | None = None
    created_at: datetime | None = None
    total: int
    counts: dict[str, int]


class SweepDetail(SweepRead):
    spec_json: dict[str, Any] | None = None
    jobs: list[JobSummary]
