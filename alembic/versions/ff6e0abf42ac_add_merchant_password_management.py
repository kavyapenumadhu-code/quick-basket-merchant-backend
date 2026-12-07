
"""add merchant password management

Revision ID: ff6e0abf42ac
Revises:
Create Date: 2026-12-07 10:54:40.484725
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = "ff6e0abf42ac"

# Keep None only if this is your first Alembic migration.
down_revision: Union[str, Sequence[str], None] = None

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:

    # --------------------------------------------------
    # MERCHANT PASSWORD RESET TABLE
    # --------------------------------------------------

    op.create_table(
        "merchant_password_resets",

        sa.Column(
            "id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "merchant_id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "otp_hash",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "used_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        "ix_merchant_password_resets_merchant_id",
        "merchant_password_resets",
        ["merchant_id"],
        unique=False,
    )

    # --------------------------------------------------
    # MERCHANT REFRESH SESSION TABLE
    # --------------------------------------------------

    op.create_table(
        "merchant_refresh_sessions",

        sa.Column(
            "id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "merchant_id",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "jti",
            sa.String(length=36),
            nullable=False,
        ),

        sa.Column(
            "token_hash",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),

        sa.Column(
            "revoked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.ForeignKeyConstraint(
            ["merchant_id"],
            ["merchants.id"],
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.UniqueConstraint("jti"),
    )

    op.create_index(
        "idx_merchant_refresh_active",
        "merchant_refresh_sessions",
        ["merchant_id", "revoked_at"],
        unique=False,
    )

    op.create_index(
        "ix_merchant_refresh_sessions_merchant_id",
        "merchant_refresh_sessions",
        ["merchant_id"],
        unique=False,
    )


def downgrade() -> None:

    op.drop_index(
        "ix_merchant_refresh_sessions_merchant_id",
        table_name="merchant_refresh_sessions",
    )

    op.drop_index(
        "idx_merchant_refresh_active",
        table_name="merchant_refresh_sessions",
    )

    op.drop_table("merchant_refresh_sessions")

    op.drop_index(
        "ix_merchant_password_resets_merchant_id",
        table_name="merchant_password_resets",
    )

    op.drop_table("merchant_password_resets")
