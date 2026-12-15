"""seed admin role

Revision ID: c713800799a8
Revises: cdae3cf79c23
Create Date: 2026-12-15 07:15:58.786010

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c713800799a8'
down_revision: Union[str, Sequence[str], None] = 'cdae3cf79c23'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "INSERT INTO roles (nom, created_at, updated_at) "
        "SELECT 'admin', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
        "WHERE NOT EXISTS (SELECT 1 FROM roles WHERE nom = 'admin')"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "DELETE FROM roles WHERE nom = 'admin' "
        "AND id NOT IN (SELECT role_id FROM users)"
    )
