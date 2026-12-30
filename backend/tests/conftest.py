import os, tempfile
os.environ["SECRET_KEY"] = "test-only-" + "x" * 32
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
