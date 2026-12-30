"""install_mode is checked by the API, not the database; adds cargo

Revision ID: 0009_install_mode_unchecked
Revises: 0008_tool_interpreter
Create Date: 2026-12-30

The API's InstallMode enum checks install modes, as it checks runtime labels
(0007), so a new mode such as cargo (#63) needs no migration.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0009_install_mode_unchecked"
down_revision: str | None = "0008_tool_interpreter"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_MODES = "install_mode IN ('submodule', 'pypi', 'binary', 'env-script', 'executable')"


def upgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.drop_constraint("ck_tools_install_mode", type_="check")


def downgrade() -> None:
    # Fails while tools use the modes added after 0007.
    with op.batch_alter_table("tools") as batch:
        batch.create_check_constraint("ck_tools_install_mode", _MODES)
