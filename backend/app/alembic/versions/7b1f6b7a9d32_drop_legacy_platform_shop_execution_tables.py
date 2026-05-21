"""drop legacy platform/shop/execution tables

Revision ID: 7b1f6b7a9d32
Revises: ec4a8d9a4b2f
Create Date: 2026-05-21 17:30:00.000000

"""

import sqlalchemy as sa
from alembic import op


revision = "7b1f6b7a9d32"
down_revision = "ec4a8d9a4b2f"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("xbot_task_template") as batch_op:
        batch_op.drop_column("platform_id")

    op.drop_table("xbot_notification")
    op.drop_table("xbot_execution_log")
    op.drop_table("xbot_execution")
    op.drop_table("xbot_app_shop")
    op.drop_table("xbot_shop")
    op.drop_table("xbot_platform")


def downgrade():
    op.create_table(
        "xbot_platform",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("api_base_url", sa.String(length=200), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["xbot_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "xbot_shop",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("shop_id", sa.String(length=100), nullable=False),
        sa.Column("shop_url", sa.String(length=200), nullable=True),
        sa.Column("config", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_sync_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("platform_id", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["xbot_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["platform_id"], ["xbot_platform.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("platform_id", "shop_id"),
    )

    op.create_table(
        "xbot_app_shop",
        sa.Column("app_id", sa.Integer(), nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["app_id"], ["xbot_app.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shop_id"], ["xbot_shop.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("app_id", "shop_id"),
    )

    op.create_table(
        "xbot_execution",
        sa.Column("execution_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("start_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration", sa.Integer(), nullable=True),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("last_retry_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("result_message", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("error_traceback", sa.Text(), nullable=True),
        sa.Column("extra_data", sa.JSON(), nullable=True),
        sa.Column("executor_ip", sa.String(length=50), nullable=True),
        sa.Column("executor_hostname", sa.String(length=255), nullable=True),
        sa.Column("executed_by_id", sa.Integer(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("app_id", sa.Integer(), nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["app_id"], ["xbot_app.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["executed_by_id"], ["xbot_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["shop_id"], ["xbot_shop.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "xbot_execution_log",
        sa.Column("level", sa.String(length=20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("extra_info", sa.JSON(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("execution_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["execution_id"], ["xbot_execution.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("xbot_task_template") as batch_op:
        batch_op.add_column(sa.Column("platform_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_xbot_task_template_platform_id_xbot_platform",
            "xbot_platform",
            ["platform_id"],
            ["id"],
            ondelete="CASCADE",
        )

    op.create_table(
        "xbot_notification",
        sa.Column("notification_type", sa.String(length=20), nullable=False),
        sa.Column("recipient", sa.String(length=500), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("execution_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["execution_id"], ["xbot_execution.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
