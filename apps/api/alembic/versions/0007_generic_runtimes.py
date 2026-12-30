"""generic runtimes: any language label, and the executable install mode

Revision ID: 0007_generic_runtimes
Revises: 0006_job_dependencies
Create Date: 2026-12-30

runtime_type becomes a free label (rust, go, java, r, julia, ...), checked by
the API rather than the database; install_mode gains "executable" (#61).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007_generic_runtimes"
down_revision: str | None = "0006_job_dependencies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MODES_OLD = "install_mode IN ('submodule', 'pypi', 'binary', 'env-script')"
_MODES_NEW = "install_mode IN ('submodule', 'pypi', 'binary', 'env-script', 'executable')"


def upgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.drop_constraint("ck_tools_runtime_type", type_="check")
        batch.drop_constraint("ck_tools_install_mode", type_="check")
        batch.create_check_constraint("ck_tools_install_mode", _MODES_NEW)


def downgrade() -> None:
    # Fails while tools use other languages or the executable mode.
    with op.batch_alter_table("tools") as batch:
        batch.drop_constraint("ck_tools_install_mode", type_="check")
        batch.create_check_constraint("ck_tools_install_mode", _MODES_OLD)
        batch.create_check_constraint("ck_tools_runtime_type", "runtime_type IN ('python', 'cpp')")
