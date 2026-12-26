"""Create repositories

Revision ID: 3f1c8a5d2b70
Revises:
Create Date: 2026-12-25 23:30:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "3f1c8a5d2b70"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "repositories",
        sa.Column("id", sa.String(40), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("provider", sa.String(20), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("identity", sa.String(500), nullable=False),
        sa.Column("default_branch", sa.String(200), nullable=True),
        sa.Column("access_method", sa.String(20), nullable=False),
        sa.Column("credential_name", sa.String(100), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repositories")),
        sa.UniqueConstraint("identity", name=op.f("uq_repositories_identity")),
        sa.CheckConstraint(
            "provider IN ('github', 'other')", name=op.f("ck_repositories_provider")
        ),
        sa.CheckConstraint(
            "access_method IN ('anonymous', 'token', 'ssh_agent')",
            name=op.f("ck_repositories_access_method"),
        ),
        sa.CheckConstraint(
            "(access_method = 'token') = (credential_name IS NOT NULL)",
            name=op.f("ck_repositories_credential_name"),
        ),
    )


def downgrade() -> None:
    op.drop_table("repositories")
