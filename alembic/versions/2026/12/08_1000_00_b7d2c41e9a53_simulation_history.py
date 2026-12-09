"""simulation history

Revision ID: b7d2c41e9a53
Revises: e53c67dc9f1d
Create Date: 2026-12-08 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d2c41e9a53'
down_revision: Union[str, Sequence[str], None] = 'e53c67dc9f1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """One row per finished simulation attempt, so the outcome of a re-run simulation is not overwritten."""
    op.create_table(
        "simulation_history",
        sa.Column("id", sa.Integer(), nullable = False),
        sa.Column("simulation_uid", sa.UUID(), nullable = False),
        sa.Column("mode", sa.String(length = 20), nullable = False),
        sa.Column("old_status", sa.String(length = 50), nullable = False),
        sa.Column("process_status", sa.String(length = 50), nullable = False),
        sa.Column("comment", sa.Text(), nullable = True),
        sa.Column("system_version", sa.String(length = 255), nullable = False),
        sa.Column("started_at", sa.DateTime(timezone = True), nullable = True),
        sa.Column("finished_at", sa.DateTime(timezone = True), server_default = sa.text("now()"), nullable = False),
        sa.ForeignKeyConstraint(["simulation_uid"], ["simulations.uid"], ondelete = "CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_simulation_history_simulation_uid"), "simulation_history", ["simulation_uid"], unique = False)


def downgrade() -> None:
    op.drop_index(op.f("ix_simulation_history_simulation_uid"), table_name = "simulation_history")
    op.drop_table("simulation_history")
