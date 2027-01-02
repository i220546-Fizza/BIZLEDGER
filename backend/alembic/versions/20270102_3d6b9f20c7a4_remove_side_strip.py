"""remove side strip

Revision ID: 3d6b9f20c7a4
Revises: 8c1f4e7a2b90
Create Date: 2027-01-02 16:15:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3d6b9f20c7a4"
down_revision: str | None = "8c1f4e7a2b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_column("company_settings", "show_side_strip")


def downgrade() -> None:
    column = sa.Column("show_side_strip", sa.Boolean(), server_default=sa.true(), nullable=False)
    op.add_column("company_settings", column)
    op.alter_column("company_settings", "show_side_strip", server_default=None)
