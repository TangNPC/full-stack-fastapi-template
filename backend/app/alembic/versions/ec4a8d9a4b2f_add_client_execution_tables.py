"""add_client_execution_tables

Revision ID: ec4a8d9a4b2f
Revises: 59968f5bb768
Create Date: 2026-05-21 16:20:00.000000

"""
from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


# revision identifiers, used by Alembic.
revision = "ec4a8d9a4b2f"
down_revision = "59968f5bb768"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "xbot_client_execution",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("client_id", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("client_name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("app_id", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("app_name", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column("params", sa.JSON(), nullable=True),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration", sa.Integer(), nullable=True),
        sa.Column("result_message", sa.Text(), nullable=True),
        sa.Column("extra_info", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_xbot_client_execution_client_id"),
        "xbot_client_execution",
        ["client_id"],
        unique=False,
    )

    op.create_table(
        "xbot_client_execution_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("execution_id", sa.Integer(), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["execution_id"],
            ["xbot_client_execution.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade():
    op.drop_table("xbot_client_execution_log")
    op.drop_index(
        op.f("ix_xbot_client_execution_client_id"),
        table_name="xbot_client_execution",
    )
    op.drop_table("xbot_client_execution")
