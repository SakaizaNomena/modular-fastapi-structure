"""add auth fields and per-user ownership

Revision ID: abd3b85d2b65
Revises: 6a9febdf0261
Create Date: 2026-12-15 06:59:55.434527

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'abd3b85d2b65'
down_revision: Union[str, Sequence[str], None] = '6a9febdf0261'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("PRAGMA foreign_keys=OFF")

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('hashed_password', sa.String(length=255), nullable=True)
        )

    with op.batch_alter_table('stocks', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=True))

    op.execute(
        "UPDATE stocks SET user_id = "
        "(SELECT id FROM users ORDER BY id LIMIT 1) WHERE user_id IS NULL"
    )

    with op.batch_alter_table('stocks', schema=None) as batch_op:
        batch_op.alter_column(
            'user_id', existing_type=sa.Integer(), nullable=False
        )
        batch_op.create_foreign_key(
            'fk_stocks_user_id_users', 'users', ['user_id'], ['id']
        )

    with op.batch_alter_table('categories', schema=None) as batch_op:
        batch_op.add_column(sa.Column('user_id', sa.Integer(), nullable=True))

    op.execute(
        "UPDATE categories SET user_id = "
        "(SELECT id FROM users ORDER BY id LIMIT 1) WHERE user_id IS NULL"
    )

    op.create_table(
        'categories_new',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('nom', sa.String(length=100), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('(CURRENT_TIMESTAMP)'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('(CURRENT_TIMESTAMP)'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(
            ['user_id'], ['users.id'], name='fk_categories_user_id_users'
        ),
        sa.UniqueConstraint(
            'user_id', 'nom', name='uq_categories_user_id_nom'
        ),
    )

    op.execute(
        "INSERT INTO categories_new (id, user_id, nom, created_at, updated_at) "
        "SELECT id, user_id, nom, created_at, updated_at FROM categories"
    )

    op.drop_table('categories')
    op.rename_table('categories_new', 'categories')
    op.create_index('ix_categories_id', 'categories', ['id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("PRAGMA foreign_keys=OFF")

    op.create_table(
        'categories_old',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nom', sa.String(length=100), nullable=False),
        sa.Column(
            'created_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('(CURRENT_TIMESTAMP)'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(timezone=True),
            server_default=sa.text('(CURRENT_TIMESTAMP)'),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('nom'),
    )

    op.execute(
        "INSERT INTO categories_old (id, nom, created_at, updated_at) "
        "SELECT id, nom, created_at, updated_at FROM categories"
    )

    op.drop_table('categories')
    op.rename_table('categories_old', 'categories')
    op.create_index('ix_categories_id', 'categories', ['id'], unique=False)

    with op.batch_alter_table('stocks', schema=None) as batch_op:
        batch_op.drop_constraint('fk_stocks_user_id_users', type_='foreignkey')
        batch_op.drop_column('user_id')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('hashed_password')
