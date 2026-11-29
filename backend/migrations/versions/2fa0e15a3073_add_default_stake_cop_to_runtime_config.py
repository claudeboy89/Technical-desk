"""add default_stake_cop to runtime_config

Revision ID: 2fa0e15a3073
Revises: 22860a4d1151
Create Date: 2026-11-29 16:11:11.269563

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2fa0e15a3073'
down_revision: Union[str, None] = '22860a4d1151'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # server_default backfills existing rows (there's normally exactly one,
    # the runtime_config singleton); the ORM-level default in the model
    # covers new rows from here on, so it's dropped once the column exists.
    op.add_column(
        'runtime_config',
        sa.Column(
            'default_stake_cop', sa.Numeric(precision=14, scale=2), nullable=False, server_default='1000000'
        ),
    )
    op.alter_column('runtime_config', 'default_stake_cop', server_default=None)


def downgrade() -> None:
    op.drop_column('runtime_config', 'default_stake_cop')
