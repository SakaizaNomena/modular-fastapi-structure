"""add images user_id

Revision ID: e5a7b9c1d3f2
Revises: d4f6a8b0c2e1
Create Date: 2026-12-15 08:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5a7b9c1d3f2'
down_revision: Union[str, Sequence[str], None] = 'd4f6a8b0c2e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    with op.batch_alter_table('images', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=True))

    op.execute(
        "UPDATE images SET user_id = (SELECT MIN(id) FROM users) "
        "WHERE user_id IS NULL"
    )

    with op.batch_alter_table('images', schema=None) as batch_op:
        batch_op.alter_column(
            'user_id', existing_type=sa.Integer(), nullable=False
        )
        batch_op.create_foreign_key(
            'fk_images_user_id_users',
            'users',
            ['user_id'],
            ['id'],
            ondelete='CASCADE',
        )


def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('images', schema=None) as batch_op:
        batch_op.drop_constraint('fk_images_user_id_users', type_='foreignkey')
        batch_op.drop_column('user_id')
