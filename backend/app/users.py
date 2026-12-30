"""Operator commands (need database access):
  python -m app.users add NAME --role viewer|clinician --patients SYN-0001,SYN-0002
  python -m app.users disable NAME"""
import argparse, getpass
from sqlalchemy import delete, select
from .models import Clinician, Patient, Permission, Session, User
from .security import DISABLED, hash_password

def add_user(s, name: str, password: str, role: str, codes: list[str]) -> User:
    if len(password) < 12:
        raise ValueError("Password needs 12 or more characters")
    if s.scalar(select(User).where(User.username == name)):
        raise ValueError("User already exists")
    patients = s.scalars(select(Patient).where(Patient.code.in_(codes))).all()
    missing = set(codes) - {p.code for p in patients}
    if missing:
        raise ValueError(f"Unknown patients: {', '.join(sorted(missing))}")
    user = User(username=name, password_hash=hash_password(password))
    s.add(user); s.flush()
    s.add_all(Permission(user_id=user.id, patient_id=p.id) for p in patients)
    if role == "clinician":
        s.add(Clinician(user_id=user.id))
    return user

def disable_user(s, name: str) -> None:
    user = s.scalar(select(User).where(User.username == name))
    if not user:
        raise ValueError("No such user")
    user.password_hash = DISABLED
    for table in (Permission, Clinician):
        s.execute(delete(table).where(table.user_id == user.id))

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["add", "disable"])
    parser.add_argument("name")
    parser.add_argument("--role", choices=["viewer", "clinician"], default="viewer")
    parser.add_argument("--patients", default="")
    args = parser.parse_args()
    with Session() as s:
        try:
            if args.command == "add":
                add_user(s, args.name, getpass.getpass("New password: "), args.role,
                         [c for c in args.patients.split(",") if c])
            else:
                disable_user(s, args.name)
        except ValueError as e:
            raise SystemExit(str(e))
        s.commit()
    print("done")

if __name__ == "__main__":
    main()
