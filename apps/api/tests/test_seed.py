"""Tests for the database seeder."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.dialects.sqlite.base import SQLiteTypeCompiler
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 — register all ORM models
from app.models.base import Base
from app.models.core import Annotation, Assay, Dataset, OntologyTerm, Sample, Study, Timepoint
from app.models.jobs import Job, JobInput, JobOutput
from app.models.ptm import Protein, PtmMeasurement, PtmSite
from app.models.rnaseq import ExpressionMeasurement, GeneFeature
from app.seed.seed import seed_jobs, seed_ptm, seed_rnaseq

# ---------------------------------------------------------------------------
# Shared SQLite engine for seeder tests (function-scoped — each test is
# isolated so that idempotency checks work correctly).
# ---------------------------------------------------------------------------

def _sqlite_visit_JSONB(self, type_, **kw: object) -> str:
    return "TEXT"


SQLiteTypeCompiler.visit_JSONB = _sqlite_visit_JSONB  # type: ignore[attr-defined]


@pytest.fixture()
def db_session():
    """Provide a fresh in-memory SQLite session for each test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# PTM seed tests
# ---------------------------------------------------------------------------

class TestSeedPtm:
    def test_creates_proteins(self, db_session):
        seed_ptm(db_session)
        count = db_session.scalar(select(func.count()).select_from(Protein))
        assert count == 3

    def test_protein_gene_names(self, db_session):
        seed_ptm(db_session)
        genes = {
            r for (r,) in db_session.execute(select(Protein.gene_name)).all()
        }
        assert genes == {"EGFR", "AKT1", "MAPK1"}

    def test_creates_ptm_sites(self, db_session):
        seed_ptm(db_session)
        count = db_session.scalar(select(func.count()).select_from(PtmSite))
        assert count >= 5

    def test_creates_measurements_for_two_conditions(self, db_session):
        seed_ptm(db_session)
        conditions = {
            r for (r,) in db_session.execute(
                select(PtmMeasurement.condition).distinct()
            ).all()
        }
        assert "EGF" in conditions
        assert "control" in conditions

    def test_creates_five_timepoints(self, db_session):
        seed_ptm(db_session)
        count = db_session.scalar(select(func.count()).select_from(Timepoint))
        assert count == 5

    def test_creates_studies(self, db_session):
        seed_ptm(db_session)
        count = db_session.scalar(
            select(func.count()).select_from(Study).where(Study.modality == "ptm")
        )
        assert count == 2

    def test_creates_datasets_and_samples(self, db_session):
        seed_ptm(db_session)
        assert db_session.scalar(select(func.count()).select_from(Dataset)) == 2
        # 2 ds1 samples (ctrl + EGF) + 2 ds2 samples (normoxia + hypoxia)
        assert db_session.scalar(select(func.count()).select_from(Sample)) == 4

    def test_creates_assays(self, db_session):
        seed_ptm(db_session)
        assert db_session.scalar(select(func.count()).select_from(Assay)) == 3

    def test_creates_ontology_term_and_annotation(self, db_session):
        seed_ptm(db_session)
        assert db_session.scalar(select(func.count()).select_from(OntologyTerm)) == 1
        assert db_session.scalar(select(func.count()).select_from(Annotation)) == 1

    def test_idempotent(self, db_session):
        seed_ptm(db_session)
        seed_ptm(db_session)  # second call is a no-op
        count = db_session.scalar(select(func.count()).select_from(Protein))
        assert count == 3

    def test_measurement_values_are_positive(self, db_session):
        seed_ptm(db_session)
        values = [
            r for (r,) in db_session.execute(select(PtmMeasurement.value)).all()
        ]
        assert all(v is not None and v > 0 for v in values)

    def test_egf_measurements_increase_over_time(self, db_session):
        """EGF condition should show rising signal across timepoints for each site."""
        seed_ptm(db_session)
        egfr = db_session.scalar(select(Protein).where(Protein.gene_name == "EGFR"))
        assert egfr is not None
        site = db_session.scalar(select(PtmSite).where(PtmSite.protein_id == egfr.id))
        assert site is not None
        measurements = db_session.execute(
            select(PtmMeasurement, Timepoint)
            .join(Timepoint, PtmMeasurement.timepoint_id == Timepoint.id)
            .where(PtmMeasurement.ptm_site_id == site.id)
            .where(PtmMeasurement.condition == "EGF")
            .order_by(Timepoint.value)
        ).all()
        values = [m.PtmMeasurement.value for m in measurements]
        # All timepoints must be strictly increasing (monotonic guarantee from fixed base)
        assert all(values[i] < values[i + 1] for i in range(len(values) - 1))

    def test_egf_assay_condition_consistent(self, db_session):
        """EGF measurements must be linked to an assay whose sample has condition='EGF'."""
        seed_ptm(db_session)
        egf_measurements = db_session.execute(
            select(PtmMeasurement, Assay, Sample)
            .join(Assay, PtmMeasurement.assay_id == Assay.id)
            .join(Sample, Assay.sample_id == Sample.id)
            .where(PtmMeasurement.condition == "EGF")
        ).all()
        assert len(egf_measurements) > 0
        for row in egf_measurements:
            assert row.Sample.condition == "EGF", (
                f"EGF measurement linked to sample with condition={row.Sample.condition!r}"
            )

    def test_control_assay_condition_consistent(self, db_session):
        """Control measurements must be linked to an assay whose sample has condition='control'."""
        seed_ptm(db_session)
        ctrl_measurements = db_session.execute(
            select(PtmMeasurement, Assay, Sample)
            .join(Assay, PtmMeasurement.assay_id == Assay.id)
            .join(Sample, Assay.sample_id == Sample.id)
            .where(PtmMeasurement.condition == "control")
        ).all()
        assert len(ctrl_measurements) > 0
        for row in ctrl_measurements:
            assert row.Sample.condition == "control", (
                f"Control measurement linked to sample with condition={row.Sample.condition!r}"
            )


# ---------------------------------------------------------------------------
# RNA-seq seed tests
# ---------------------------------------------------------------------------

class TestSeedRnaseq:
    def test_creates_genes(self, db_session):
        seed_rnaseq(db_session)
        count = db_session.scalar(select(func.count()).select_from(GeneFeature))
        assert count == 10

    def test_gene_names(self, db_session):
        seed_rnaseq(db_session)
        names = {r for (r,) in db_session.execute(select(GeneFeature.gene_name)).all()}
        assert "HIF1A" in names
        assert "VEGFA" in names
        assert "TP53" in names

    def test_creates_expression_measurements(self, db_session):
        seed_rnaseq(db_session)
        count = db_session.scalar(select(func.count()).select_from(ExpressionMeasurement))
        # 10 genes × 4 assays
        assert count == 40

    def test_hypoxia_hif1a_upregulated(self, db_session):
        """HIF1A should have higher mean TPM under hypoxia than normoxia."""
        seed_rnaseq(db_session)
        hif1a = db_session.scalar(
            select(GeneFeature).where(GeneFeature.gene_name == "HIF1A")
        )
        assert hif1a is not None
        meas = db_session.execute(
            select(ExpressionMeasurement, Assay, Sample)
            .join(Assay, ExpressionMeasurement.assay_id == Assay.id)
            .join(Sample, Assay.sample_id == Sample.id)
            .where(ExpressionMeasurement.gene_id == hif1a.id)
        ).all()
        hyp_tpm = [r.ExpressionMeasurement.tpm for r in meas if r.Sample.condition == "hypoxia"]
        norm_tpm = [r.ExpressionMeasurement.tpm for r in meas if r.Sample.condition == "normoxia"]
        assert sum(hyp_tpm) / len(hyp_tpm) > sum(norm_tpm) / len(norm_tpm)

    def test_creates_rnaseq_study(self, db_session):
        seed_rnaseq(db_session)
        count = db_session.scalar(
            select(func.count()).select_from(Study).where(Study.modality == "rnaseq")
        )
        assert count == 1

    def test_log2_cpm_is_correct(self, db_session):
        """log2_cpm should equal log2(CPM + 1) using a 20 M-read library size."""
        import math
        seed_rnaseq(db_session)
        meas = db_session.execute(select(ExpressionMeasurement)).scalars().first()
        assert meas is not None
        library_size = 20_000_000
        expected = round(math.log2(meas.raw_count / library_size * 1e6 + 1), 4)
        assert meas.log2_cpm == expected

    def test_idempotent(self, db_session):
        seed_rnaseq(db_session)
        seed_rnaseq(db_session)
        count = db_session.scalar(select(func.count()).select_from(GeneFeature))
        assert count == 10


# ---------------------------------------------------------------------------
# Alignment job seed tests
# ---------------------------------------------------------------------------

class TestSeedJobs:
    def test_creates_three_jobs(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        count = db_session.scalar(select(func.count()).select_from(Job))
        assert count == 3

    def test_job_types(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        types = {r for (r,) in db_session.execute(select(Job.job_type)).all()}
        assert types == {"global", "local", "lcs"}

    def test_all_jobs_completed(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        statuses = {r for (r,) in db_session.execute(select(Job.status)).all()}
        assert statuses == {"completed"}

    def test_job_inputs_have_storage_path(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        inputs = db_session.execute(select(JobInput)).scalars().all()
        assert all(i.storage_path is not None for i in inputs)

    def test_fasta_input_files_written_to_disk(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        inputs = db_session.execute(select(JobInput)).scalars().all()
        for inp in inputs:
            file_path = tmp_path / inp.storage_path
            assert file_path.exists(), f"FASTA file missing: {inp.storage_path}"
            assert file_path.stat().st_size > 0

    def test_result_txt_files_written_to_disk(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        outputs = db_session.execute(
            select(JobOutput).where(JobOutput.filename == "result.txt")
        ).scalars().all()
        assert len(outputs) == 3
        for out in outputs:
            file_path = tmp_path / out.storage_path
            assert file_path.exists(), f"result.txt missing: {out.storage_path}"
            content = file_path.read_text()
            assert "Score" in content

    def test_result_csv_files_written_to_disk(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        outputs = db_session.execute(
            select(JobOutput).where(JobOutput.filename == "result.csv")
        ).scalars().all()
        assert len(outputs) == 3
        for out in outputs:
            file_path = tmp_path / out.storage_path
            assert file_path.exists(), f"result.csv missing: {out.storage_path}"
            content = file_path.read_text()
            assert "job_id" in content  # CSV header row

    def test_each_job_has_multiple_outputs(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        jobs = db_session.execute(select(Job)).scalars().all()
        for job in jobs:
            outputs = db_session.execute(
                select(JobOutput).where(JobOutput.job_id == job.id)
            ).scalars().all()
            # Expect at least: sequence_a.fasta, sequence_b.fasta, result.txt, result.csv
            assert len(outputs) >= 4, f"Job {job.id} has too few outputs: {len(outputs)}"

    def test_output_size_bytes_populated(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        outputs = db_session.execute(select(JobOutput)).scalars().all()
        assert all(o.size_bytes is not None and o.size_bytes > 0 for o in outputs)

    def test_jobs_have_logs(self, db_session, tmp_path):
        from app.models.jobs import JobLog
        seed_jobs(db_session, storage_root=tmp_path)
        count = db_session.scalar(select(func.count()).select_from(JobLog))
        assert count == 15  # 5 log entries × 3 jobs

    def test_idempotent(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        seed_jobs(db_session, storage_root=tmp_path)
        count = db_session.scalar(select(func.count()).select_from(Job))
        assert count == 3

    def test_fasta_input_content_starts_with_header(self, db_session, tmp_path):
        seed_jobs(db_session, storage_root=tmp_path)
        inputs = db_session.execute(select(JobInput)).scalars().all()
        for inp in inputs:
            file_path = tmp_path / inp.storage_path
            first_line = file_path.read_text(encoding="utf-8").splitlines()[0]
            assert first_line.startswith(">"), (
                f"FASTA file {inp.storage_path!r} does not start with '>'"
            )

    def test_global_job_has_params(self, db_session, tmp_path):
        from app.models.jobs import JobParam
        seed_jobs(db_session, storage_root=tmp_path)
        global_job = db_session.scalar(select(Job).where(Job.job_type == "global"))
        assert global_job is not None
        params = db_session.execute(
            select(JobParam).where(JobParam.job_id == global_job.id)
        ).scalars().all()
        param_keys = {p.key for p in params}
        assert {"gap_open", "gap_extend", "matrix"} == param_keys

    def test_lcs_job_has_no_params(self, db_session, tmp_path):
        from app.models.jobs import JobParam
        seed_jobs(db_session, storage_root=tmp_path)
        lcs_job = db_session.scalar(select(Job).where(Job.job_type == "lcs"))
        assert lcs_job is not None
        params = db_session.execute(
            select(JobParam).where(JobParam.job_id == lcs_job.id)
        ).scalars().all()
        assert len(params) == 0


# ---------------------------------------------------------------------------
# Full-run integration test
# ---------------------------------------------------------------------------

class TestSeedIntegration:
    def test_full_seed_populates_all_modalities(self, db_session, tmp_path):
        seed_ptm(db_session)
        seed_rnaseq(db_session)
        seed_jobs(db_session, storage_root=tmp_path)

        assert db_session.scalar(select(func.count()).select_from(Protein)) == 3
        assert db_session.scalar(select(func.count()).select_from(GeneFeature)) == 10
        assert db_session.scalar(select(func.count()).select_from(Job)) == 3

        # All output files reachable from storage root
        outputs = db_session.execute(select(JobOutput)).scalars().all()
        for out in outputs:
            assert (tmp_path / out.storage_path).exists()
