"""RNA-seq SQLAlchemy models."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class GeneFeature(Base):
    __tablename__ = "gene_features"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    feature_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("features.id", ondelete="SET NULL")
    )
    ensembl_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    gene_name: Mapped[str] = mapped_column(String(100), nullable=False)
    chromosome: Mapped[str | None] = mapped_column(String(50))
    start_pos: Mapped[int | None] = mapped_column(Integer)
    end_pos: Mapped[int | None] = mapped_column(Integer)
    strand: Mapped[str | None] = mapped_column(String(1))
    biotype: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)

    transcripts: Mapped[list["TranscriptFeature"]] = relationship(
        "TranscriptFeature", back_populates="gene"
    )
    expression_measurements: Mapped[list["ExpressionMeasurement"]] = relationship(
        "ExpressionMeasurement", back_populates="gene"
    )


class TranscriptFeature(Base):
    __tablename__ = "transcript_features"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    gene_id: Mapped[str] = mapped_column(
        ForeignKey("gene_features.id", ondelete="CASCADE"), nullable=False
    )
    ensembl_transcript_id: Mapped[str | None] = mapped_column(String(50), unique=True)
    transcript_name: Mapped[str | None] = mapped_column(String(100))
    biotype: Mapped[str | None] = mapped_column(String(100))
    length_bp: Mapped[int | None] = mapped_column(Integer)

    gene: Mapped["GeneFeature"] = relationship("GeneFeature", back_populates="transcripts")


class ExpressionMeasurement(Base):
    __tablename__ = "expression_measurements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    gene_id: Mapped[str] = mapped_column(
        ForeignKey("gene_features.id", ondelete="CASCADE"), nullable=False
    )
    assay_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("assays.id", ondelete="CASCADE"), nullable=False
    )
    timepoint_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("timepoints.id", ondelete="SET NULL")
    )
    raw_count: Mapped[int | None] = mapped_column(Integer)
    tpm: Mapped[float | None] = mapped_column(Float)
    fpkm: Mapped[float | None] = mapped_column(Float)
    log2_cpm: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    gene: Mapped["GeneFeature"] = relationship(
        "GeneFeature", back_populates="expression_measurements"
    )
