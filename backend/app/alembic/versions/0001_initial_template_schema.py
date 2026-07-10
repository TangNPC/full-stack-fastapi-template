"""initial_template_schema

Revision ID: 0001_initial_template_schema
Revises:
Create Date: 2026-07-10 00:00:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0001_initial_template_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_role",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("permissions", sa.JSON(), nullable=True),
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("app_role_pkey")),
        sa.UniqueConstraint("name", name=op.f("app_role_name_key")),
    )
    op.create_table(
        "app_system_setting",
        sa.Column("key", sa.String(length=100), nullable=False),
        sa.Column("value", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("app_system_setting_pkey")),
    )
    op.create_table(
        "app_user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("hashed_password", sa.String(length=128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), nullable=False),
        sa.Column("is_staff", sa.Boolean(), nullable=False),
        sa.Column("first_name", sa.String(length=150), nullable=False),
        sa.Column("last_name", sa.String(length=150), nullable=False),
        sa.Column("date_joined", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("app_user_pkey")),
    )
    op.create_index(
        op.f("ix_app_user_username"),
        "app_user",
        ["username"],
        unique=True,
    )
    op.create_table(
        "app_login_record",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("username", sa.String(length=150), nullable=False),
        sa.Column("ip_address", sa.String(length=64), nullable=False),
        sa.Column("user_agent", sa.Text(), nullable=False),
        sa.Column("logged_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("app_login_record_user_id_fkey"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("app_login_record_pkey")),
    )
    op.create_index(
        op.f("ix_app_login_record_logged_in_at"),
        "app_login_record",
        ["logged_in_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_app_login_record_user_id"),
        "app_login_record",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_app_login_record_username"),
        "app_login_record",
        ["username"],
        unique=False,
    )
    op.create_table(
        "app_user_profile",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["app_role.id"],
            name=op.f("app_user_profile_role_id_fkey"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["app_user.id"],
            name=op.f("app_user_profile_user_id_fkey"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("app_user_profile_pkey")),
        sa.UniqueConstraint("user_id", name=op.f("app_user_profile_user_id_key")),
    )


def downgrade() -> None:
    op.drop_table("app_user_profile")
    op.drop_index(op.f("ix_app_login_record_username"), table_name="app_login_record")
    op.drop_index(op.f("ix_app_login_record_user_id"), table_name="app_login_record")
    op.drop_index(op.f("ix_app_login_record_logged_in_at"), table_name="app_login_record")
    op.drop_table("app_login_record")
    op.drop_index(op.f("ix_app_user_username"), table_name="app_user")
    op.drop_table("app_user")
    op.drop_table("app_system_setting")
    op.drop_table("app_role")
