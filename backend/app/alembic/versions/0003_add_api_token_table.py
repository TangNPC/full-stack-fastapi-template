"""add_api_token_table

Revision ID: 0003_add_api_token_table
Revises: 0002_add_feature_table
Create Date: 2026-07-10 21:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0003_add_api_token_table"
down_revision: Union[str, Sequence[str], None] = "0002_add_feature_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_api_token",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("token_prefix", sa.String(length=24), nullable=False),
        sa.Column("hashed_token", sa.String(length=128), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("app_api_token_user_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("app_api_token_pkey")),
    )
    op.create_index(
        op.f("ix_app_api_token_user_id"),
        "app_api_token",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_app_api_token_token_prefix"),
        "app_api_token",
        ["token_prefix"],
        unique=False,
    )
    op.create_index(
        op.f("ix_app_api_token_hashed_token"),
        "app_api_token",
        ["hashed_token"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_app_api_token_hashed_token"), table_name="app_api_token")
    op.drop_index(op.f("ix_app_api_token_token_prefix"), table_name="app_api_token")
    op.drop_index(op.f("ix_app_api_token_user_id"), table_name="app_api_token")
    op.drop_table("app_api_token")
