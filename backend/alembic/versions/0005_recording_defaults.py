from alembic import op
import sqlalchemy as sa
revision="0005_recording_defaults"
down_revision="0004_language_defaults"
branch_labels=None
depends_on=None
def upgrade():
    op.alter_column("recordings","public_id",nullable=True)
    op.alter_column("recordings","object_key",nullable=True)
    op.alter_column("recordings","consented_public",server_default=sa.false())
def downgrade():
    op.alter_column("recordings","consented_public",server_default=None)
    op.alter_column("recordings","object_key",nullable=False)
    op.alter_column("recordings","public_id",nullable=False)
