"""users unique among active accounts

Revision ID: e53c67dc9f1d
Revises: a0f3bef55b30
Create Date: 2026-12-05 08:12:56.220235

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e53c67dc9f1d'
down_revision: Union[str, Sequence[str], None] = 'a0f3bef55b30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Username / email unique among active accounts only (case-insensitive), so a deleted account's can be reused."""
    op.drop_constraint("users_username_key", "users", type_ = "unique")
    op.drop_constraint("users_email_key", "users", type_ = "unique")
    op.create_index(
        "uq_users_username_active", "users", [sa.text("lower(username)")], unique = True, postgresql_where = sa.text("deleted_at IS NULL"),
    )
    op.create_index(
        "uq_users_email_active", "users", [sa.text("lower(email)")], unique = True, postgresql_where = sa.text("deleted_at IS NULL"),
    )


def downgrade() -> None:
    """Fails while a deleted and an active account share a username or email: rename or remove one of them first."""
    op.drop_index("uq_users_email_active", table_name = "users")
    op.drop_index("uq_users_username_active", table_name = "users")
    op.create_unique_constraint("users_email_key", "users", ["email"])
    op.create_unique_constraint("users_username_key", "users", ["username"])
