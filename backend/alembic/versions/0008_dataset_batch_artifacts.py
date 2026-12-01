from alembic import op
import sqlalchemy as sa

revision = "0008_dataset_batch_artifacts"
down_revision = "0007_contributor_profiles"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("dataset_versions", sa.Column("archive_path", sa.Text(), nullable=True))
    op.add_column("dataset_versions", sa.Column("json_path", sa.Text(), nullable=True))
    op.add_column("dataset_versions", sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"))


def downgrade():
    op.drop_column("dataset_versions", "record_count")
    op.drop_column("dataset_versions", "json_path")
    op.drop_column("dataset_versions", "archive_path")
