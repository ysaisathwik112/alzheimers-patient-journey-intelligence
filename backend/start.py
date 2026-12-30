"""Container entry point: seed an empty database with synthetic data, then serve."""
import os
import uvicorn
from sqlalchemy import select
from app import seed
from app.migrate import migrate
from app.refresh_dates import refresh_synthetic_dates
from app.models import Clinician, Session, User
from app.security import secret

def prepare():
    """Create or upgrade the database and seed it once."""
    secret()
    if len(os.getenv("DEMO_PASSWORD", "")) < 12:
        raise SystemExit("Set DEMO_PASSWORD (12+ characters)")
    migrate()
    with Session() as s:
        empty = s.scalar(select(User.id).limit(1)) is None
    if empty:
        seed.main()
    with Session() as s:  # accounts created by earlier versions used the name "demo"
        old = s.scalar(select(User).where(User.username == "demo"))
        if old and not s.scalar(select(User).where(User.username == "APJI")):
            old.username = "APJI"
            s.commit()
    with Session() as s:
        if refresh_synthetic_dates(s):
            s.commit()
    if os.getenv("DEMO_CLINICIAN") == "1":
        with Session() as s:
            s.merge(Clinician(user_id=s.scalar(select(User.id).where(User.username == "APJI"))))
            s.commit()

if __name__ == "__main__":
    prepare()
    uvicorn.run("app.main:app", host="0.0.0.0", port=7860)
