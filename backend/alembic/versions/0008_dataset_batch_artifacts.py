from alembic import op
import sqlalchemy as sa

revision = "0008_dataset_batch_artifacts"
down_revision = "0007_contributor_profiles"
branch_labels = None
depends_on = None


def upgrade():
    # See 0007: create_all uses the current models, which can put these
    # columns in place before this incremental migration runs.
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("dataset_versions")}
    for column in (
        sa.Column("archive_path", sa.Text(), nullable=True),
        sa.Column("json_path", sa.Text(), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"),
    ):
        if column.name not in existing:
            op.add_column("dataset_versions", column)


def downgrade():
    bind = op.get_bind()
    existing = {column["name"] for column in sa.inspect(bind).get_columns("dataset_versions")}
    for name in ("record_count", "json_path", "archive_path"):
        if name in existing:
            op.drop_column("dataset_versions", name)
