"""Core shared SQLAlchemy models — the exoskeleton shared across all modalities."""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Study(Base):
    __tablename__ = "studies"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    organism: Mapped[str | None] = mapped_column(String(100))
    modality: Mapped[str | None] = mapped_column(String(50))  # ptm, rnaseq, ms, alignment …
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    datasets: Mapped[list["Dataset"]] = relationship("Dataset", back_populates="study")
    annotations: Mapped[list["Annotation"]] = relationship("Annotation", back_populates="study")


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    study_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("studies.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    study: Mapped["Study"] = relationship("Study", back_populates="datasets")
    samples: Mapped[list["Sample"]] = relationship("Sample", back_populates="dataset")
    files: Mapped[list["File"]] = relationship("File", back_populates="dataset")


class Sample(Base):
    __tablename__ = "samples"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    condition: Mapped[str | None] = mapped_column(String(100))
    disease: Mapped[str | None] = mapped_column(String(200))
    organism: Mapped[str | None] = mapped_column(String(100))
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    dataset: Mapped["Dataset"] = relationship("Dataset", back_populates="samples")
    assays: Mapped[list["Assay"]] = relationship("Assay", back_populates="sample")


class Assay(Base):
    __tablename__ = "assays"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    sample_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("samples.id", ondelete="CASCADE"), nullable=False
    )
    assay_type: Mapped[str] = mapped_column(String(100), nullable=False)  # ms, rnaseq, wes …
    platform: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    sample: Mapped["Sample"] = relationship("Sample", back_populates="assays")
    measurements: Mapped[list["Measurement"]] = relationship(
        "Measurement", back_populates="assay"
    )


class Feature(Base):
    __tablename__ = "features"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    feature_type: Mapped[str] = mapped_column(String(50), nullable=False)  # gene, protein, ptm_site
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    accession: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)

    measurements: Mapped[list["Measurement"]] = relationship(
        "Measurement", back_populates="feature"
    )


class Timepoint(Base):
    __tablename__ = "timepoints"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(50))

    measurements: Mapped[list["Measurement"]] = relationship(
        "Measurement", back_populates="timepoint"
    )


class Measurement(Base):
    __tablename__ = "measurements"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    assay_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("assays.id", ondelete="CASCADE"), nullable=False
    )
    feature_id: Mapped[str] = mapped_column(
        UUID(as_uuid=False), ForeignKey("features.id", ondelete="CASCADE"), nullable=False
    )
    timepoint_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("timepoints.id", ondelete="SET NULL")
    )
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    assay: Mapped["Assay"] = relationship("Assay", back_populates="measurements")
    feature: Mapped["Feature"] = relationship("Feature", back_populates="measurements")
    timepoint: Mapped["Timepoint"] = relationship("Timepoint", back_populates="measurements")


class File(Base):
    __tablename__ = "files"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    dataset_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("datasets.id", ondelete="SET NULL")
    )
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(200))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)  # BIGINT — supports large files
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    dataset: Mapped["Dataset | None"] = relationship("Dataset", back_populates="files")


class Provenance(Base):
    __tablename__ = "provenance"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    actor: Mapped[str | None] = mapped_column(String(200))
    detail: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Annotation(Base):
    __tablename__ = "annotations"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    study_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("studies.id", ondelete="CASCADE")
    )
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(36), nullable=False)
    key: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    ontology_term_id: Mapped[str | None] = mapped_column(
        UUID(as_uuid=False), ForeignKey("ontology_terms.id", ondelete="SET NULL")
    )

    study: Mapped["Study | None"] = relationship("Study", back_populates="annotations")
    ontology_term: Mapped["OntologyTerm | None"] = relationship(
        "OntologyTerm", back_populates="annotations"
    )


class OntologyTerm(Base):
    __tablename__ = "ontology_terms"

    id: Mapped[str] = mapped_column(UUID(as_uuid=False), primary_key=True, default=_uuid)
    ontology: Mapped[str] = mapped_column(String(50), nullable=False)  # GO, DOID, CHEBI …
    accession: Mapped[str] = mapped_column(String(100), nullable=False)
    label: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    annotations: Mapped[list["Annotation"]] = relationship(
        "Annotation", back_populates="ontology_term"
    )
