import os
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

url=os.environ.get("ADC_DATABASE_URL")
if not url: raise SystemExit("ADC_DATABASE_URL is not configured")
parsed=make_url(url)
admin=parsed.set(database="postgres")
engine=create_engine(admin)
try:
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        exists=conn.execute(text("SELECT 1 FROM pg_database WHERE datname=:name"),{"name":parsed.database}).scalar()
        if not exists: conn.execute(text(f'CREATE DATABASE "{parsed.database}" WITH TEMPLATE template0 ENCODING \'UTF8\' LC_COLLATE \'C\' LC_CTYPE \'C\''))
finally: engine.dispose()
print("Project PostgreSQL database is ready.")
