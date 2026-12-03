"""add material and stock

Revision ID: b8d2f4a6c913
Revises: a7c4e91b2d58
Create Date: 2026-12-02 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b8d2f4a6c913'
down_revision: Union[str, Sequence[str], None] = 'a7c4e91b2d58'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def timestamps() -> list[sa.Column]:
    return [
        sa.Column(
            'created_at',
            sa.DateTime(),
            server_default=sa.text('now()'),
            nullable=False,
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(),
            server_default=sa.text('now()'),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    op.create_table(
        'material',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('code', sa.String(length=20), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column(
            'unit',
            sa.Enum('un', 'pc', 'rl', 'mt', name='unit'),
            nullable=False,
        ),
        sa.Column(
            'category',
            sa.Enum(
                'cables',
                'fusion',
                'data_center',
                'anchoring',
                name='category',
            ),
            nullable=True,
        ),
        sa.Column('minimum_quantity', sa.Integer(), nullable=False),
        sa.Column('value', sa.Numeric(precision=12, scale=4), nullable=False),
        *timestamps(),
        sa.CheckConstraint(
            'minimum_quantity >= 0', name='ck_material_minimum_positive'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code'),
    )
    op.create_table(
        'stock',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('material_id', sa.Uuid(), nullable=False),
        sa.Column(
            'group',
            sa.Enum(
                'RD01/RD-B2B-CD-CARRIERDVL',
                'RD01/RD-B2B-CARRIERLAVRAS',
                'RD01/RD-B2BCARRIERTAUBATÉ',
                'RD01/RD-B2B-CARRIER-UNAÍ',
                'RD01/RD-B2B-CARRIER-MOC',
                name='stock_group',
            ),
            nullable=False,
        ),
        sa.Column('quantity', sa.Integer(), nullable=False),
        *timestamps(),
        sa.CheckConstraint('quantity >= 0', name='ck_stock_quantity_positive'),
        sa.ForeignKeyConstraint(
            ['material_id'], ['material.id'], ondelete='CASCADE'
        ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'material_id', 'group', name='uq_stock_material_group'
        ),
    )
    op.create_index(
        op.f('ix_stock_material_id'), 'stock', ['material_id'], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f('ix_stock_material_id'), table_name='stock')
    op.drop_table('stock')
    op.drop_table('material')
    # drop_table leaves the Postgres enum types behind
    op.execute('DROP TYPE stock_group')
    op.execute('DROP TYPE category')
    op.execute('DROP TYPE unit')
