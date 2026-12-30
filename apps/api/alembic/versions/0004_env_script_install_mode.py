"""install mode env-script

Revision ID: 0004_env_script_install_mode
Revises: 0003_scheduler_job_id
Create Date: 2026-12-30

Tools may run a script inside a pixi or uv project's environment (#31).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0004_env_script_install_mode"
down_revision: str | None = "0003_scheduler_job_id"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAME = "ck_tools_install_mode"
_OLD = "install_mode IN ('submodule', 'pypi', 'binary')"
_NEW = "install_mode IN ('submodule', 'pypi', 'binary', 'env-script')"


def upgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.drop_constraint(_NAME, type_="check")
        batch.create_check_constraint(_NAME, _NEW)


def downgrade() -> None:
    # Fails while env-script tools exist: change or delete them first.
    with op.batch_alter_table("tools") as batch:
        batch.drop_constraint(_NAME, type_="check")
        batch.create_check_constraint(_NAME, _OLD)
