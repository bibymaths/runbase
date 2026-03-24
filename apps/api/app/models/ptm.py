"""PTM / mass-spectrometry SQLAlchemy models."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Protein(Base):
    __tablename__ = "proteins"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    uniprot_id: Mapped[str | None] = mapped_column(String(20), unique=True)
    gene_name: Mapped[str | None] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    organism: Mapped[str | None] = mapped_column(String(100))
    sequence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    peptides: Mapped[list["Peptide"]] = relationship("Peptide", back_populates="protein")
    ptm_sites: Mapped[list["PtmSite"]] = relationship("PtmSite", back_populates="protein")


class Peptide(Base):
    __tablename__ = "peptides"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    protein_id: Mapped[str] = mapped_column(
        ForeignKey("proteins.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[str] = mapped_column(String(500), nullable=False)
    start_pos: Mapped[int | None] = mapped_column(Integer)
    end_pos: Mapped[int | None] = mapped_column(Integer)

    protein: Mapped["Protein"] = relationship("Protein", back_populates="peptides")
    ptm_sites: Mapped[list["PtmSite"]] = relationship("PtmSite", back_populates="peptide")


class PtmSite(Base):
    __tablename__ = "ptm_sites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    protein_id: Mapped[str] = mapped_column(
        ForeignKey("proteins.id", ondelete="CASCADE"), nullable=False
    )
    peptide_id: Mapped[str | None] = mapped_column(
        ForeignKey("peptides.id", ondelete="SET NULL")
    )
    residue: Mapped[str] = mapped_column(String(5), nullable=False)   # e.g. S, T, Y
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    modification: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. Phospho
    description: Mapped[str | None] = mapped_column(Text)

    protein: Mapped["Protein"] = relationship("Protein", back_populates="ptm_sites")
    peptide: Mapped["Peptide | None"] = relationship("Peptide", back_populates="ptm_sites")
    measurements: Mapped[list["PtmMeasurement"]] = relationship(
        "PtmMeasurement", back_populates="ptm_site"
    )


class PtmMeasurement(Base):
    __tablename__ = "ptm_measurements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    ptm_site_id: Mapped[str] = mapped_column(
        ForeignKey("ptm_sites.id", ondelete="CASCADE"), nullable=False
    )
    assay_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("assays.id", ondelete="CASCADE"), nullable=False
    )
    timepoint_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("timepoints.id", ondelete="SET NULL")
    )
    condition: Mapped[str | None] = mapped_column(String(200))
    value: Mapped[float | None] = mapped_column(Float)
    log2_ratio: Mapped[float | None] = mapped_column(Float)
    p_value: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    ptm_site: Mapped["PtmSite"] = relationship("PtmSite", back_populates="measurements")
