"""cascade projects on poles delete

Revision ID: a7c4e91b2d58
Revises: 163b8375e857
Create Date: 2026-11-30 09:40:00.000000

"""

from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'a7c4e91b2d58'
down_revision: Union[str, Sequence[str], None] = '163b8375e857'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

FK_NAME = 'licensed_poles_projects_poles_id_fkey'


def upgrade() -> None:
    op.drop_constraint(FK_NAME, 'licensed_poles_projects', type_='foreignkey')
    op.create_foreign_key(
        FK_NAME,
        'licensed_poles_projects',
        'poles',
        ['poles_id'],
        ['id'],
        ondelete='CASCADE',
    )


def downgrade() -> None:
    op.drop_constraint(FK_NAME, 'licensed_poles_projects', type_='foreignkey')
    op.create_foreign_key(
        FK_NAME, 'licensed_poles_projects', 'poles', ['poles_id'], ['id']
    )
