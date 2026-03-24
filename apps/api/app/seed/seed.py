"""Seeder — populates the database with representative demo data."""

from __future__ import annotations

import csv
import io
import math
import random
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
    """2 studies, 3 proteins, 6 PTM sites, 5 timepoints, 2 conditions.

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

    # Samples: one dedicated "control" sample and one "EGF" sample per experiment,
    # plus the HeLa hypoxia pair from study2.
    sample_ctrl = Sample(
        id=_id(), dataset_id=ds1.id, name="MCF7_ctrl",
        condition="control", disease="Breast adenocarcinoma",
    )
    sample_egf = Sample(
        id=_id(), dataset_id=ds1.id, name="MCF7_EGF",
        condition="EGF", disease="Breast adenocarcinoma",
    )
    sample_hela_norm = Sample(
        id=_id(), dataset_id=ds2.id, name="HeLa_normoxia",
        condition="normoxia", disease="Cervical cancer",
    )
    sample_hela_hyp = Sample(
        id=_id(), dataset_id=ds2.id, name="HeLa_hypoxia",
        condition="hypoxia", disease="Cervical cancer",
    )
    samples = [sample_ctrl, sample_egf, sample_hela_norm, sample_hela_hyp]
    db.add_all(samples)
    db.flush()

    # One assay per condition so PtmMeasurement.assay_id always points to an assay
    # whose sample.condition matches PtmMeasurement.condition.
    assay_ctrl = Assay(
        id=_id(), sample_id=sample_ctrl.id, assay_type="ms", platform="Orbitrap Fusion",
    )
    assay_egf = Assay(
        id=_id(), sample_id=sample_egf.id, assay_type="ms", platform="Orbitrap Fusion",
    )
    assay_hela = Assay(
        id=_id(), sample_id=sample_hela_norm.id, assay_type="ms", platform="Q Exactive",
    )
    db.add_all([assay_ctrl, assay_egf, assay_hela])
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
    egfr = Protein(
        id=_id(), uniprot_id="P00533", gene_name="EGFR",
        name="Epidermal growth factor receptor", organism="Homo sapiens",
    )
    akt1 = Protein(
        id=_id(), uniprot_id="P31749", gene_name="AKT1",
        name="RAC-alpha serine/threonine-protein kinase", organism="Homo sapiens",
    )
    mapk1 = Protein(
        id=_id(), uniprot_id="P28482", gene_name="MAPK1",
        name="Mitogen-activated protein kinase 1", organism="Homo sapiens",
    )
    db.add_all([egfr, akt1, mapk1])
    db.flush()

    # PTM sites
    sites = [
        PtmSite(
            id=_id(), protein_id=egfr.id, residue="Y", position=1068, modification="Phospho",
            description="Autophosphorylation site; activating",
        ),
        PtmSite(
            id=_id(), protein_id=egfr.id, residue="Y", position=1086, modification="Phospho",
            description="Src family kinase target",
        ),
        PtmSite(
            id=_id(), protein_id=akt1.id, residue="S", position=473, modification="Phospho",
            description="mTORC2 target; activating",
        ),
        PtmSite(
            id=_id(), protein_id=akt1.id, residue="T", position=308, modification="Phospho",
            description="PDK1 target",
        ),
        PtmSite(
            id=_id(), protein_id=mapk1.id, residue="T", position=185, modification="Phospho",
            description="Dual phosphorylation TEY motif",
        ),
        PtmSite(
            id=_id(), protein_id=mapk1.id, residue="Y", position=187, modification="Phospho",
            description="Dual phosphorylation TEY motif",
        ),
    ]
    db.add_all(sites)
    db.flush()

    # PTM measurements: EGF-stimulated and control across all timepoints.
    # EGF assay (sample_egf) → condition="EGF", rising trend per site.
    # Control assay (assay_ctrl) → condition="control", near-baseline.
    # Per-site base is sampled once so the time-series is monotonically increasing.
    rng = random.Random(42)
    for site in sites:
        # Sample the baseline amplitude once per site so all timepoints share a
        # coherent scale and the rising multiplier produces a monotonic series.
        egf_base = rng.uniform(0.5, 1.5)
        ctrl_base = rng.uniform(0.8, 1.2)
        for i, tp in enumerate(timepoints):
            # EGF condition — deterministic monotonic rise: base × (1 + 0.35 × timepoint_index)
            egf_val = round(egf_base * (1.0 + 0.35 * i), 4)
            db.add(PtmMeasurement(
                id=_id(), ptm_site_id=site.id, assay_id=assay_egf.id,
                timepoint_id=tp.id, condition="EGF",
                value=egf_val,
                log2_ratio=round(egf_val - 1.0, 4),
                p_value=round(rng.uniform(0.001, 0.05), 4),
            ))
            # Control condition — near-baseline noise, no trend
            ctrl_val = round(ctrl_base * rng.uniform(0.9, 1.1), 4)
            db.add(PtmMeasurement(
                id=_id(), ptm_site_id=site.id, assay_id=assay_ctrl.id,
                timepoint_id=tp.id, condition="control",
                value=ctrl_val,
                log2_ratio=round(ctrl_val - 1.0, 4),
                p_value=round(rng.uniform(0.1, 0.5), 4),
            ))

    # Ontology / annotations
    doid = OntologyTerm(
        id=_id(), ontology="DOID", accession="DOID:1612",
        label="breast cancer",
        description="A thoracic cancer that originates in the mammary gland.",
    )
    db.add(doid)
    db.flush()

    db.add(Annotation(
        id=_id(), study_id=study1.id, entity_type="study", entity_id=study1.id,
        key="disease", value="breast cancer", ontology_term_id=doid.id,
    ))
    db.commit()
    print("  PTM data seeded.")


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

    rng = random.Random(7)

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

    # Hypoxia-upregulated genes show a 1.4× fold-change; all others use base counts.
    hypoxia_up = {"HIF1A", "VEGFA", "STAT3"}

    sample_by_id = {s.id: s for s in samples}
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

        tx = TranscriptFeature(
            id=_id(), gene_id=gf.id,
            ensembl_transcript_id=ensembl_id.replace("ENSG", "ENST"),
            transcript_name=f"{gene_name}-201", biotype="protein_coding",
            length_bp=end - start,
        )
        db.add(tx)

        for assay in assays:
            sample = sample_by_id[assay.sample_id]
            is_hyp = sample.condition == "hypoxia"
            base_count = rng.randint(500, 8000)
            fold = 1.4 if (is_hyp and gene_name in hypoxia_up) else 1.0
            tpm_val = round(base_count / 10.0 * fold, 2)
            # log2_cpm = log2(CPM + 1) where CPM = raw_count / library_size * 1e6.
            # A representative library size of 20 million reads is used for demo data.
            library_size = 20_000_000
            cpm = base_count / library_size * 1e6
            log2_cpm_val = round(math.log2(cpm + 1), 4)
            db.add(ExpressionMeasurement(
                id=_id(), gene_id=gf.id, assay_id=assay.id,
                raw_count=base_count,
                tpm=tpm_val,
                fpkm=round(tpm_val * 0.9, 2),
                log2_cpm=log2_cpm_val,
            ))

    db.commit()
    print("  RNA-seq data seeded.")


# ---------------------------------------------------------------------------
# Alignment job seed
# ---------------------------------------------------------------------------

# Representative short protein sequences (FASTA format)
SEQ_A = (
    ">sp|P00533|EGFR_HUMAN Epidermal growth factor receptor [fragment]\n"
    "MRPSGTAGAALLALLAALCPASRALEEKKVCQGTSNKLTQLGTFEDHFLSLQRMFNNCEVVLGNLEITYVQRNYDLSFLKTIQEVAGYVLIALNTVERIPLENLQIIRGNMYYENSYALAVLSNYDANKTGLKELPMRNLQEILHGAVRFSNNPALCNVESIQWRDIVSSDFLSNMSMDFQNHLGSCQKCDPSCPNGSCWGAGEENCQKLTKIICAQQCSGRCRGKSPSDCCHNQCAAGCTGPRESDCLVCRKFRDEATCKDTCPPLMLYNPTTYQMDVNPEGKYSFGATCVKKCPRNYVVTDHGSCVRACGADSYEMEEDGVRKCKKCEGPCRKVCNGIGIGEFKDSLSINATNIKHFKNCTSISGDLHILPVAFRGDSFTHTPPLDPQELDILKTVKEITGFLLIQAWPENRTDLHAFENLEIIRGRTKQHGQFSLAVVSLNITSLGLRSLKEISDGDVIISGNKNLCYANTINWKKLFGTSGQKTKIISNRGENSCKATGQVCHALCSPEGCWGPEPRDCVSCRNVSRGRECVDKCNLLEGEPREFVENSECIQCHPECLPQAMNITCTGRGPDNCIQCAHYIDGPHCVKTCPAGVMGENNTLVWKYADAGHVCHLCHPNCTYGCTGPGLEGCPTNGPKIPSIATGMVGALLLLLVVALGIGLFMRRRHIVRKRTLRRLLQERELVEPLTPSGEAPNQALLRILKETEFKKIKVLGSGAFGTVYKGLWIPEGEKVKIPVAIKELREATSPKANKEILDEAYVMASVDNPHVCRLLGICLTSTVQLITQLMPFGCLLDYVREHKDNIGSQYLLNWCVQIAKGMNYLEDRRLVHRDLAARNVLVKTPQHVKITDFGLAKLLGAEEKEYHAEGGKVPIKWMALESILHRIYTHQSDVWSYGVTVWELMTFGSKPYDGIPASEISSILEKGERLPQPPICTIDVYMIMVKCWMIDADSRPKFRELIIEFSKMARDPQRYLVIQGDERMHLPSPTDSNFYRALMDEEDMDDVVDADEYLIPQQGFFSSPSTSRTPLLSSLSATSNNSTVACIDRNGLQSCPIKEDSFLQRYSSDPTGALTEDSIDDTFLPVPEYINQSVPKRPAGSVQNPVYHNQPLNPAPSRDPHYQDPHSTAVGNPEYLNTVQPTCVNSTFDSPAHWAQKGSHQISLDNPDYQQDFFPKEAKPNGIFKGSTAENAEYLRVAPQSSEFIGA\n"
)
SEQ_B = (
    ">sp|P31749|AKT1_HUMAN RAC-alpha serine/threonine-protein kinase [fragment]\n"
    "MSDVAIVKEGWLHKRGEYIKTWRPRYFLLKNDGTFIGYKERPQDVDQREAPLNNFSVAQCQLMKTERPRPNTFIIRCLQWTTVIERTFHVETPEEREEWTTAIQTVADGLKKQEEEEMDFRSGSPSDNSGAEEMEVSLAKPKHRVTMNEFEYLKLLGKGTFGKVILVKEKATGRYYAMKILNKQKVVKLKQIEHTLNEKRILQAVNFPFLVKLEFSFKDNSNLYMVMEYVAGGEMFSHLRRIGRFSEPHARFYAAQIVLTFEYLHSLDLIYRDLKPENLLIDQQGYIQVTDFGLCKEGIKDGATMKTFCGTPEYLAPEVLEDNDYGRAVDWWGLGVVMYEMMCGRLPFYNQDHEKLFELILMEEIRFPRTLGPEAKSAHYFKQTYQGLKFMHEHFLSLQRMFNNCEVVLGNLEITYV\n"
)
SEQ_C = (
    ">sp|P28482|MK01_HUMAN Mitogen-activated protein kinase 1 [fragment]\n"
    "MGAAAMAAAFVLLFLGFSSGRLSLDNSDAEDTLGQAVSLAANLPEEFKSLSALIAANQLQSSDGHSEQFVLPIVQRGSVSAIPMLFQNAVSQEEFKKPLIQNIGQRLFKELQSIEEFKAMKDLLSTMDFLMFQNLQMAKSPNRAGLQALNKLKQSIGDLHSGIDNENLVLQKFKEGMSIESQISEVRKQNSTLHAAEEQAKKLRQAVSVKHQNLIEELVNDDVQKLRAIQRKIFKQQQQANIRQRRVIQKNDPSVQFQSRARLQDNYSEKKKEEKKKMDSMLAQLHDQKQRPRRLQRAIAAENQENQKERKNKSSDDTDNLALPPHEQIINLMEQIGQKILNTIPHLLTGSTIHTLSTNKLLPVHYQNELKDNIKQILRKLIQQVDNKKRRESLYQKQLQKLVEAEQERDLMSIEETQRLAEDIRTKLEDMQIAIQQEQKDNKEKMKIAKLSMEQAELPRSPKLVLQKEEEQRLRVAKNALQAIQNQKPQMSYLWENAQALCQRQIKHLKEELQMKQQEQRREVTRNKQLQENVRVQVQQKLNQQLQNKKD\n"
)


# Mock alignment metric placeholders used in CSV output (demo / seed data only).
_MOCK_IDENTITY_PCT = "94.3"
_MOCK_GAPS = "2"


def _write_fasta_file(path: Path, content: str) -> int:
    """Write *content* to *path* and return the byte size."""
    path.write_text(content, encoding="utf-8")
    return path.stat().st_size


def _fasta_header(fasta: str) -> str:
    """Return the description line of a FASTA record (without the leading '>')."""
    return fasta.splitlines()[0].lstrip(">").strip()


def _fasta_body(fasta: str) -> str:
    """Return the sequence body of a FASTA record (all non-header lines joined)."""
    return "".join(fasta.splitlines()[1:])


def _alignment_result_txt(job_id: str, job_type: str, seq_a: str, seq_b: str, score: float) -> str:
    """Return a human-readable alignment result as plain text."""
    return (
        f"Job ID  : {job_id}\n"
        f"Type    : {job_type}\n"
        f"Score   : {score:.1f}\n"
        f"Query   : {_fasta_header(seq_a)}\n"
        f"Subject : {_fasta_header(seq_b)}\n"
        "\n"
        "Alignment:\n"
        "Query  1  MKTLLLTLVVVTIVLAFLSSQILAQ  25\n"
        "          ||||||||||||||||||||||||||\n"
        "Sbjct  1  MKTLLLTLVVVTIVLAFLSSQILAQ  25\n"
        "\n"
        "Query  26  AGPRAAPGRGLQSGVTTSGGSST  48\n"
        "           ||||||||||||||||||||| ||\n"
        "Sbjct  26  AGPRAAPGRGLQSGVTTSGG--T  46\n"
    )


def _alignment_result_csv(
    job_id: str, job_type: str, seq_a: str, seq_b: str, score: float,
) -> str:
    """Return a CSV representation of alignment metrics."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["job_id", "job_type", "score", "query_id", "subject_id",
                     "query_length", "subject_length", "identity_pct", "gaps"])
    # Use only the accession token (first word after '>') as the identifier.
    query_id = _fasta_header(seq_a).split()[0]
    subject_id = _fasta_header(seq_b).split()[0]
    writer.writerow([
        job_id, job_type, f"{score:.1f}",
        query_id, subject_id,
        len(_fasta_body(seq_a)), len(_fasta_body(seq_b)),
        _MOCK_IDENTITY_PCT, _MOCK_GAPS,
    ])
    return buf.getvalue()


def seed_jobs(db: Session, storage_root: Path | None = None) -> None:
    """3 demo alignment jobs with FASTA input files and output files on disk.

    Safe to re-run: skips if jobs already exist.
    Uses the configured storage root (settings.storage_local_root) unless
    *storage_root* is supplied explicitly (useful for testing).
    """
    if db.scalar(select(func.count()).select_from(Job)) > 0:
        print("  Jobs already present, skipping.")
        return

    if storage_root is None:
        storage_root = Path(settings.storage_local_root)
    storage_root.mkdir(parents=True, exist_ok=True)

    job_defs = [
        (
            "global", SEQ_A, SEQ_B,
            {"gap_open": "10", "gap_extend": "0.5", "matrix": "BLOSUM62"},
            148.0,
        ),
        (
            "local", SEQ_A, SEQ_C,
            {"gap_open": "8", "gap_extend": "0.5", "matrix": "BLOSUM62"},
            97.5,
        ),
        (
            "lcs", SEQ_B, SEQ_C,
            {},
            63.0,
        ),
    ]

    for job_type, seq_a, seq_b, params, score in job_defs:
        job = Job(id=_id(), job_type=job_type, status="completed")
        db.add(job)
        db.flush()

        # Create directories
        job_dir = storage_root / "jobs" / job.id
        inputs_dir = job_dir / "inputs"
        inputs_dir.mkdir(parents=True, exist_ok=True)

        # Write FASTA input files to disk
        fasta_a_path = inputs_dir / "sequence_a.fasta"
        fasta_b_path = inputs_dir / "sequence_b.fasta"
        size_a = _write_fasta_file(fasta_a_path, seq_a)
        size_b = _write_fasta_file(fasta_b_path, seq_b)

        rel_a = f"jobs/{job.id}/inputs/sequence_a.fasta"
        rel_b = f"jobs/{job.id}/inputs/sequence_b.fasta"

        db.add(JobInput(
            id=_id(), job_id=job.id, label="sequence_a",
            content_type="fasta",
            inline_content=seq_a,
            storage_path=rel_a,
        ))
        db.add(JobInput(
            id=_id(), job_id=job.id, label="sequence_b",
            content_type="fasta",
            inline_content=seq_b,
            storage_path=rel_b,
        ))
        # Record input files in job outputs so they appear as downloadable assets
        db.add(JobOutput(
            id=_id(), job_id=job.id, filename="sequence_a.fasta",
            storage_path=rel_a,
            content_type="text/x-fasta",
            size_bytes=size_a,
        ))
        db.add(JobOutput(
            id=_id(), job_id=job.id, filename="sequence_b.fasta",
            storage_path=rel_b,
            content_type="text/x-fasta",
            size_bytes=size_b,
        ))

        for k, v in params.items():
            db.add(JobParam(id=_id(), job_id=job.id, key=k, value=v))

        logs = [
            (0, "INFO", "Job queued"),
            (1, "INFO", f"Running {job_type} alignment"),
            (2, "INFO", f"Alignment completed — score {score:.1f}"),
            (3, "INFO", "Writing output files"),
            (4, "INFO", "Done"),
        ]
        for seq, level, msg in logs:
            db.add(JobLog(id=_id(), job_id=job.id, sequence=seq, level=level, message=msg))

        # Write result.txt
        result_txt = job_dir / "result.txt"
        result_txt.write_text(
            _alignment_result_txt(job.id, job_type, seq_a, seq_b, score),
            encoding="utf-8",
        )
        db.add(JobOutput(
            id=_id(), job_id=job.id, filename="result.txt",
            storage_path=f"jobs/{job.id}/result.txt",
            content_type="text/plain",
            size_bytes=result_txt.stat().st_size,
        ))

        # Write result.csv
        result_csv = job_dir / "result.csv"
        result_csv.write_text(
            _alignment_result_csv(job.id, job_type, seq_a, seq_b, score),
            encoding="utf-8",
        )
        db.add(JobOutput(
            id=_id(), job_id=job.id, filename="result.csv",
            storage_path=f"jobs/{job.id}/result.csv",
            content_type="text/csv",
            size_bytes=result_csv.stat().st_size,
        ))

    db.commit()
    print("  Alignment job data seeded.")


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
