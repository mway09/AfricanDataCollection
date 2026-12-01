from alembic import op
import sqlalchemy as sa

revision = "0002_api_compat"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

def upgrade():
    bind=op.get_bind()
    inspector=sa.inspect(bind)
    def add(table, column):
        if column.name not in {c["name"] for c in sa.inspect(bind).get_columns(table)}: op.add_column(table,column)
    add("users",sa.Column("permissions",sa.JSON(),nullable=False,server_default="[]"))
    add("users",sa.Column("role",sa.String(40),nullable=False,server_default="contributor"))
    add("users",sa.Column("language_id",sa.Uuid(),sa.ForeignKey("languages.id"),nullable=True))
    add("users",sa.Column("dialect_id",sa.Uuid(),sa.ForeignKey("dialects.id"),nullable=True))
    add("sentences",sa.Column("english",sa.Text(),nullable=False,server_default=""))
    add("recordings",sa.Column("audio_path",sa.Text(),nullable=True))
    if "reviews" not in inspector.get_table_names():
        op.create_table("reviews",sa.Column("id",sa.Uuid(),primary_key=True),sa.Column("item_type",sa.String(32),nullable=False),sa.Column("item_id",sa.String(64),nullable=False),sa.Column("reviewer_id",sa.Uuid(),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),sa.Column("decision",sa.String(32),nullable=False),sa.Column("reason",sa.String(100)),sa.Column("comment",sa.Text()),sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))
    if "ix_reviews_item_id" not in {i["name"] for i in sa.inspect(bind).get_indexes("reviews")}: op.create_index("ix_reviews_item_id","reviews",["item_id"])
    if "consents" not in inspector.get_table_names():
        op.create_table("consents",sa.Column("id",sa.Uuid(),primary_key=True),sa.Column("user_id",sa.Uuid(),sa.ForeignKey("users.id",ondelete="CASCADE"),nullable=False),sa.Column("scope",sa.String(64),nullable=False),sa.Column("granted",sa.Boolean(),nullable=False),sa.Column("created_at",sa.DateTime(timezone=True),server_default=sa.func.now(),nullable=False))

def downgrade():
    bind=op.get_bind(); tables=set(sa.inspect(bind).get_table_names())
    if "consents" in tables: op.drop_table("consents")
    if "reviews" in tables:
        indexes={i["name"] for i in sa.inspect(bind).get_indexes("reviews")}
        if "ix_reviews_item_id" in indexes: op.drop_index("ix_reviews_item_id",table_name="reviews")
        op.drop_table("reviews")
    for table,column in (("recordings","audio_path"),("sentences","english"),("users","dialect_id"),("users","language_id"),("users","role"),("users","permissions")):
        if column in {c["name"] for c in sa.inspect(bind).get_columns(table)}: op.drop_column(table,column)
