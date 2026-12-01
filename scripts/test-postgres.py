"""Create an isolated PostgreSQL database, migrate it, run the workflow, and clean it up."""
import os, unittest
from datetime import datetime
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from alembic.config import Config
from alembic import command

root=Path(__file__).resolve().parents[1]
config_path=root/"data"/"local-db.env"
if not config_path.exists(): raise SystemExit("Run scripts/start-local.ps1 first to initialize local PostgreSQL.")
source_url=config_path.read_text(encoding="utf-8").strip().split("=",1)[1]
source=make_url(source_url)
test_name="adc_test_"+datetime.now().strftime("%Y%m%d%H%M%S")
admin_engine=create_engine(source.set(database="postgres"))
with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
    conn.execute(text(f'CREATE DATABASE "{test_name}" WITH TEMPLATE template0 ENCODING \'UTF8\' LC_COLLATE \'C\' LC_CTYPE \'C\''))
test_url=source.set(database=test_name).render_as_string(hide_password=False)
os.environ["ADC_TEST_DATABASE_URL"]=test_url
os.environ["ADC_DATABASE_URL"]=test_url
result=None
try:
    os.chdir(root/"backend")
    command.upgrade(Config("alembic.ini"),"head")
    os.chdir(root)
    suite=unittest.defaultTestLoader.discover(str(root/"backend"/"tests"))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:
    with admin_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=:name AND pid <> pg_backend_pid()"),{"name":test_name})
        conn.execute(text(f'DROP DATABASE "{test_name}"'))
    admin_engine.dispose()
if result is None: raise SystemExit("PostgreSQL integration did not run.")
print("PostgreSQL integration:","PASS" if result.wasSuccessful() else "FAIL")
raise SystemExit(not result.wasSuccessful())
