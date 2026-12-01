from alembic import op
import sqlalchemy as sa

revision = "0006_sentence_record_once"
down_revision = "0005_recording_defaults"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    for table, constraint_name in (
        ("assignments", "uq_assignments_sentence_once"),
        ("recordings", "uq_recordings_sentence_once"),
    ):
        existing = sa.inspect(bind).get_unique_constraints(table)
        if not any(item.get("column_names") == ["sentence_id"] for item in existing):
            op.create_unique_constraint(constraint_name, table, ["sentence_id"])

def downgrade():
    bind = op.get_bind()
    for table, constraint_name in (
        ("recordings", "uq_recordings_sentence_once"),
        ("assignments", "uq_assignments_sentence_once"),
    ):
        existing = {item["name"] for item in sa.inspect(bind).get_unique_constraints(table)}
        if constraint_name in existing:
            op.drop_constraint(constraint_name, table, type_="unique")
