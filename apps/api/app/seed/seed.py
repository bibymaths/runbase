"""Seeder — populates the database with representative demo data."""

from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.core import (
    Annotation,
    Assay,
    Dataset,
    Feature,
    OntologyTerm,
    Sample,
    Study,
    Timepoint,
)
from app.models.jobs import Job, JobInput, JobLog, JobOutput, JobParam
from app.models.ptm import Protein, PtmMeasurement, PtmSite
from app.models.rnaseq import ExpressionMeasurement, GeneFeature, TranscriptFeature


def _id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# PTM seed
# ---------------------------------------------------------------------------

def seed_ptm(db: Session) -> None:
    """2 studies, 3 proteins, 5+ PTM sites, 5 timepoints.

    Safe to re-run: skips if PTM proteins already exist.
    """
    if db.scalar(select(func.count()).select_from(Protein)) > 0:
        print("  PTM data already present, skipping.")
        return

    study1 = Study(
        id=_id(), name="EGFR Phosphorylation Dynamics", modality="ptm", organism="Homo sapiens",
        description=(
            "Time-series phospho-proteomics of EGFR signalling in breast cancer cell lines."
        ),
    )
    study2 = Study(
        id=_id(), name="AKT1/MAPK1 Cross-talk Study", modality="ptm", organism="Homo sapiens",
        description="Dual PTM profiling of AKT1 and MAPK1 under hypoxia and normoxia conditions.",
    )
    db.add_all([study1, study2])
    db.flush()

    ds1 = Dataset(id=_id(), study_id=study1.id, name="MCF7 EGF time-course")
    ds2 = Dataset(id=_id(), study_id=study2.id, name="HeLa hypoxia panel")
    db.add_all([ds1, ds2])
    db.flush()

    samples = [
        Sample(
            id=_id(), dataset_id=ds1.id, name="MCF7_t0",
            condition="control", disease="Breast adenocarcinoma",
        ),
        Sample(
            id=_id(), dataset_id=ds1.id, name="MCF7_t30",
            condition="EGF 30min", disease="Breast adenocarcinoma",
        ),
        Sample(
            id=_id(), dataset_id=ds1.id, name="MCF7_t120",
            condition="EGF 120min", disease="Breast adenocarcinoma",
        ),
        Sample(
            id=_id(), dataset_id=ds2.id, name="HeLa_normoxia",
            condition="normoxia", disease="Cervical cancer",
        ),
        Sample(
            id=_id(), dataset_id=ds2.id, name="HeLa_hypoxia",
            condition="hypoxia", disease="Cervical cancer",
        ),
    ]
    db.add_all(samples)
    db.flush()

    assay1 = Assay(id=_id(), sample_id=samples[0].id, assay_type="ms", platform="Orbitrap Fusion")
    assay2 = Assay(id=_id(), sample_id=samples[1].id, assay_type="ms", platform="Orbitrap Fusion")
    assay3 = Assay(id=_id(), sample_id=samples[3].id, assay_type="ms", platform="Q Exactive")
    db.add_all([assay1, assay2, assay3])
    db.flush()

    timepoints = [
        Timepoint(id=_id(), label="0 min", value=0.0, unit="min"),
        Timepoint(id=_id(), label="15 min", value=15.0, unit="min"),
        Timepoint(id=_id(), label="30 min", value=30.0, unit="min"),
        Timepoint(id=_id(), label="60 min", value=60.0, unit="min"),
        Timepoint(id=_id(), label="120 min", value=120.0, unit="min"),
    ]
    db.add_all(timepoints)
    db.flush()

    # Proteins
    egfr = Protein(id=_id(), uniprot_id="P00533", gene_name="EGFR",
                   name="Epidermal growth factor receptor", organism="Homo sapiens")
    akt1 = Protein(id=_id(), uniprot_id="P31749", gene_name="AKT1",
                   name="RAC-alpha serine/threonine-protein kinase", organism="Homo sapiens")
    mapk1 = Protein(id=_id(), uniprot_id="P28482", gene_name="MAPK1",
                    name="Mitogen-activated protein kinase 1", organism="Homo sapiens")
    db.add_all([egfr, akt1, mapk1])
    db.flush()

    # PTM sites
    sites = [
        PtmSite(id=_id(), protein_id=egfr.id, residue="Y", position=1068, modification="Phospho",
                description="Autophosphorylation site; activating"),
        PtmSite(id=_id(), protein_id=egfr.id, residue="Y", position=1086, modification="Phospho",
                description="Src family kinase target"),
        PtmSite(id=_id(), protein_id=akt1.id, residue="S", position=473, modification="Phospho",
                description="mTORC2 target; activating"),
        PtmSite(id=_id(), protein_id=akt1.id, residue="T", position=308, modification="Phospho",
                description="PDK1 target"),
        PtmSite(id=_id(), protein_id=mapk1.id, residue="T", position=185, modification="Phospho",
                description="Dual phosphorylation TEY motif"),
        PtmSite(id=_id(), protein_id=mapk1.id, residue="Y", position=187, modification="Phospho",
                description="Dual phosphorylation TEY motif"),
    ]
    db.add_all(sites)
    db.flush()

    # PTM measurements (realistic log2 ratios across timepoints)
    import random
    random.seed(42)
    for site in sites:
        for i, tp in enumerate(timepoints):
            base = random.uniform(0.2, 1.5)
            db.add(PtmMeasurement(
                id=_id(), ptm_site_id=site.id, assay_id=assay1.id,
                timepoint_id=tp.id, condition="EGF",
                value=base * (1 + 0.3 * i),
                log2_ratio=base * (1 + 0.3 * i) - 1.0,
                p_value=random.uniform(0.001, 0.05),
            ))

    # Ontology / annotations
    doid = OntologyTerm(
        id=_id(), ontology="DOID", accession="DOID:1612",
        label="breast cancer",
        description="A thoracic cancer that originates in the mammary gland.",
    )
    db.add(doid)
    db.flush()

    db.add(Annotation(id=_id(), study_id=study1.id, entity_type="study", entity_id=study1.id,
                      key="disease", value="breast cancer", ontology_term_id=doid.id))
    db.commit()


# ---------------------------------------------------------------------------
# RNA-seq seed
# ---------------------------------------------------------------------------

GENES = [
    ("BRCA1", "ENSG00000012048", "17", 43044295, 43125483, "-"),
    ("TP53", "ENSG00000141510", "17", 7661779, 7687538, "-"),
    ("MYC", "ENSG00000136997", "8", 127735434, 127742951, "+"),
    ("CDKN2A", "ENSG00000147889", "9", 21967751, 21995301, "+"),
    ("PTEN", "ENSG00000171862", "10", 89622870, 89731687, "-"),
    ("RB1", "ENSG00000139687", "13", 48877886, 49056026, "-"),
    ("KRAS", "ENSG00000133703", "12", 25205246, 25250929, "-"),
    ("VEGFA", "ENSG00000112715", "6", 43770209, 43786487, "+"),
    ("HIF1A", "ENSG00000100644", "14", 61695512, 61748169, "+"),
    ("STAT3", "ENSG00000168610", "17", 42313326, 42388568, "-"),
]


def seed_rnaseq(db: Session) -> None:
    """10 genes, RNA-seq expression measurements.

    Safe to re-run: skips if gene features already exist.
    """
    if db.scalar(select(func.count()).select_from(GeneFeature)) > 0:
        print("  RNA-seq data already present, skipping.")
        return
    import random
    random.seed(7)

    study = Study(
        id=_id(), name="Hypoxia RNA-seq Panel", modality="rnaseq", organism="Homo sapiens",
        description="Bulk RNA-seq of HeLa cells under normoxia/hypoxia conditions.",
    )
    db.add(study)
    db.flush()

    ds = Dataset(id=_id(), study_id=study.id, name="HeLa RNAseq 2024")
    db.add(ds)
    db.flush()

    samples = [
        Sample(id=_id(), dataset_id=ds.id, name="norm_rep1", condition="normoxia"),
        Sample(id=_id(), dataset_id=ds.id, name="norm_rep2", condition="normoxia"),
        Sample(id=_id(), dataset_id=ds.id, name="hyp_rep1", condition="hypoxia"),
        Sample(id=_id(), dataset_id=ds.id, name="hyp_rep2", condition="hypoxia"),
    ]
    db.add_all(samples)
    db.flush()

    assays = [
        Assay(id=_id(), sample_id=s.id, assay_type="rnaseq", platform="Illumina NovaSeq")
        for s in samples
    ]
    db.add_all(assays)
    db.flush()

    for gene_name, ensembl_id, chrom, start, end, strand in GENES:
        feat = Feature(id=_id(), feature_type="gene", name=gene_name, accession=ensembl_id)
        db.add(feat)
        db.flush()

        gf = GeneFeature(
            id=_id(), feature_id=feat.id, ensembl_id=ensembl_id, gene_name=gene_name,
            chromosome=chrom, start_pos=start, end_pos=end, strand=strand, biotype="protein_coding",
        )
        db.add(gf)
        db.flush()

        tx = TranscriptFeature(id=_id(), gene_id=gf.id,
                               ensembl_transcript_id=ensembl_id.replace("ENSG", "ENST"),
                               transcript_name=f"{gene_name}-201", biotype="protein_coding",
                               length_bp=end - start)
        db.add(tx)

        sample_by_id = {s.id: s for s in samples}
        for assay in assays:
            sample = sample_by_id[assay.sample_id]
            is_hyp = sample.condition == "hypoxia"
            base_count = random.randint(500, 8000)
            tpm_val = base_count / 10.0 * (
                1.4 if is_hyp and gene_name in ("HIF1A", "VEGFA") else 1.0
            )
            db.add(ExpressionMeasurement(
                id=_id(), gene_id=gf.id, assay_id=assay.id,
                raw_count=base_count, tpm=tpm_val, fpkm=tpm_val * 0.9,
                log2_cpm=float(f"{(tpm_val / 1000 + 1):.4f}"),
            ))

    db.commit()


# ---------------------------------------------------------------------------
# Alignment job seed
# ---------------------------------------------------------------------------

SEQ_A = ">seq_a\nMKTLLLTLVVVTIVLAFLSSQILAQAGPRAAPGRGLQSGVTTSGGSSRRSSRSSSRGRRLSSRGSSRRRSSRGR"
SEQ_B = ">seq_b\nMKTLLLTLVVVTIVLAFLSSQILAQAGPRAAPGRGLQSGVTTSGGSSRRSSRSSSRGRRLSSRGSSRRRSSRGG"
SEQ_C = ">seq_c\nMGSSHHHHHHSSGLVPRGSHMASMTGGQQMGRDPNSSTATNSATGGGAPAPSWPLSSSVPSQKTYQGSYGFR"


def seed_jobs(db: Session) -> None:
    """3 demo alignment jobs with mock output files.

    Safe to re-run: skips if jobs already exist.
    Uses the configured storage root (settings.storage_local_root).
    """
    if db.scalar(select(func.count()).select_from(Job)) > 0:
        print("  Jobs already present, skipping.")
        return

    storage_root = Path(settings.storage_local_root)
    storage_root.mkdir(parents=True, exist_ok=True)

    job_defs = [
        ("global", SEQ_A, SEQ_B, {"gap_open": "10", "gap_extend": "0.5", "matrix": "BLOSUM62"}),
        ("local", SEQ_A, SEQ_C, {"gap_open": "8", "gap_extend": "0.5", "matrix": "BLOSUM62"}),
        ("lcs", SEQ_B, SEQ_C, {}),
    ]

    for job_type, seq_a, seq_b, params in job_defs:
        job = Job(id=_id(), job_type=job_type, status="completed")
        db.add(job)
        db.flush()

        db.add(JobInput(
            id=_id(), job_id=job.id, label="sequence_a",
            content_type="fasta", inline_content=seq_a,
        ))
        db.add(JobInput(
            id=_id(), job_id=job.id, label="sequence_b",
            content_type="fasta", inline_content=seq_b,
        ))

        for k, v in params.items():
            db.add(JobParam(id=_id(), job_id=job.id, key=k, value=v))

        logs = [
            (0, "INFO", "Job queued"),
            (1, "INFO", f"Running {job_type} alignment"),
            (2, "INFO", "Alignment completed — score 142.5"),
            (3, "INFO", "Writing output files"),
            (4, "INFO", "Done"),
        ]
        for seq, level, msg in logs:
            db.add(JobLog(id=_id(), job_id=job.id, sequence=seq, level=level, message=msg))

        # Write a mock result file
        out_dir = storage_root / "jobs" / job.id
        out_dir.mkdir(parents=True, exist_ok=True)
        result_file = out_dir / "result.txt"
        result_file.write_text(
            f"Job: {job.id}\nType: {job_type}\nScore: 142.5\n\n"
            f"Sequence A:\n{seq_a}\n\nSequence B:\n{seq_b}\n\n"
            "Alignment:\nSEQ_A: MKTLLLT---LVVVTIVLAFLSS\n"
            "       |||||||   |||||||||||||||||\n"
            "SEQ_B: MKTLLLTXYZLVVVTIVLAFLSS\n"
        )
        db.add(JobOutput(
            id=_id(), job_id=job.id, filename="result.txt",
            storage_path=f"jobs/{job.id}/result.txt",
            content_type="text/plain",
            size_bytes=result_file.stat().st_size,
        ))

    db.commit()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def run() -> None:
    import app.models  # noqa: F401 — ensure all models are registered
    from app.db.session import engine
    from app.models.base import Base

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        seed_ptm(db)
        seed_rnaseq(db)
        seed_jobs(db)

    print("✓ Database seeded successfully.")


if __name__ == "__main__":
    run()
