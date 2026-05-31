"""add system settings table

Revision ID: 2d9b8b4a71a1
Revises: 5f6f9a2c1d77
Create Date: 2026-05-31 19:20:00.000000

"""

from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes


revision = "2d9b8b4a71a1"
down_revision = "5f6f9a2c1d77"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "xbot_system_setting",
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("value", sqlmodel.sql.sqltypes.AutoString(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade():
    op.drop_table("xbot_system_setting")
