from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from .models import Base, engine

def migrate() -> None:
    cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    tables = set(inspect(engine).get_table_names())
    if "users" in tables and "alembic_version" not in tables:
        Base.metadata.create_all(engine)  # database made before migrations: add new tables, then mark current
        command.stamp(cfg, "head")
    else:
        command.upgrade(cfg, "head")
