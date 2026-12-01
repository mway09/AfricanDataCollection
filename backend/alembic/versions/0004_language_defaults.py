from alembic import op
import sqlalchemy as sa
revision="0004_language_defaults"
down_revision="0003_server_defaults"
branch_labels=None
depends_on=None
def upgrade():
    op.alter_column("languages","alternative_names",server_default=sa.text("'[]'"))
    op.alter_column("languages","countries",server_default=sa.text("'[]'"))
def downgrade():
    op.alter_column("languages","countries",server_default=None)
    op.alter_column("languages","alternative_names",server_default=None)
