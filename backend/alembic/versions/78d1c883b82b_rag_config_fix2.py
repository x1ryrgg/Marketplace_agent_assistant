"""rag config fix2

Revision ID: 78d1c883b82b
Revises: 9d4ed515d57e
Create Date: 2026-12-30 16:57:43.898412

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '78d1c883b82b'
down_revision: Union[str, Sequence[str], None] = '9d4ed515d57e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "rag_collections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("collection_name", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_name"),
    )

    op.create_index(
        "uq_rag_collections_single_active",
        "rag_collections",
        ["active"],
        unique=True,
        postgresql_where=sa.text("active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_rag_collections_single_active",
        table_name="rag_collections",
    )
    op.drop_table("rag_collections")

    op.create_table(
        "rag_config",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("collection_name", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("collection_name"),
    )

    op.create_index(
        "uq_rag_config_single_active",
        "rag_config",
        ["active"],
        unique=True,
        postgresql_where=sa.text("active IS TRUE"),
    )
