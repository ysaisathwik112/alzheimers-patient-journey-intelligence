"""Operator command: python -m app.grant_clinician USERNAME"""
import sys
from sqlalchemy import select
from .models import Base, Clinician, Session, User, engine

Base.metadata.create_all(engine)
with Session() as s:
    user = s.scalar(select(User).where(User.username == sys.argv[1]))
    if not user:
        raise SystemExit("No such user")
    s.merge(Clinician(user_id=user.id))
    s.commit()
    print("granted")
