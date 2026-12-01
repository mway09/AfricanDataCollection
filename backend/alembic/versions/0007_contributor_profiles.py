from alembic import op
import sqlalchemy as sa

revision = "0007_contributor_profiles"
down_revision = "0006_sentence_record_once"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("full_name", sa.String(180), nullable=True))
    op.add_column("users", sa.Column("phone", sa.String(40), nullable=True))
    op.add_column("users", sa.Column("email", sa.String(254), nullable=True))
    op.add_column("users", sa.Column("country", sa.String(100), nullable=True))

def downgrade():
    op.drop_column("users", "country")
    op.drop_column("users", "email")
    op.drop_column("users", "phone")
    op.drop_column("users", "full_name")
