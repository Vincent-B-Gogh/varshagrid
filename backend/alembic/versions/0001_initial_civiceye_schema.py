"""Initial CivicEye database schema.

Revision ID: 0001
Revises:
Create Date: 2026-12-04 00:20:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create complaints and complaint_status_history tables with all baseline indexes."""
    op.create_table(
        "complaints",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("reference_code", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("jurisdiction", sa.String(length=16), nullable=False),
        sa.Column("ward_name", sa.String(length=120), nullable=True),
        sa.Column("assigned_to", sa.String(length=120), nullable=True),
        sa.Column("attachment_ref", sa.String(length=255), nullable=True),
        sa.Column("attachment_mime", sa.String(length=64), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaints")),
    )
    op.create_index(
        op.f("ix_complaints_reference_code"),
        "complaints",
        ["reference_code"],
        unique=True,
    )
    op.create_index(op.f("ix_complaints_category"), "complaints", ["category"], unique=False)
    op.create_index(op.f("ix_complaints_severity"), "complaints", ["severity"], unique=False)
    op.create_index(op.f("ix_complaints_status"), "complaints", ["status"], unique=False)
    op.create_index(
        op.f("ix_complaints_jurisdiction"),
        "complaints",
        ["jurisdiction"],
        unique=False,
    )
    op.create_index(
        "ix_complaints_coords",
        "complaints",
        ["latitude", "longitude"],
        unique=False,
    )

    op.create_table(
        "complaint_status_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(length=24), nullable=True),
        sa.Column("to_status", sa.String(length=24), nullable=False),
        sa.Column("assigned_to", sa.String(length=120), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_status_history_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_status_history")),
    )
    op.create_index(
        op.f("ix_complaint_status_history_complaint_id"),
        "complaint_status_history",
        ["complaint_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop complaint_status_history and complaints in reverse dependency order."""
    op.drop_index(
        op.f("ix_complaint_status_history_complaint_id"),
        table_name="complaint_status_history",
    )
    op.drop_table("complaint_status_history")

    op.drop_index("ix_complaints_coords", table_name="complaints")
    op.drop_index(op.f("ix_complaints_jurisdiction"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_status"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_severity"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_category"), table_name="complaints")
    op.drop_index(op.f("ix_complaints_reference_code"), table_name="complaints")
    op.drop_table("complaints")
