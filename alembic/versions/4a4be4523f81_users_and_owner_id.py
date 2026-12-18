"""users and owner_id

Revision ID: 4a4be4523f81
Revises: c0ea70956c17
Create Date: 2026-11-30 21:51:39.076554

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4a4be4523f81'
down_revision: Union[str, None] = 'c0ea70956c17'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('username', sa.String(length=64), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=16), server_default='user', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("role IN ('user','admin')", name='ck_users_role'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_users_username'), 'users', ['username'], unique=True)

    op.add_column('restaurants', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_restaurants_owner_id'), 'restaurants', ['owner_id'], unique=False)
    op.create_foreign_key(
        'fk_restaurants_owner_id_users',
        'restaurants', 'users', ['owner_id'], ['id'], ondelete='CASCADE',
    )

    op.add_column('reviews', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_reviews_owner_id'), 'reviews', ['owner_id'], unique=False)
    op.create_foreign_key(
        'fk_reviews_owner_id_users',
        'reviews', 'users', ['owner_id'], ['id'], ondelete='CASCADE',
    )

    op.execute(
        """
        INSERT INTO users (username, password_hash, role)
        VALUES ('legacy', '$2b$12$Ls7FcEeD0zU5PqM7Yw/JFuQbAgGhXHUq/p7Qzka2UMmzvOV0p25bS', 'user')
        ON CONFLICT (username) DO NOTHING
        """
    )
    op.execute(
        "UPDATE restaurants SET owner_id = (SELECT id FROM users WHERE username='legacy') WHERE owner_id IS NULL"
    )
    op.execute(
        "UPDATE reviews SET owner_id = (SELECT id FROM users WHERE username='legacy') WHERE owner_id IS NULL"
    )

    op.alter_column('restaurants', 'owner_id', nullable=False)
    op.alter_column('reviews', 'owner_id', nullable=False)


def downgrade() -> None:
    op.drop_constraint('fk_reviews_owner_id_users', 'reviews', type_='foreignkey')
    op.drop_index(op.f('ix_reviews_owner_id'), table_name='reviews')
    op.drop_column('reviews', 'owner_id')

    op.drop_constraint('fk_restaurants_owner_id_users', 'restaurants', type_='foreignkey')
    op.drop_index(op.f('ix_restaurants_owner_id'), table_name='restaurants')
    op.drop_column('restaurants', 'owner_id')

    op.drop_index(op.f('ix_users_username'), table_name='users')
    op.drop_table('users')