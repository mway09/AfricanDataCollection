from alembic import op
import sqlalchemy as sa

revision="0003_server_defaults"
down_revision="0002_api_compat"
branch_labels=None
depends_on=None

def upgrade():
    for table,column,default in [("users","active",sa.true()),("users","created_at",sa.func.now()),("users","consent_version",sa.text("1")),("users","permissions",sa.text("'[]'")),("users","role",sa.text("'contributor'")),("languages","status",sa.text("'active'")),("languages","created_at",sa.func.now()),("sentences","status",sa.text("'pending'")),("sentences","created_at",sa.func.now()),("assignments","status",sa.text("'assigned'")),("assignments","created_at",sa.func.now()),("recordings","status",sa.text("'pending'")),("recordings","channels",sa.text("1")),("recordings","bit_depth",sa.text("16")),("recordings","format",sa.text("'wav'")),("recordings","created_at",sa.func.now()),("consents","created_at",sa.func.now())]:
        op.alter_column(table,column,server_default=default)

def downgrade():
    for table,column in [("consents","created_at"),("recordings","created_at"),("recordings","format"),("recordings","bit_depth"),("recordings","channels"),("recordings","status"),("assignments","created_at"),("assignments","status"),("sentences","created_at"),("sentences","status"),("languages","created_at"),("languages","status"),("users","role"),("users","permissions"),("users","consent_version"),("users","created_at"),("users","active")]: op.alter_column(table,column,server_default=None)
