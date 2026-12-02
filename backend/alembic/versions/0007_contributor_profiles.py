from alembic import op
import sqlalchemy as sa

revision = "0007_contributor_profiles"
down_revision = "0006_sentence_record_once"
branch_labels = None
depends_on = None

def upgrade():
    # The initial schema is created from the current SQLAlchemy models, so on
    # new databases these columns may already exist before this historical
    # migration is reached. Keep upgrades safe for both fresh and older DBs.
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    for column in (
        sa.Column("full_name", sa.String(180), nullable=True),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("email", sa.String(254), nullable=True),
        sa.Column("country", sa.String(100), nullable=True),
    ):
        if column.name not in existing:
            op.add_column("users", column)

def downgrade():
    # This migration can encounter columns that were present in the initial
    # model-created schema. Avoid removing those on downgrade.
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("users")}
    for name in ("country", "email", "phone", "full_name"):
        if name in existing:
            op.drop_column("users", name)
