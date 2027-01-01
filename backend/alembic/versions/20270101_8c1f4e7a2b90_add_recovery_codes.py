"""add recovery codes

Revision ID: 8c1f4e7a2b90
Revises: c54a7ddffd66
Create Date: 2027-01-01 08:35:00.000000+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8c1f4e7a2b90"
down_revision: str | None = "c54a7ddffd66"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("recovery_code_hash", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "recovery_code_hash")
