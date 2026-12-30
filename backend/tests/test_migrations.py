import os, subprocess, sys
from pathlib import Path

def test_migrations_match_models(tmp_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path}/m.db"}
    root = Path(__file__).resolve().parents[1]
    for args in (["upgrade", "head"], ["check"], ["downgrade", "base"], ["upgrade", "head"]):
        subprocess.run([sys.executable, "-m", "alembic", *args], cwd=root, env=env, check=True)

def test_database_made_before_migrations_is_adopted(tmp_path):
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{tmp_path}/old.db"}
    root = Path(__file__).resolve().parents[1]
    old = "from app.models import Base, User, engine; Base.metadata.create_all(engine, tables=[User.__table__])"
    for code in (old, "from app.migrate import migrate; migrate(); migrate()"):
        subprocess.run([sys.executable, "-c", code], cwd=root, env=env, check=True)
    subprocess.run([sys.executable, "-m", "alembic", "check"], cwd=root, env=env, check=True)
