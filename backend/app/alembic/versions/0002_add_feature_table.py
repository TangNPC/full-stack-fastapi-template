"""add_feature_table

Revision ID: 0002_add_feature_table
Revises: 0001_initial_template_schema
Create Date: 2026-07-10 12:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_add_feature_table"
down_revision: Union[str, Sequence[str], None] = "0001_initial_template_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_feature",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("path", sa.String(length=255), nullable=True),
        sa.Column("icon", sa.String(length=50), nullable=True),
        sa.Column("parent_key", sa.String(length=100), nullable=True),
        sa.Column("permission_key", sa.String(length=100), nullable=True),
        sa.Column("nav_location", sa.String(length=20), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("visible", sa.Boolean(), nullable=False),
        sa.Column("is_group", sa.Boolean(), nullable=False),
        sa.Column("show_in_role_editor", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_key"],
            ["app_feature.key"],
            name=op.f("app_feature_parent_key_fkey"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("app_feature_pkey")),
    )


def downgrade() -> None:
    op.drop_table("app_feature")
