"""add login record table

Revision ID: 5f6f9a2c1d77
Revises: b3f2e8d1c4aa
Create Date: 2026-05-24 14:50:00.000000

"""

import sqlalchemy as sa
from alembic import op
import sqlmodel.sql.sqltypes


revision = "5f6f9a2c1d77"
down_revision = "b3f2e8d1c4aa"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "xbot_login_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("username", sqlmodel.sql.sqltypes.AutoString(length=150), nullable=False),
        sa.Column("ip_address", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("user_agent", sa.Text(), nullable=False),
        sa.Column("logged_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["xbot_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_xbot_login_record_logged_in_at"),
        "xbot_login_record",
        ["logged_in_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_xbot_login_record_user_id"),
        "xbot_login_record",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_xbot_login_record_username"),
        "xbot_login_record",
        ["username"],
        unique=False,
    )


def downgrade():
    op.drop_index(op.f("ix_xbot_login_record_username"), table_name="xbot_login_record")
    op.drop_index(op.f("ix_xbot_login_record_user_id"), table_name="xbot_login_record")
    op.drop_index(op.f("ix_xbot_login_record_logged_in_at"), table_name="xbot_login_record")
    op.drop_table("xbot_login_record")
