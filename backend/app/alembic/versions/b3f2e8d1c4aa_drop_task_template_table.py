"""drop task template table

Revision ID: b3f2e8d1c4aa
Revises: 7b1f6b7a9d32
Create Date: 2026-05-21 18:05:00.000000

"""

import sqlalchemy as sa
from alembic import op


revision = "b3f2e8d1c4aa"
down_revision = "7b1f6b7a9d32"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("xbot_app") as batch_op:
        batch_op.drop_column("template_id")

    op.drop_table("xbot_task_template")


def downgrade():
    op.create_table(
        "xbot_task_template",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("task_type", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_config", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["xbot_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("xbot_app") as batch_op:
        batch_op.add_column(sa.Column("template_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_xbot_app_template_id_xbot_task_template",
            "xbot_task_template",
            ["template_id"],
            ["id"],
            ondelete="SET NULL",
        )
