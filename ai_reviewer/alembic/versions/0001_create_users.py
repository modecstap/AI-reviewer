"""create users table

Revision ID: 0001_users
Revises:
Create Date: 2025-12-16

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_users"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the users table."""
    op.create_table(
        "users",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("email_key", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("name_key", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("confirmed", sa.Boolean(), nullable=False),
        sa.Column("credential_version", sa.Integer(), nullable=False),
        sa.Column("confirmation_token_hash", sa.Text(), nullable=True),
        sa.Column(
            "confirmation_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.Column("reset_token_hash", sa.Text(), nullable=True),
        sa.Column(
            "reset_token_expires_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email_key", name="users_email_key_uq"),
        sa.UniqueConstraint("name_key", name="users_name_key_uq"),
    )
    op.create_index(
        "users_confirmation_token_hash_idx",
        "users",
        ["confirmation_token_hash"],
    )
    op.create_index(
        "users_reset_token_hash_idx",
        "users",
        ["reset_token_hash"],
    )


def downgrade() -> None:
    """Drop the users table."""
    op.drop_index("users_reset_token_hash_idx", table_name="users")
    op.drop_index("users_confirmation_token_hash_idx", table_name="users")
    op.drop_table("users")