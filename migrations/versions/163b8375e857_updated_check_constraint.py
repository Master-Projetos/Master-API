"""empty message

Revision ID: 163b8375e857
Revises: 59571342eda2
Create Date: 2026-11-30 09:10:38.015403

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '163b8375e857'
down_revision: Union[str, Sequence[str], None] = '59571342eda2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        'ck_licensed_poles_are_positive', 'poles', type_='check'
    )
    op.create_check_constraint(
        'ck_licensed_poles_are_positive', 'poles', 'licensed_poles >= 0'
    )


def downgrade() -> None:
    op.drop_constraint(
        'ck_licensed_poles_are_positive', 'poles', type_='check'
    )
    op.create_check_constraint(
        'ck_licensed_poles_are_positive', 'poles', 'licensed_poles > 0'
    )
